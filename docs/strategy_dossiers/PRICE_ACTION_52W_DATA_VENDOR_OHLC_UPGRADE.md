# Price Action 52W Data Vendor OHLC Upgrade

Research-only OHLC data-horizon extension for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final data upgrade label: `PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_PASS`
- Fill realism blocker status: `BLOCKER_REDUCED_BY_DATA_EXTENSION`
- External/latest OHLC fetch available: `True`
- Required symbols: `52`
- Successful symbol fetches: `52`
- Symbols with next close after 2026-06-12: `52`
- Delayed-close missing before/after: `52` / `0`
- Delayed-close upgraded status: `PASS`
- Arena rank eligible after data upgrade: `True`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS`

## Delayed-Close Result After Data Upgrade
| previous_comparable_trades | previous_missing_trades | upgraded_comparable_trades | upgraded_missing_trades | upgraded_net_return_fees_slippage_pct | upgraded_max_drawdown_pct | status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 92 | 52 | 144 | 0 | 1004.338 | -30.6668 | PASS | Research-only merged OHLCV; no production authorization. |

## Fill Realism After Data Upgrade
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | fill_scenario | status | fill_slippage_or_gap_drag_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-06 | 2026-06-12 | 981.8953 | 979.0539 | 976.632 | 44.7031 | -31.7092 | 144 | 288 | 37.5 | 136.3743 | -26.3321 | 5.2633 | 24218952.64 | 30.7996 | CLOSE_BASELINE | PASS | 0.0 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | NEXT_OPEN | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | GAP_RISK_PROXY | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 945.0646 | 942.2615 | 939.8764 | 43.9237 | -38.6165 | 144 | 288 | 37.5 | 131.259 | -26.3321 | 5.1882 | 23850646.02 | 24.3387 | WORSE_OF_OPEN_CLOSE | WATCH | 0.0 |
| 2020-01-07 | 2026-06-15 | 1009.6579 | 1006.7877 | 1004.338 | 45.2298 | -30.6668 | 144 | 288 | 41.6667 | 140.2303 | -27.6923 | 5.3198 | 24496579.02 | 32.75 | NEXT_CLOSE_DELAYED | PASS | 0.0 |

## Required Symbol List
| symbol | missing_fill_count | last_required_signal_or_exit_date | current_snapshot_last_date | required_next_close_date_estimate | ticker_format_used_for_fetch | caveat |
| --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ADANIENT.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ADANIPORTS | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ADANIPORTS.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| APARINDS | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | APARINDS.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| APOLLOHOSP | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | APOLLOHOSP.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ASIANPAINT | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ASIANPAINT.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BAJAJ-AUTO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BAJAJ-AUTO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BAJAJFINSV | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BAJAJFINSV.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BAJFINANCE | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BAJFINANCE.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BEL | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BEL.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BHARTIARTL | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BHARTIARTL.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BLUESTARCO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BLUESTARCO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| BSE | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | BSE.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| CIPLA | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | CIPLA.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| COALINDIA | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | COALINDIA.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| DIXON | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | DIXON.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| EICHERMOT | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | EICHERMOT.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| GODFRYPHLP | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | GODFRYPHLP.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| GRASIM | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | GRASIM.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| HCLTECH | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | HCLTECH.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| HEROMOTOCO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | HEROMOTOCO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| HINDALCO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | HINDALCO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ICICIBANK | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ICICIBANK.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| INDHOTEL | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | INDHOTEL.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| INDIGO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | INDIGO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| INFY | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | INFY.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ITC | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ITC.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| JSWSTEEL | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | JSWSTEEL.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| LT | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | LT.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| LUPIN | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | LUPIN.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| M&M | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | M&M.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| MAXHEALTH | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | MAXHEALTH.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| MAZDOCK | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | MAZDOCK.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| MCX | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | MCX.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| MEDANTA | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | MEDANTA.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| NATIONALUM | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | NATIONALUM.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| NTPC | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | NTPC.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| OBEROIRLTY | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | OBEROIRLTY.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ONGC | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ONGC.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| PIIND | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | PIIND.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| POLYCAB | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | POLYCAB.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| POWERGRID | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | POWERGRID.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| RELIANCE | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | RELIANCE.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| SHRIRAMFIN | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | SHRIRAMFIN.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| SUNPHARMA | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | SUNPHARMA.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| SUZLON | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | SUZLON.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| TATACONSUM | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | TATACONSUM.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| TATASTEEL | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | TATASTEEL.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| TITAN | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | TITAN.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| TRENT | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | TRENT.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| ULTRACEMCO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | ULTRACEMCO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| UNOMINDA | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | UNOMINDA.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |
| WIPRO | 1 | 2026-06-12 | 2026-06-12 | 2026-06-15 | WIPRO.NS | Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded. |

## Extended OHLC Availability
| symbol | fetch_success | rows_fetched | first_fetched_date | last_fetched_date | has_next_close_after_2026_06_12 | has_next_open_after_2026_06_12 | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ADANIPORTS | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| APARINDS | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| APOLLOHOSP | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ASIANPAINT | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BAJAJ-AUTO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BAJAJFINSV | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BAJFINANCE | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BEL | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BHARTIARTL | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BLUESTARCO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| BSE | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| CIPLA | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| COALINDIA | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| DIXON | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| EICHERMOT | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| GODFRYPHLP | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| GRASIM | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| HCLTECH | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| HEROMOTOCO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| HINDALCO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ICICIBANK | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| INDHOTEL | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| INDIGO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| INFY | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ITC | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| JSWSTEEL | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| LT | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| LUPIN | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| M&M | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| MAXHEALTH | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| MAZDOCK | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| MCX | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| MEDANTA | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| NATIONALUM | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| NTPC | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| OBEROIRLTY | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ONGC | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| PIIND | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| POLYCAB | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| POWERGRID | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| RELIANCE | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| SHRIRAMFIN | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| SUNPHARMA | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| SUZLON | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| TATACONSUM | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| TATASTEEL | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| TITAN | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| TRENT | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| ULTRACEMCO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| UNOMINDA | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |
| WIPRO | True | 2 | 2026-06-15 | 2026-06-16 | True | True | Research-only fetched OHLCV; not committed by default. |

## Fetch Audit
| symbol | ticker | fetch_attempted | fetch_success | rows_fetched | first_fetched_date | last_fetched_date | output_path | failure_reason | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | ADANIENT.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ADANIENT.csv |  | Research-only fetched OHLCV; not committed by default. |
| ADANIPORTS | ADANIPORTS.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ADANIPORTS.csv |  | Research-only fetched OHLCV; not committed by default. |
| APARINDS | APARINDS.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/APARINDS.csv |  | Research-only fetched OHLCV; not committed by default. |
| APOLLOHOSP | APOLLOHOSP.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/APOLLOHOSP.csv |  | Research-only fetched OHLCV; not committed by default. |
| ASIANPAINT | ASIANPAINT.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ASIANPAINT.csv |  | Research-only fetched OHLCV; not committed by default. |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BAJAJ-AUTO.csv |  | Research-only fetched OHLCV; not committed by default. |
| BAJAJFINSV | BAJAJFINSV.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BAJAJFINSV.csv |  | Research-only fetched OHLCV; not committed by default. |
| BAJFINANCE | BAJFINANCE.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BAJFINANCE.csv |  | Research-only fetched OHLCV; not committed by default. |
| BEL | BEL.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BEL.csv |  | Research-only fetched OHLCV; not committed by default. |
| BHARTIARTL | BHARTIARTL.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BHARTIARTL.csv |  | Research-only fetched OHLCV; not committed by default. |
| BLUESTARCO | BLUESTARCO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BLUESTARCO.csv |  | Research-only fetched OHLCV; not committed by default. |
| BSE | BSE.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/BSE.csv |  | Research-only fetched OHLCV; not committed by default. |
| CIPLA | CIPLA.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/CIPLA.csv |  | Research-only fetched OHLCV; not committed by default. |
| COALINDIA | COALINDIA.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/COALINDIA.csv |  | Research-only fetched OHLCV; not committed by default. |
| DIXON | DIXON.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/DIXON.csv |  | Research-only fetched OHLCV; not committed by default. |
| EICHERMOT | EICHERMOT.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/EICHERMOT.csv |  | Research-only fetched OHLCV; not committed by default. |
| GODFRYPHLP | GODFRYPHLP.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/GODFRYPHLP.csv |  | Research-only fetched OHLCV; not committed by default. |
| GRASIM | GRASIM.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/GRASIM.csv |  | Research-only fetched OHLCV; not committed by default. |
| HCLTECH | HCLTECH.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/HCLTECH.csv |  | Research-only fetched OHLCV; not committed by default. |
| HEROMOTOCO | HEROMOTOCO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/HEROMOTOCO.csv |  | Research-only fetched OHLCV; not committed by default. |
| HINDALCO | HINDALCO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/HINDALCO.csv |  | Research-only fetched OHLCV; not committed by default. |
| ICICIBANK | ICICIBANK.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ICICIBANK.csv |  | Research-only fetched OHLCV; not committed by default. |
| INDHOTEL | INDHOTEL.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/INDHOTEL.csv |  | Research-only fetched OHLCV; not committed by default. |
| INDIGO | INDIGO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/INDIGO.csv |  | Research-only fetched OHLCV; not committed by default. |
| INFY | INFY.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/INFY.csv |  | Research-only fetched OHLCV; not committed by default. |
| ITC | ITC.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ITC.csv |  | Research-only fetched OHLCV; not committed by default. |
| JSWSTEEL | JSWSTEEL.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/JSWSTEEL.csv |  | Research-only fetched OHLCV; not committed by default. |
| LT | LT.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/LT.csv |  | Research-only fetched OHLCV; not committed by default. |
| LUPIN | LUPIN.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/LUPIN.csv |  | Research-only fetched OHLCV; not committed by default. |
| M&M | M&M.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/M&M.csv |  | Research-only fetched OHLCV; not committed by default. |
| MAXHEALTH | MAXHEALTH.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/MAXHEALTH.csv |  | Research-only fetched OHLCV; not committed by default. |
| MAZDOCK | MAZDOCK.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/MAZDOCK.csv |  | Research-only fetched OHLCV; not committed by default. |
| MCX | MCX.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/MCX.csv |  | Research-only fetched OHLCV; not committed by default. |
| MEDANTA | MEDANTA.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/MEDANTA.csv |  | Research-only fetched OHLCV; not committed by default. |
| NATIONALUM | NATIONALUM.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/NATIONALUM.csv |  | Research-only fetched OHLCV; not committed by default. |
| NTPC | NTPC.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/NTPC.csv |  | Research-only fetched OHLCV; not committed by default. |
| OBEROIRLTY | OBEROIRLTY.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/OBEROIRLTY.csv |  | Research-only fetched OHLCV; not committed by default. |
| ONGC | ONGC.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ONGC.csv |  | Research-only fetched OHLCV; not committed by default. |
| PIIND | PIIND.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/PIIND.csv |  | Research-only fetched OHLCV; not committed by default. |
| POLYCAB | POLYCAB.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/POLYCAB.csv |  | Research-only fetched OHLCV; not committed by default. |
| POWERGRID | POWERGRID.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/POWERGRID.csv |  | Research-only fetched OHLCV; not committed by default. |
| RELIANCE | RELIANCE.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/RELIANCE.csv |  | Research-only fetched OHLCV; not committed by default. |
| SHRIRAMFIN | SHRIRAMFIN.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/SHRIRAMFIN.csv |  | Research-only fetched OHLCV; not committed by default. |
| SUNPHARMA | SUNPHARMA.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/SUNPHARMA.csv |  | Research-only fetched OHLCV; not committed by default. |
| SUZLON | SUZLON.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/SUZLON.csv |  | Research-only fetched OHLCV; not committed by default. |
| TATACONSUM | TATACONSUM.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/TATACONSUM.csv |  | Research-only fetched OHLCV; not committed by default. |
| TATASTEEL | TATASTEEL.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/TATASTEEL.csv |  | Research-only fetched OHLCV; not committed by default. |
| TITAN | TITAN.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/TITAN.csv |  | Research-only fetched OHLCV; not committed by default. |
| TRENT | TRENT.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/TRENT.csv |  | Research-only fetched OHLCV; not committed by default. |
| ULTRACEMCO | ULTRACEMCO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/ULTRACEMCO.csv |  | Research-only fetched OHLCV; not committed by default. |
| UNOMINDA | UNOMINDA.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/UNOMINDA.csv |  | Research-only fetched OHLCV; not committed by default. |
| WIPRO | WIPRO.NS | True | True | 2 | 2026-06-15 | 2026-06-16 | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv/WIPRO.csv |  | Research-only fetched OHLCV; not committed by default. |

## Source Inventory
| path_or_source | source_name | exists_or_available | row_count | symbol_count | latest_data_date | usable | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| reports/research_snapshots/v0_8_market_data_refresh/data_cache | snapshot_data_cache | True | 72 | 72 | 2026-06-12 | True | Validated snapshot OHLCV through local report snapshot; root data_cache not used. |
| reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_missing_delayed_close_trades.csv | missing_delayed_close_trades | True | 52 | 52 | 2026-06-12 | True |  |
| reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_fill_forensics_readiness.csv | fill_forensics_readiness | True | 1 | 0 |  | True |  |
| reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_missing_fill_reason_breakdown.csv | missing_fill_reason_breakdown | True | 1 | 0 |  | True |  |
| reports/strategy_arena/price_action_breakout_52w_fill_realism/price_action_52w_fill_realism_readiness.csv | fill_realism_readiness | True | 1 | 0 |  | True |  |
| reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_trade_ledger.csv | overlay_trade_ledger | True | 3246 | 69 | 2026-04-22 | True |  |
| reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_readiness.csv | overlay_readiness | True | 1 | 0 |  | True |  |
| yfinance | external_fetch_library_yfinance | True | 0 | 0 |  | True | yfinance |

## Interpretation
The prior forensic audit showed the delayed-close blocker came from end-of-sample exits on `2026-06-12`. This run attempts to extend only the required symbols into a research-only reports folder. If no approved/latest external fetch is available, the system fails closed and does not fabricate next-close data.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:55:01

## Price Action 52W Arena Status Recertification
- Final label: `PRICE_ACTION_52W_SHADOW_ARENA_CHAMPION_CANDIDATE_FILL_REALISM_WATCH`
- Arena rank eligible: `True`
- Shadow champion candidate: `True`
- Promotion eligible: `False`
- Main shadow-only reason: `Research-only candidate: worse-of open/close drawdown WATCH, PIT/corporate-action/live execution proof not promotion-grade.`
- Next task: `UPDATE_ARENA_RANKER_WITH_RECERTIFIED_PRICE_ACTION`

## Price Action 52W Delayed-Close Validation
- Final label: `PRICE_ACTION_52W_DELAYED_CLOSE_WATCH_CANDIDATE`
- Main delayed-close candidate allowed: `True`
- Full-sample net/DD: `1004.338%` / `-30.6668%`
- OOS/WF: `WATCH` / `WATCH`
- Concentration/stress: `WATCH` / `WATCH`
- Promotion eligible: `False`
- Next task: `UPDATE_ARENA_RANKER_WITH_DELAYED_CLOSE_PRICE_ACTION`
