# Price Action 52W Vendor Comparison

Research-only vendor/data-source fallback layer for the `VOL_TOP25_SKIP` delayed-close fill blocker. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Vendor comparison created: `True`
- External fetch source available: `False`
- Required symbols: `52`
- Successful fetched symbols: `0`
- Symbols with next close after snapshot: `0`
- Manual import template created: `True`
- Recommended path: `INSTALL_YFINANCE_IN_BUNDLED_RUNTIME_OR_USE_MANUAL_OHLC_IMPORT`
- Fill-realism blocker status: `WAITING_FOR_MANUAL_OHLC_IMPORT`
- Exact next task: `INSTALL_YFINANCE_AND_RERUN_OR_IMPORT_MANUAL_PRICE_ACTION_52W_OHLC`

## Why The Previous Data Extension Failed
The prior OHLC horizon extension failed closed because `yfinance` was unavailable in the bundled runtime. No synthetic next-close data was fabricated, so the delayed-close missing count stayed at `52`.

## Vendor / Source Inventory
| source_name | available | access_method | requires_internet | supports_open_high_low_close_volume | supports_dates_after_2026_06_12 | mutation_risk | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validated_snapshot_cache | True | local_csv_read_only | False | True | False | NONE_READ_ONLY | Current validated snapshot ends at 2026-06-12; root data_cache not used. |
| data_upgrade_extended_ohlcv | False | report_local_csv_read_only | False | True | False | NONE_READ_ONLY | Prior data upgrade folder exists but no fetched OHLCV rows were available. |
| vendor_ohlcv | False | report_local_vendor_csv | False | True | False | LOW_REPORT_FOLDER_ONLY | Safe report-local target for fetched vendor OHLCV. |
| manual_import | False | manual_report_local_csv | False | True | False | LOW_REPORT_FOLDER_ONLY | Preferred no-network fallback; place files in report-local manual_import folder. |
| yfinance | False | python_package_download | True | True | False | LOW_IF_OUTPUT_REPORT_LOCAL | Unavailable in current bundled runtime. |
| pandas_datareader | False | python_package_download | True | True | False | LOW_IF_OUTPUT_REPORT_LOCAL | Unavailable in current bundled runtime. |
| v0_8_snapshot_refresh_wrapper | True | research/v0_8_research_market_data_snapshot_refresh.py | True | True | False | LOW_IF_DATA_DIR_REPORT_LOCAL | Reusable pattern exists but depends on yfinance availability. |
| runtime_price_refresh_script | True | scripts/refresh_runtime_prices.py | True | False | False | RUNTIME_STATE_RISK_DO_NOT_USE | Quote/runtime script, not OHLCV vendor history source for this research task. |
| angel_one_candle_engine | True | archive/angel_one_engine.py | True | True | False | BROKER_API_FORBIDDEN_DO_NOT_USE | Broker-facing archive engine is explicitly forbidden for this task. |

## Required Symbol Vendor Map
| internal_symbol | yahoo_ticker | nse_symbol | possible_csv_filename | required_after_date | minimum_required_date | missing_fill_count | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | ADANIENT.NS | ADANIENT | ADANIENT.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ADANIPORTS | ADANIPORTS.NS | ADANIPORTS | ADANIPORTS.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| APARINDS | APARINDS.NS | APARINDS | APARINDS.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| APOLLOHOSP | APOLLOHOSP.NS | APOLLOHOSP | APOLLOHOSP.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ASIANPAINT | ASIANPAINT.NS | ASIANPAINT | ASIANPAINT.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | BAJAJ-AUTO | BAJAJ-AUTO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BAJAJFINSV | BAJAJFINSV.NS | BAJAJFINSV | BAJAJFINSV.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BAJFINANCE | BAJFINANCE.NS | BAJFINANCE | BAJFINANCE.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BEL | BEL.NS | BEL | BEL.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BHARTIARTL | BHARTIARTL.NS | BHARTIARTL | BHARTIARTL.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BLUESTARCO | BLUESTARCO.NS | BLUESTARCO | BLUESTARCO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| BSE | BSE.NS | BSE | BSE.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| CIPLA | CIPLA.NS | CIPLA | CIPLA.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| COALINDIA | COALINDIA.NS | COALINDIA | COALINDIA.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| DIXON | DIXON.NS | DIXON | DIXON.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| EICHERMOT | EICHERMOT.NS | EICHERMOT | EICHERMOT.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| GODFRYPHLP | GODFRYPHLP.NS | GODFRYPHLP | GODFRYPHLP.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| GRASIM | GRASIM.NS | GRASIM | GRASIM.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| HCLTECH | HCLTECH.NS | HCLTECH | HCLTECH.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| HEROMOTOCO | HEROMOTOCO.NS | HEROMOTOCO | HEROMOTOCO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| HINDALCO | HINDALCO.NS | HINDALCO | HINDALCO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ICICIBANK | ICICIBANK.NS | ICICIBANK | ICICIBANK.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| INDHOTEL | INDHOTEL.NS | INDHOTEL | INDHOTEL.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| INDIGO | INDIGO.NS | INDIGO | INDIGO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| INFY | INFY.NS | INFY | INFY.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ITC | ITC.NS | ITC | ITC.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| JSWSTEEL | JSWSTEEL.NS | JSWSTEEL | JSWSTEEL.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| LT | LT.NS | LT | LT.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| LUPIN | LUPIN.NS | LUPIN | LUPIN.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| M&M | M&M.NS | M&M | M&M.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| MAXHEALTH | MAXHEALTH.NS | MAXHEALTH | MAXHEALTH.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| MAZDOCK | MAZDOCK.NS | MAZDOCK | MAZDOCK.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| MCX | MCX.NS | MCX | MCX.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| MEDANTA | MEDANTA.NS | MEDANTA | MEDANTA.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| NATIONALUM | NATIONALUM.NS | NATIONALUM | NATIONALUM.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| NTPC | NTPC.NS | NTPC | NTPC.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| OBEROIRLTY | OBEROIRLTY.NS | OBEROIRLTY | OBEROIRLTY.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ONGC | ONGC.NS | ONGC | ONGC.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| PIIND | PIIND.NS | PIIND | PIIND.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| POLYCAB | POLYCAB.NS | POLYCAB | POLYCAB.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| POWERGRID | POWERGRID.NS | POWERGRID | POWERGRID.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| RELIANCE | RELIANCE.NS | RELIANCE | RELIANCE.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| SHRIRAMFIN | SHRIRAMFIN.NS | SHRIRAMFIN | SHRIRAMFIN.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| SUNPHARMA | SUNPHARMA.NS | SUNPHARMA | SUNPHARMA.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| SUZLON | SUZLON.NS | SUZLON | SUZLON.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| TATACONSUM | TATACONSUM.NS | TATACONSUM | TATACONSUM.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| TATASTEEL | TATASTEEL.NS | TATASTEEL | TATASTEEL.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| TITAN | TITAN.NS | TITAN | TITAN.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| TRENT | TRENT.NS | TRENT | TRENT.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| ULTRACEMCO | ULTRACEMCO.NS | ULTRACEMCO | ULTRACEMCO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| UNOMINDA | UNOMINDA.NS | UNOMINDA | UNOMINDA.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |
| WIPRO | WIPRO.NS | WIPRO | WIPRO.csv | 2026-06-12 | 2026-06-15 | 1 | Manual/vendor OHLCV must include exact Open/High/Low/Close/Volume after 2026-06-12. |

## Vendor Availability Matrix
| source_name | symbol | fetch_or_load_success | rows_after_2026_06_12 | first_available_date | last_available_date | has_open | has_high | has_low | has_close | has_volume | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validated_snapshot_cache | ADANIENT | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | ADANIENT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | ADANIENT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | ADANIENT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | ADANIENT | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | ADANIENT | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | ADANIPORTS | True | 0 | 2007-11-27 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | ADANIPORTS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | ADANIPORTS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | ADANIPORTS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | ADANIPORTS | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | ADANIPORTS | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | APARINDS | True | 0 | 2004-07-12 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | APARINDS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | APARINDS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | APARINDS | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | APARINDS | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | APARINDS | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | APOLLOHOSP | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | APOLLOHOSP | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | APOLLOHOSP | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | APOLLOHOSP | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | APOLLOHOSP | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | APOLLOHOSP | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | ASIANPAINT | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | ASIANPAINT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | ASIANPAINT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | ASIANPAINT | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | ASIANPAINT | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | ASIANPAINT | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BAJAJ-AUTO | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BAJAJ-AUTO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BAJAJ-AUTO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BAJAJ-AUTO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BAJAJ-AUTO | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BAJAJ-AUTO | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BAJAJFINSV | True | 0 | 2002-08-12 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BAJAJFINSV | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BAJAJFINSV | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BAJAJFINSV | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BAJAJFINSV | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BAJAJFINSV | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BAJFINANCE | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BAJFINANCE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BAJFINANCE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BAJFINANCE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BAJFINANCE | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BAJFINANCE | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BEL | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BEL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BEL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BEL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BEL | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BEL | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BHARTIARTL | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BHARTIARTL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BHARTIARTL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BHARTIARTL | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BHARTIARTL | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BHARTIARTL | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BLUESTARCO | True | 0 | 2002-07-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BLUESTARCO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BLUESTARCO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BLUESTARCO | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BLUESTARCO | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BLUESTARCO | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | BSE | True | 0 | 2017-02-03 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | BSE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | BSE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | BSE | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | BSE | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | BSE | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | CIPLA | True | 0 | 1996-01-01 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | CIPLA | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| vendor_ohlcv | CIPLA | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| manual_import | CIPLA | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |
| yfinance | CIPLA | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| pandas_datareader | CIPLA | False | 0 |  |  | False | False | False | False | False | External package unavailable; no fetch attempted. |
| validated_snapshot_cache | COALINDIA | True | 0 | 2010-11-04 | 2026-06-12 | True | True | True | True | True | No rows after 2026-06-12. |
| data_upgrade_extended_ohlcv | COALINDIA | False | 0 |  |  | False | False | False | False | False | No local OHLCV file found or file is not readable. |

_Showing 80 of 312 rows._

## Fetch Attempts
| source_name | symbol | ticker | fetch_attempted | fetch_success | rows_fetched | first_fetched_date | last_fetched_date | output_path | failure_reason | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| yfinance | ADANIENT | ADANIENT.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ADANIPORTS | ADANIPORTS.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | APARINDS | APARINDS.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | APOLLOHOSP | APOLLOHOSP.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ASIANPAINT | ASIANPAINT.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BAJAJ-AUTO | BAJAJ-AUTO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BAJAJFINSV | BAJAJFINSV.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BAJFINANCE | BAJFINANCE.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BEL | BEL.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BHARTIARTL | BHARTIARTL.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BLUESTARCO | BLUESTARCO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | BSE | BSE.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | CIPLA | CIPLA.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | COALINDIA | COALINDIA.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | DIXON | DIXON.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | EICHERMOT | EICHERMOT.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | GODFRYPHLP | GODFRYPHLP.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | GRASIM | GRASIM.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | HCLTECH | HCLTECH.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | HEROMOTOCO | HEROMOTOCO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | HINDALCO | HINDALCO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ICICIBANK | ICICIBANK.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | INDHOTEL | INDHOTEL.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | INDIGO | INDIGO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | INFY | INFY.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ITC | ITC.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | JSWSTEEL | JSWSTEEL.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | LT | LT.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | LUPIN | LUPIN.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | M&M | M&M.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | MAXHEALTH | MAXHEALTH.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | MAZDOCK | MAZDOCK.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | MCX | MCX.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | MEDANTA | MEDANTA.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | NATIONALUM | NATIONALUM.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | NTPC | NTPC.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | OBEROIRLTY | OBEROIRLTY.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ONGC | ONGC.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | PIIND | PIIND.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | POLYCAB | POLYCAB.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | POWERGRID | POWERGRID.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | RELIANCE | RELIANCE.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | SHRIRAMFIN | SHRIRAMFIN.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | SUNPHARMA | SUNPHARMA.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | SUZLON | SUZLON.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | TATACONSUM | TATACONSUM.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | TATASTEEL | TATASTEEL.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | TITAN | TITAN.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | TRENT | TRENT.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | ULTRACEMCO | ULTRACEMCO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | UNOMINDA | UNOMINDA.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |
| yfinance | WIPRO | WIPRO.NS | False | False | 0 |  |  |  | DATA_VENDOR_FETCH_UNAVAILABLE | yfinance unavailable in bundled runtime; no synthetic data written. |

## Manual CSV Import Contract
| symbol | required_columns | minimum_required_date_range | expected_filename_pattern | place_files_under | validation_rules | caveat |
| --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ADANIENT.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ADANIPORTS | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ADANIPORTS.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| APARINDS | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | APARINDS.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| APOLLOHOSP | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | APOLLOHOSP.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ASIANPAINT | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ASIANPAINT.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BAJAJ-AUTO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BAJAJ-AUTO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BAJAJFINSV | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BAJAJFINSV.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BAJFINANCE | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BAJFINANCE.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BEL | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BEL.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BHARTIARTL | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BHARTIARTL.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BLUESTARCO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BLUESTARCO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| BSE | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | BSE.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| CIPLA | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | CIPLA.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| COALINDIA | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | COALINDIA.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| DIXON | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | DIXON.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| EICHERMOT | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | EICHERMOT.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| GODFRYPHLP | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | GODFRYPHLP.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| GRASIM | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | GRASIM.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| HCLTECH | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | HCLTECH.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| HEROMOTOCO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | HEROMOTOCO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| HINDALCO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | HINDALCO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ICICIBANK | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ICICIBANK.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| INDHOTEL | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | INDHOTEL.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| INDIGO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | INDIGO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| INFY | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | INFY.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ITC | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ITC.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| JSWSTEEL | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | JSWSTEEL.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| LT | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | LT.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| LUPIN | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | LUPIN.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| M&M | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | M&M.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| MAXHEALTH | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | MAXHEALTH.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| MAZDOCK | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | MAZDOCK.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| MCX | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | MCX.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| MEDANTA | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | MEDANTA.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| NATIONALUM | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | NATIONALUM.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| NTPC | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | NTPC.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| OBEROIRLTY | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | OBEROIRLTY.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ONGC | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ONGC.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| PIIND | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | PIIND.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| POLYCAB | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | POLYCAB.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| POWERGRID | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | POWERGRID.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| RELIANCE | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | RELIANCE.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| SHRIRAMFIN | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | SHRIRAMFIN.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| SUNPHARMA | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | SUNPHARMA.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| SUZLON | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | SUZLON.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| TATACONSUM | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | TATACONSUM.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| TATASTEEL | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | TATASTEEL.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| TITAN | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | TITAN.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| TRENT | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | TRENT.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| ULTRACEMCO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | ULTRACEMCO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| UNOMINDA | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | UNOMINDA.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |
| WIPRO | Date,Open,High,Low,Close,Volume,Symbol | 2026-06-15 onward until at least one valid next close after 2026-06-12 | WIPRO.csv | reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import | Date parseable; numeric OHLCV; Symbol matches internal symbol; no missing Close; no production cache writes. | Manual import remains research-only and must be vendor/source documented before fill recertification. |

## Manual Import Instructions
Place one CSV per symbol under `reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import` using the filename pattern `<SYMBOL>.csv`, or use the generated template `reports/strategy_arena/price_action_breakout_52w_vendor_comparison/manual_import_template/price_action_52w_manual_ohlcv_template.csv`. Required columns are `Date`, `Open`, `High`, `Low`, `Close`, `Volume`, and `Symbol`. The minimum useful row is the first valid trading day after `2026-06-12`, expected around `2026-06-15`, but a wider vendor extract is preferred.

## Interpretation
If an approved package such as `yfinance` is installed in the bundled runtime, rerun this script and then rerun the data-upgrade/fill-realism test. If package installation is not desired, use the manual CSV import folder with source-documented OHLCV for the 52 required symbols.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:46:36
