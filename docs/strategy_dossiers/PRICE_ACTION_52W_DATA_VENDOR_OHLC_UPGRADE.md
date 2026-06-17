# Price Action 52W Data Vendor OHLC Upgrade

Research-only OHLC data-horizon extension for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final data upgrade label: `PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_BLOCKED`
- Fill realism blocker status: `DATA_EXTENSION_BLOCKED_FETCH_UNAVAILABLE`
- External/latest OHLC fetch available: `False`
- Required symbols: `52`
- Successful symbol fetches: `0`
- Symbols with next close after 2026-06-12: `0`
- Delayed-close missing before/after: `52` / `52`
- Delayed-close upgraded status: `BLOCK`
- Arena rank eligible after data upgrade: `False`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `BUILD_PRICE_ACTION_52W_VENDOR_COMPARISON`

## Delayed-Close Result After Data Upgrade
| previous_comparable_trades | previous_missing_trades | upgraded_comparable_trades | upgraded_missing_trades | upgraded_net_return_fees_slippage_pct | upgraded_max_drawdown_pct | status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 92 | 52 | 92 | 52 | -30.1057 | -30.098 | BLOCK | Research-only merged OHLCV; no production authorization. |

## Fill Realism After Data Upgrade
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | fill_scenario | status | fill_slippage_or_gap_drag_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-06 | 2026-06-12 | 981.8953 | 979.0539 | 976.632 | 44.7031 | -31.7092 | 144 | 288 | 37.5 | 136.3743 | -26.3321 | 5.2633 | 24218952.64 | 30.7996 | CLOSE_BASELINE | PASS | 0.0 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | NEXT_OPEN | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | GAP_RISK_PROXY | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 945.0646 | 942.2615 | 939.8764 | 43.9237 | -38.6165 | 144 | 288 | 37.5 | 131.259 | -26.3321 | 5.1882 | 23850646.02 | 24.3387 | WORSE_OF_OPEN_CLOSE | WATCH | 0.0 |
| 2020-01-07 | 2026-04-02 | -28.0783 | -29.2137 | -30.1057 | -5.5837 | -30.098 | 92 | 184 | 8.6957 | -6.104 | -27.6923 | 2.0273 | 8919217.01 | -1.0003 | NEXT_CLOSE_DELAYED | BLOCK | 0.0 |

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
| ADANIENT | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ADANIPORTS | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| APARINDS | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| APOLLOHOSP | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ASIANPAINT | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BAJAJ-AUTO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BAJAJFINSV | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BAJFINANCE | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BEL | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BHARTIARTL | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BLUESTARCO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| BSE | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| CIPLA | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| COALINDIA | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| DIXON | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| EICHERMOT | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| GODFRYPHLP | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| GRASIM | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| HCLTECH | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| HEROMOTOCO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| HINDALCO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ICICIBANK | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| INDHOTEL | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| INDIGO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| INFY | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ITC | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| JSWSTEEL | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| LT | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| LUPIN | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| M&M | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| MAXHEALTH | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| MAZDOCK | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| MCX | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| MEDANTA | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| NATIONALUM | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| NTPC | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| OBEROIRLTY | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ONGC | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| PIIND | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| POLYCAB | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| POWERGRID | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| RELIANCE | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| SHRIRAMFIN | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| SUNPHARMA | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| SUZLON | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| TATACONSUM | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| TATASTEEL | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| TITAN | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| TRENT | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| ULTRACEMCO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| UNOMINDA | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |
| WIPRO | False | 0 |  |  | False | False | Install/use an approved research data vendor; no synthetic data written. |

## Fetch Audit
| symbol | ticker | fetch_attempted | fetch_success | rows_fetched | first_fetched_date | last_fetched_date | output_path | failure_reason | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | ADANIENT.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ADANIPORTS | ADANIPORTS.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| APARINDS | APARINDS.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| APOLLOHOSP | APOLLOHOSP.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ASIANPAINT | ASIANPAINT.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BAJAJFINSV | BAJAJFINSV.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BAJFINANCE | BAJFINANCE.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BEL | BEL.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BHARTIARTL | BHARTIARTL.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BLUESTARCO | BLUESTARCO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| BSE | BSE.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| CIPLA | CIPLA.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| COALINDIA | COALINDIA.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| DIXON | DIXON.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| EICHERMOT | EICHERMOT.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| GODFRYPHLP | GODFRYPHLP.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| GRASIM | GRASIM.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| HCLTECH | HCLTECH.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| HEROMOTOCO | HEROMOTOCO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| HINDALCO | HINDALCO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ICICIBANK | ICICIBANK.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| INDHOTEL | INDHOTEL.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| INDIGO | INDIGO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| INFY | INFY.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ITC | ITC.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| JSWSTEEL | JSWSTEEL.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| LT | LT.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| LUPIN | LUPIN.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| M&M | M&M.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| MAXHEALTH | MAXHEALTH.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| MAZDOCK | MAZDOCK.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| MCX | MCX.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| MEDANTA | MEDANTA.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| NATIONALUM | NATIONALUM.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| NTPC | NTPC.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| OBEROIRLTY | OBEROIRLTY.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ONGC | ONGC.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| PIIND | PIIND.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| POLYCAB | POLYCAB.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| POWERGRID | POWERGRID.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| RELIANCE | RELIANCE.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| SHRIRAMFIN | SHRIRAMFIN.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| SUNPHARMA | SUNPHARMA.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| SUZLON | SUZLON.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| TATACONSUM | TATACONSUM.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| TATASTEEL | TATASTEEL.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| TITAN | TITAN.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| TRENT | TRENT.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| ULTRACEMCO | ULTRACEMCO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| UNOMINDA | UNOMINDA.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |
| WIPRO | WIPRO.NS | False | False | 0 |  |  |  | EXTERNAL_FETCH_LIBRARY_UNAVAILABLE | Install/use an approved research data vendor; no synthetic data written. |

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
| yfinance | external_fetch_library_yfinance | False | 0 | 0 |  | False | DATA_EXTENSION_BLOCKED_FETCH_UNAVAILABLE |

## Interpretation
The prior forensic audit showed the delayed-close blocker came from end-of-sample exits on `2026-06-12`. This run attempts to extend only the required symbols into a research-only reports folder. If no approved/latest external fetch is available, the system fails closed and does not fabricate next-close data.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:34:36

## Price Action 52W Vendor Comparison
- External fetch source available: `False`
- Required/successful symbols: `52` / `0`
- Symbols with next close after snapshot: `0`
- Manual import template created: `True`
- Recommended path: `INSTALL_YFINANCE_IN_BUNDLED_RUNTIME_OR_USE_MANUAL_OHLC_IMPORT`
- Fill-realism blocker status: `WAITING_FOR_MANUAL_OHLC_IMPORT`
- Next task: `INSTALL_YFINANCE_AND_RERUN_OR_IMPORT_MANUAL_PRICE_ACTION_52W_OHLC`
