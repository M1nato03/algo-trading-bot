# V0.8 Research Market-Data Snapshot Refresh

Research-only external/source market-data snapshot refresh. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, root `data_cache`, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Snapshot refresh succeeded: `False`
- Files refreshed and fresh: `0`
- Failed files: `72`
- Stale after download: `0`
- Latest data date reached: ``
- Expected latest market date: `2026-06-03`
- V0.8 can rerun from snapshot: `False`
- Exact next task: `EXTERNAL_DOWNLOAD_FAILED`

## Source Script Classification
| script_path | exists | classification | reason | run_by_wrapper |
| --- | --- | --- | --- | --- |
| download_nifty500_cache.py | True | WRITES_CANONICAL_CACHE | Writes root data_cache and fetches broad external data. | False |
| daily_updater.py | True | WRITES_RUNTIME_STATE | Broad daily updater is not safe for targeted V0.8 snapshot refresh. | False |
| scripts/refresh_runtime_prices.py | True | WRITES_RUNTIME_STATE | Has dry-run mode, but write mode mutates runtime JSON; wrapper does not run it. | False |
| research/data_freshness_guard.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| research/research_data_freshness_rollout.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| research/full_system_historical_replay_v0.py | True | EXTERNAL_NETWORK_REQUIRED | Script uses external market/network data. | False |
| research/hmm_train_expanding_persistence.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| research/hmm_current_posture_refresh.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| research/hmm_regime_detector_validation.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| research/v0_8_external_data_refresh_runbook.py | True | RESEARCH_SAFE | Appears to write report/research outputs only. | False |
| reports/full_system_replay/nifty_benchmark_cache.csv | True | READ_ONLY_INPUT | Rows=4584; columns=Date,Close | False |
| reports/full_system_replay/gold_benchmark_cache.csv | True | READ_ONLY_INPUT | Rows=4288; columns=Date,Close | False |
| reports/full_system_replay/bharat_bond_benchmark_cache.csv | True | READ_ONLY_INPUT | Rows=1587; columns=Date,Close | False |
| reports/pool_a_champion_adapter/old_pool_a_champion_replay_trades.csv | True | READ_ONLY_INPUT | Rows=965; columns=entry_date,exit_date,ticker,entry_probability,entry_threshold,entry_regime,dist_sma_200,entry_volume | False |

## Download Plan
| symbol | yfinance_symbol | role | output_file |
| --- | --- | --- | --- |
| NIFTY | ^NSEI | NIFTY benchmark / HMM market series | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv |
| GOLDBEES | GOLDBEES.NS | Defensive sleeve gold benchmark | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv |
| EBBETF0430 | EBBETF0430.NS | Defensive sleeve Bharat Bond benchmark | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv |
| ADANIENT | ADANIENT.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv |
| ADANIPORTS | ADANIPORTS.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv |
| AIIL | AIIL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv |
| APARINDS | APARINDS.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv |
| APOLLOHOSP | APOLLOHOSP.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv |
| ASIANPAINT | ASIANPAINT.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv |
| AXISBANK | AXISBANK.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv |
| BAJAJFINSV | BAJAJFINSV.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv |
| BAJFINANCE | BAJFINANCE.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv |
| BEL | BEL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv |
| BHARTIARTL | BHARTIARTL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv |
| BLUESTARCO | BLUESTARCO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv |
| BSE | BSE.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv |
| CIPLA | CIPLA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv |
| COALINDIA | COALINDIA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv |
| DIXON | DIXON.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv |
| DRREDDY | DRREDDY.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv |
| EICHERMOT | EICHERMOT.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv |
| ETERNAL | ETERNAL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv |
| GODFRYPHLP | GODFRYPHLP.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv |
| GRASIM | GRASIM.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv |
| HCLTECH | HCLTECH.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv |
| HDFCBANK | HDFCBANK.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv |
| HDFCLIFE | HDFCLIFE.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv |
| HEROMOTOCO | HEROMOTOCO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv |
| HINDALCO | HINDALCO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv |
| HINDUNILVR | HINDUNILVR.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv |
| HYUNDAI | HYUNDAI.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv |
| ICICIBANK | ICICIBANK.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv |
| ICICIGI | ICICIGI.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv |
| INDHOTEL | INDHOTEL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv |
| INDIGO | INDIGO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv |
| INFY | INFY.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv |
| IRCTC | IRCTC.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv |
| ITC | ITC.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv |
| JSWSTEEL | JSWSTEEL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv |
| KOTAKBANK | KOTAKBANK.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv |
| LODHA | LODHA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv |
| LT | LT.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv |
| LUPIN | LUPIN.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv |
| M&M | M&M.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv |
| MARUTI | MARUTI.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv |
| MAXHEALTH | MAXHEALTH.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv |
| MAZDOCK | MAZDOCK.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv |
| MCX | MCX.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv |
| MEDANTA | MEDANTA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv |
| NATIONALUM | NATIONALUM.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv |
| NESTLEIND | NESTLEIND.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv |
| NTPC | NTPC.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv |
| OBEROIRLTY | OBEROIRLTY.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv |
| ONGC | ONGC.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv |
| PIIND | PIIND.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv |
| POLYCAB | POLYCAB.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv |
| POWERGRID | POWERGRID.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv |
| RELIANCE | RELIANCE.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv |
| SBIN | SBIN.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv |
| SHRIRAMFIN | SHRIRAMFIN.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv |
| SUNPHARMA | SUNPHARMA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv |
| SUZLON | SUZLON.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv |
| TATACONSUM | TATACONSUM.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv |
| TATASTEEL | TATASTEEL.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv |
| TCS | TCS.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv |
| TECHM | TECHM.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv |
| TITAN | TITAN.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv |
| TRENT | TRENT.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv |
| ULTRACEMCO | ULTRACEMCO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv |
| UNOMINDA | UNOMINDA.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv |
| WIPRO | WIPRO.NS | Old Pool A reference traded symbol | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv |

## Refresh Actions
| symbol | yfinance_symbol | output_file | action_status | error | started_at | finished_at |
| --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:08 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:08 | 2026-06-13T17:14:09 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:14:09 | 2026-06-13T17:14:09 |

## Snapshot Manifest
| symbol | yfinance_symbol | output_file | latest_data_date | source | status | error | row_count |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv |  | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 0 |

## Validation Summary
| symbol | yfinance_symbol | output_file | row_count | latest_data_date | expected_latest_market_date | ohlcv_columns_present | duplicate_dates | missing_close | missing_volume | timezone_normalized | freshness_status | error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | 0 |  | 2026-06-03 |  |  |  |  | False | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |

## Failures Or Stale Outputs
| symbol | yfinance_symbol | freshness_status | latest_data_date | error |
| --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| GOLDBEES | GOLDBEES.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| EBBETF0430 | EBBETF0430.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ADANIENT | ADANIENT.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ADANIPORTS | ADANIPORTS.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| AIIL | AIIL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| APARINDS | APARINDS.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| APOLLOHOSP | APOLLOHOSP.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ASIANPAINT | ASIANPAINT.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| AXISBANK | AXISBANK.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BAJAJFINSV | BAJAJFINSV.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BAJFINANCE | BAJFINANCE.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BEL | BEL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BHARTIARTL | BHARTIARTL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BLUESTARCO | BLUESTARCO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| BSE | BSE.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| CIPLA | CIPLA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| COALINDIA | COALINDIA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| DIXON | DIXON.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| DRREDDY | DRREDDY.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| EICHERMOT | EICHERMOT.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ETERNAL | ETERNAL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| GODFRYPHLP | GODFRYPHLP.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| GRASIM | GRASIM.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HCLTECH | HCLTECH.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HDFCBANK | HDFCBANK.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HDFCLIFE | HDFCLIFE.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HEROMOTOCO | HEROMOTOCO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HINDALCO | HINDALCO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HINDUNILVR | HINDUNILVR.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| HYUNDAI | HYUNDAI.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ICICIBANK | ICICIBANK.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ICICIGI | ICICIGI.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| INDHOTEL | INDHOTEL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| INDIGO | INDIGO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| INFY | INFY.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| IRCTC | IRCTC.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ITC | ITC.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| JSWSTEEL | JSWSTEEL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| KOTAKBANK | KOTAKBANK.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| LODHA | LODHA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| LT | LT.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| LUPIN | LUPIN.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| M&M | M&M.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| MARUTI | MARUTI.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| MAXHEALTH | MAXHEALTH.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| MAZDOCK | MAZDOCK.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| MCX | MCX.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| MEDANTA | MEDANTA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| NATIONALUM | NATIONALUM.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| NESTLEIND | NESTLEIND.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| NTPC | NTPC.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| OBEROIRLTY | OBEROIRLTY.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ONGC | ONGC.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| PIIND | PIIND.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| POLYCAB | POLYCAB.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| POWERGRID | POWERGRID.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| RELIANCE | RELIANCE.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| SBIN | SBIN.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| SHRIRAMFIN | SHRIRAMFIN.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| SUNPHARMA | SUNPHARMA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| SUZLON | SUZLON.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TATACONSUM | TATACONSUM.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TATASTEEL | TATASTEEL.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TCS | TCS.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TECHM | TECHM.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TITAN | TITAN.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| TRENT | TRENT.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| ULTRACEMCO | ULTRACEMCO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| UNOMINDA | UNOMINDA.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |
| WIPRO | WIPRO.NS | DOWNLOAD_FAILED |  | yfinance unavailable: No module named 'yfinance' |

## Replay Integration Status
The snapshot was written under `reports/research_snapshots/v0_8_market_data_refresh/data_cache/`. Current V0.8 replay code is not modified by this task. If `replay_accepts_data_dir` is false, the next step is to patch the replay to accept a research-only data directory before rerunning V0.8 from the snapshot.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-13T17:14:09
