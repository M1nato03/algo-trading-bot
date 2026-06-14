# V0.8 Research Market-Data Snapshot Refresh

Research-only external/source market-data snapshot refresh. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, root `data_cache`, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Snapshot refresh succeeded: `False`
- Files refreshed and fresh: `0`
- Failed files: `72`
- Stale after download: `0`
- Latest data date reached: `2026-06-12`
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
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2026-06-13T17:42:09 | 2026-06-13T17:42:09 |

## Snapshot Manifest
| symbol | yfinance_symbol | output_file | latest_data_date | source | status | error | row_count |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4595 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4299 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1598 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5948 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4572 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 532 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5418 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 6882 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5949 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5915 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2312 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7643 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 3849 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2159 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1210 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 6856 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5920 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2117 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 408 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2152 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5949 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 2614 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1652 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5726 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 6208 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1276 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5949 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 6157 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7642 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5682 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1439 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1404 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 3518 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 881 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 6774 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5919 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5335 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 3859 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 3698 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 1770 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4608 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7642 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5949 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5094 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7641 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5917 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4883 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5946 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 5916 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 4776 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | 2026-06-12 | yfinance | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' | 7644 |

## Validation Summary
| symbol | yfinance_symbol | output_file | row_count | latest_data_date | expected_latest_market_date | ohlcv_columns_present | duplicate_dates | missing_close | missing_volume | timezone_normalized | freshness_status | error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | 4595 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | 4299 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | 1598 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | 5948 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | 4572 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | 532 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | 5418 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | 6882 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | 5915 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | 2312 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | 7643 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | 3849 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | 2159 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | 1210 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | 6856 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | 5920 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | 2117 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | 408 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | 2152 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | 2614 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | 1652 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | 5726 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | 6208 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | 1276 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | 6157 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | 7642 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | 5682 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | 1439 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | 1404 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | 3518 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | 881 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | 6774 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | 5919 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | 5335 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | 3859 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | 3698 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | 1770 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | 4608 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | 7642 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | 5094 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | 5917 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | 4883 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | 5916 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | 4776 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | DOWNLOAD_FAILED | yfinance unavailable: No module named 'yfinance' |

## Failures Or Stale Outputs
| symbol | yfinance_symbol | freshness_status | latest_data_date | error |
| --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| GOLDBEES | GOLDBEES.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| EBBETF0430 | EBBETF0430.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ADANIENT | ADANIENT.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ADANIPORTS | ADANIPORTS.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| AIIL | AIIL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| APARINDS | APARINDS.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| APOLLOHOSP | APOLLOHOSP.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ASIANPAINT | ASIANPAINT.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| AXISBANK | AXISBANK.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BAJAJFINSV | BAJAJFINSV.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BAJFINANCE | BAJFINANCE.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BEL | BEL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BHARTIARTL | BHARTIARTL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BLUESTARCO | BLUESTARCO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| BSE | BSE.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| CIPLA | CIPLA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| COALINDIA | COALINDIA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| DIXON | DIXON.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| DRREDDY | DRREDDY.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| EICHERMOT | EICHERMOT.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ETERNAL | ETERNAL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| GODFRYPHLP | GODFRYPHLP.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| GRASIM | GRASIM.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HCLTECH | HCLTECH.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HDFCBANK | HDFCBANK.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HDFCLIFE | HDFCLIFE.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HEROMOTOCO | HEROMOTOCO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HINDALCO | HINDALCO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HINDUNILVR | HINDUNILVR.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| HYUNDAI | HYUNDAI.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ICICIBANK | ICICIBANK.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ICICIGI | ICICIGI.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| INDHOTEL | INDHOTEL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| INDIGO | INDIGO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| INFY | INFY.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| IRCTC | IRCTC.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ITC | ITC.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| JSWSTEEL | JSWSTEEL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| KOTAKBANK | KOTAKBANK.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| LODHA | LODHA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| LT | LT.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| LUPIN | LUPIN.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| M&M | M&M.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| MARUTI | MARUTI.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| MAXHEALTH | MAXHEALTH.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| MAZDOCK | MAZDOCK.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| MCX | MCX.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| MEDANTA | MEDANTA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| NATIONALUM | NATIONALUM.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| NESTLEIND | NESTLEIND.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| NTPC | NTPC.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| OBEROIRLTY | OBEROIRLTY.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ONGC | ONGC.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| PIIND | PIIND.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| POLYCAB | POLYCAB.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| POWERGRID | POWERGRID.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| RELIANCE | RELIANCE.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| SBIN | SBIN.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| SHRIRAMFIN | SHRIRAMFIN.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| SUNPHARMA | SUNPHARMA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| SUZLON | SUZLON.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TATACONSUM | TATACONSUM.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TATASTEEL | TATASTEEL.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TCS | TCS.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TECHM | TECHM.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TITAN | TITAN.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| TRENT | TRENT.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| ULTRACEMCO | ULTRACEMCO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| UNOMINDA | UNOMINDA.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |
| WIPRO | WIPRO.NS | DOWNLOAD_FAILED | 2026-06-12 | yfinance unavailable: No module named 'yfinance' |

## Replay Integration Status
The snapshot was written under `reports/research_snapshots/v0_8_market_data_refresh/data_cache/`. If `replay_accepts_data_dir` is false, the next step is to patch the replay to accept a research-only data directory before rerunning V0.8 from the snapshot.

## How to rerun V0.8 from the research snapshot

Use the v0.8 replay `--data-dir` flag only with the isolated research snapshot directory:

```powershell
python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 --data-dir reports/research_snapshots/v0_8_market_data_refresh/data_cache
```

Default replay behavior is unchanged when `--data-dir` is omitted. In snapshot mode, the replay validates required `Date` and `Close` columns for NIFTY, GOLDBEES, EBBETF0430, and the Old Pool A traded-symbol snapshot files. If any required snapshot file is missing or invalid, the replay writes a fail-closed audit under `reports/full_system_replay_snapshot/` and does not fall back to root `data_cache` or report-local benchmark caches.

Snapshot-mode outputs:

- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_summary.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_equity_curve.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_drawdown.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_data_chain.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_report.md`

Important limitation: current v0.8 still consumes existing report-local component equity curves for Pool A, Pool B, and Low-Vol. Snapshot mode validates the required stock OHLCV files and replaces NIFTY, GOLDBEES, and the defensive sleeve benchmark inputs from the supplied research snapshot. Full raw component rebuilds from the snapshot remain a separate research task.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-13T17:42:10
