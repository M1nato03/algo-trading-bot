# V0.8 Research Market-Data Snapshot Refresh

Research-only external/source market-data snapshot refresh. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, root `data_cache`, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Snapshot refresh succeeded: `True`
- Files refreshed and fresh: `72`
- Failed files: `0`
- Stale after download: `0`
- Latest data date reached: `2026-06-12`
- Expected latest market date: `2026-06-03`
- V0.8 can rerun from snapshot: `False`
- Exact next task: `PATCH_REPLAY_TO_ACCEPT_DATA_DIR`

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
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | REFRESHED |  | 2026-06-13T17:25:14 | 2026-06-13T17:25:22 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | REFRESHED |  | 2026-06-13T17:25:22 | 2026-06-13T17:25:22 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | REFRESHED |  | 2026-06-13T17:25:22 | 2026-06-13T17:25:23 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | REFRESHED |  | 2026-06-13T17:25:23 | 2026-06-13T17:25:24 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | REFRESHED |  | 2026-06-13T17:25:24 | 2026-06-13T17:25:25 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | REFRESHED |  | 2026-06-13T17:25:25 | 2026-06-13T17:25:26 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | REFRESHED |  | 2026-06-13T17:25:26 | 2026-06-13T17:25:26 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | REFRESHED |  | 2026-06-13T17:25:26 | 2026-06-13T17:25:27 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | REFRESHED |  | 2026-06-13T17:25:27 | 2026-06-13T17:25:28 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | REFRESHED |  | 2026-06-13T17:25:28 | 2026-06-13T17:25:29 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | REFRESHED |  | 2026-06-13T17:25:29 | 2026-06-13T17:25:30 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | REFRESHED |  | 2026-06-13T17:25:30 | 2026-06-13T17:25:30 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | REFRESHED |  | 2026-06-13T17:25:30 | 2026-06-13T17:25:31 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | REFRESHED |  | 2026-06-13T17:25:31 | 2026-06-13T17:25:31 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | REFRESHED |  | 2026-06-13T17:25:31 | 2026-06-13T17:25:33 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | REFRESHED |  | 2026-06-13T17:25:33 | 2026-06-13T17:25:33 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | REFRESHED |  | 2026-06-13T17:25:33 | 2026-06-13T17:25:33 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | REFRESHED |  | 2026-06-13T17:25:33 | 2026-06-13T17:25:34 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | REFRESHED |  | 2026-06-13T17:25:34 | 2026-06-13T17:25:35 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | REFRESHED |  | 2026-06-13T17:25:35 | 2026-06-13T17:25:35 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | REFRESHED |  | 2026-06-13T17:25:35 | 2026-06-13T17:25:36 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | REFRESHED |  | 2026-06-13T17:25:36 | 2026-06-13T17:25:37 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | REFRESHED |  | 2026-06-13T17:25:37 | 2026-06-13T17:25:37 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | REFRESHED |  | 2026-06-13T17:25:37 | 2026-06-13T17:25:38 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | REFRESHED |  | 2026-06-13T17:25:38 | 2026-06-13T17:25:39 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | REFRESHED |  | 2026-06-13T17:25:39 | 2026-06-13T17:25:40 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | REFRESHED |  | 2026-06-13T17:25:40 | 2026-06-13T17:25:40 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | REFRESHED |  | 2026-06-13T17:25:40 | 2026-06-13T17:25:41 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | REFRESHED |  | 2026-06-13T17:25:41 | 2026-06-13T17:25:42 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | REFRESHED |  | 2026-06-13T17:25:42 | 2026-06-13T17:25:42 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | REFRESHED |  | 2026-06-13T17:25:42 | 2026-06-13T17:25:43 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | REFRESHED |  | 2026-06-13T17:25:43 | 2026-06-13T17:25:43 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | REFRESHED |  | 2026-06-13T17:25:43 | 2026-06-13T17:25:43 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | REFRESHED |  | 2026-06-13T17:25:43 | 2026-06-13T17:25:44 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | REFRESHED |  | 2026-06-13T17:25:44 | 2026-06-13T17:25:45 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | REFRESHED |  | 2026-06-13T17:25:45 | 2026-06-13T17:25:46 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | REFRESHED |  | 2026-06-13T17:25:46 | 2026-06-13T17:25:46 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | REFRESHED |  | 2026-06-13T17:25:46 | 2026-06-13T17:25:47 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | REFRESHED |  | 2026-06-13T17:25:47 | 2026-06-13T17:25:48 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | REFRESHED |  | 2026-06-13T17:25:48 | 2026-06-13T17:25:49 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | REFRESHED |  | 2026-06-13T17:25:49 | 2026-06-13T17:25:49 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | REFRESHED |  | 2026-06-13T17:25:49 | 2026-06-13T17:25:50 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | REFRESHED |  | 2026-06-13T17:25:50 | 2026-06-13T17:25:50 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | REFRESHED |  | 2026-06-13T17:25:50 | 2026-06-13T17:25:51 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | REFRESHED |  | 2026-06-13T17:25:51 | 2026-06-13T17:25:51 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | REFRESHED |  | 2026-06-13T17:25:51 | 2026-06-13T17:25:52 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | REFRESHED |  | 2026-06-13T17:25:52 | 2026-06-13T17:25:52 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | REFRESHED |  | 2026-06-13T17:25:52 | 2026-06-13T17:25:53 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | REFRESHED |  | 2026-06-13T17:25:53 | 2026-06-13T17:25:53 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | REFRESHED |  | 2026-06-13T17:25:53 | 2026-06-13T17:25:54 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | REFRESHED |  | 2026-06-13T17:25:54 | 2026-06-13T17:25:55 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | REFRESHED |  | 2026-06-13T17:25:55 | 2026-06-13T17:25:56 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | REFRESHED |  | 2026-06-13T17:25:56 | 2026-06-13T17:25:57 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | REFRESHED |  | 2026-06-13T17:25:57 | 2026-06-13T17:25:58 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | REFRESHED |  | 2026-06-13T17:25:58 | 2026-06-13T17:25:59 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | REFRESHED |  | 2026-06-13T17:25:59 | 2026-06-13T17:26:00 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | REFRESHED |  | 2026-06-13T17:26:00 | 2026-06-13T17:26:00 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | REFRESHED |  | 2026-06-13T17:26:00 | 2026-06-13T17:26:01 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | REFRESHED |  | 2026-06-13T17:26:01 | 2026-06-13T17:26:01 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | REFRESHED |  | 2026-06-13T17:26:01 | 2026-06-13T17:26:02 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | REFRESHED |  | 2026-06-13T17:26:02 | 2026-06-13T17:26:04 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | REFRESHED |  | 2026-06-13T17:26:04 | 2026-06-13T17:26:04 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | REFRESHED |  | 2026-06-13T17:26:04 | 2026-06-13T17:26:05 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | REFRESHED |  | 2026-06-13T17:26:05 | 2026-06-13T17:26:07 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | REFRESHED |  | 2026-06-13T17:26:07 | 2026-06-13T17:26:08 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | REFRESHED |  | 2026-06-13T17:26:08 | 2026-06-13T17:26:08 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | REFRESHED |  | 2026-06-13T17:26:08 | 2026-06-13T17:26:08 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | REFRESHED |  | 2026-06-13T17:26:08 | 2026-06-13T17:26:09 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | REFRESHED |  | 2026-06-13T17:26:09 | 2026-06-13T17:26:10 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | REFRESHED |  | 2026-06-13T17:26:10 | 2026-06-13T17:26:11 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | REFRESHED |  | 2026-06-13T17:26:11 | 2026-06-13T17:26:12 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | REFRESHED |  | 2026-06-13T17:26:12 | 2026-06-13T17:26:14 |

## Snapshot Manifest
| symbol | yfinance_symbol | output_file | latest_data_date | source | status | error | row_count |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | 2026-06-12 | yfinance | FRESH |  | 4595 |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | 2026-06-12 | yfinance | FRESH |  | 4299 |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | 2026-06-12 | yfinance | FRESH |  | 1598 |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | 2026-06-12 | yfinance | FRESH |  | 5948 |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | 2026-06-12 | yfinance | FRESH |  | 4572 |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | 2026-06-12 | yfinance | FRESH |  | 532 |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | 2026-06-12 | yfinance | FRESH |  | 5418 |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | 2026-06-12 | yfinance | FRESH |  | 6882 |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | 2026-06-12 | yfinance | FRESH |  | 5949 |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | 2026-06-12 | yfinance | FRESH |  | 5915 |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | 2026-06-12 | yfinance | FRESH |  | 2312 |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | 2026-06-12 | yfinance | FRESH |  | 7643 |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | 2026-06-12 | yfinance | FRESH |  | 3849 |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | 2026-06-12 | yfinance | FRESH |  | 2159 |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | 2026-06-12 | yfinance | FRESH |  | 1210 |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | 2026-06-12 | yfinance | FRESH |  | 6856 |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | 2026-06-12 | yfinance | FRESH |  | 5920 |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | 2026-06-12 | yfinance | FRESH |  | 2117 |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | 2026-06-12 | yfinance | FRESH |  | 408 |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | 2026-06-12 | yfinance | FRESH |  | 2152 |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | 2026-06-12 | yfinance | FRESH |  | 5949 |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | 2026-06-12 | yfinance | FRESH |  | 2614 |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | 2026-06-12 | yfinance | FRESH |  | 1652 |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | 2026-06-12 | yfinance | FRESH |  | 5726 |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | 2026-06-12 | yfinance | FRESH |  | 6208 |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | 2026-06-12 | yfinance | FRESH |  | 1276 |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | 2026-06-12 | yfinance | FRESH |  | 5949 |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | 2026-06-12 | yfinance | FRESH |  | 6157 |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | 2026-06-12 | yfinance | FRESH |  | 7642 |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | 2026-06-12 | yfinance | FRESH |  | 5682 |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | 2026-06-12 | yfinance | FRESH |  | 1439 |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | 2026-06-12 | yfinance | FRESH |  | 1404 |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | 2026-06-12 | yfinance | FRESH |  | 3518 |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | 2026-06-12 | yfinance | FRESH |  | 881 |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | 2026-06-12 | yfinance | FRESH |  | 6774 |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | 2026-06-12 | yfinance | FRESH |  | 5919 |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | 2026-06-12 | yfinance | FRESH |  | 5335 |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | 2026-06-12 | yfinance | FRESH |  | 3859 |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | 2026-06-12 | yfinance | FRESH |  | 3698 |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | 2026-06-12 | yfinance | FRESH |  | 1770 |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | 2026-06-12 | yfinance | FRESH |  | 4608 |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | 2026-06-12 | yfinance | FRESH |  | 7642 |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | 2026-06-12 | yfinance | FRESH |  | 5949 |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | 2026-06-12 | yfinance | FRESH |  | 5094 |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | 2026-06-12 | yfinance | FRESH |  | 7641 |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | 2026-06-12 | yfinance | FRESH |  | 5917 |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | 2026-06-12 | yfinance | FRESH |  | 4883 |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | 2026-06-12 | yfinance | FRESH |  | 5946 |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | 2026-06-12 | yfinance | FRESH |  | 5916 |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | 2026-06-12 | yfinance | FRESH |  | 4776 |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | 2026-06-12 | yfinance | FRESH |  | 7644 |

## Validation Summary
| symbol | yfinance_symbol | output_file | row_count | latest_data_date | expected_latest_market_date | ohlcv_columns_present | duplicate_dates | missing_close | missing_volume | timezone_normalized | freshness_status | error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY | ^NSEI | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NIFTY.csv | 4595 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| GOLDBEES | GOLDBEES.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GOLDBEES.csv | 4299 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| EBBETF0430 | EBBETF0430.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EBBETF0430.csv | 1598 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ADANIENT | ADANIENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIENT.csv | 5948 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ADANIPORTS | ADANIPORTS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ADANIPORTS.csv | 4572 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| AIIL | AIIL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AIIL.csv | 532 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| APARINDS | APARINDS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APARINDS.csv | 5418 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| APOLLOHOSP | APOLLOHOSP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/APOLLOHOSP.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ASIANPAINT | ASIANPAINT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ASIANPAINT.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| AXISBANK | AXISBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/AXISBANK.csv | 6882 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BAJAJ-AUTO | BAJAJ-AUTO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJ-AUTO.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BAJAJFINSV | BAJAJFINSV.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJAJFINSV.csv | 5915 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BAJFINANCE | BAJFINANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BAJFINANCE.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BEL | BEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BEL.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BHARTIARTL | BHARTIARTL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BHARTIARTL.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BLUESTARCO | BLUESTARCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BLUESTARCO.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| BSE | BSE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/BSE.csv | 2312 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| CIPLA | CIPLA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/CIPLA.csv | 7643 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| COALINDIA | COALINDIA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/COALINDIA.csv | 3849 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| DIXON | DIXON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DIXON.csv | 2159 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| DRREDDY | DRREDDY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/DRREDDY.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| EICHERMOT | EICHERMOT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/EICHERMOT.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ETERNAL | ETERNAL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ETERNAL.csv | 1210 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| GODFRYPHLP | GODFRYPHLP.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GODFRYPHLP.csv | 6856 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| GRASIM | GRASIM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/GRASIM.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HCLTECH | HCLTECH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HCLTECH.csv | 5920 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HDFCBANK | HDFCBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCBANK.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HDFCLIFE | HDFCLIFE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HDFCLIFE.csv | 2117 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HEROMOTOCO | HEROMOTOCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HEROMOTOCO.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HINDALCO | HINDALCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDALCO.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HINDUNILVR | HINDUNILVR.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HINDUNILVR.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| HYUNDAI | HYUNDAI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/HYUNDAI.csv | 408 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ICICIBANK | ICICIBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIBANK.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ICICIGI | ICICIGI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ICICIGI.csv | 2152 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| INDHOTEL | INDHOTEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDHOTEL.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| INDIGO | INDIGO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INDIGO.csv | 2614 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| INFY | INFY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/INFY.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| IRCTC | IRCTC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/IRCTC.csv | 1652 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ITC | ITC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ITC.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| JSWSTEEL | JSWSTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/JSWSTEEL.csv | 5726 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| KOTAKBANK | KOTAKBANK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/KOTAKBANK.csv | 6208 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| LODHA | LODHA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LODHA.csv | 1276 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| LT | LT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LT.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| LUPIN | LUPIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/LUPIN.csv | 6157 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| M&M | M&M.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/M&M.csv | 7642 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| MARUTI | MARUTI.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MARUTI.csv | 5682 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| MAXHEALTH | MAXHEALTH.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAXHEALTH.csv | 1439 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| MAZDOCK | MAZDOCK.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MAZDOCK.csv | 1404 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| MCX | MCX.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MCX.csv | 3518 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| MEDANTA | MEDANTA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/MEDANTA.csv | 881 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| NATIONALUM | NATIONALUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NATIONALUM.csv | 6774 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| NESTLEIND | NESTLEIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NESTLEIND.csv | 5919 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| NTPC | NTPC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/NTPC.csv | 5335 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| OBEROIRLTY | OBEROIRLTY.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/OBEROIRLTY.csv | 3859 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ONGC | ONGC.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ONGC.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| PIIND | PIIND.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/PIIND.csv | 3698 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| POLYCAB | POLYCAB.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POLYCAB.csv | 1770 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| POWERGRID | POWERGRID.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/POWERGRID.csv | 4608 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| RELIANCE | RELIANCE.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/RELIANCE.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| SBIN | SBIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SBIN.csv | 7642 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| SHRIRAMFIN | SHRIRAMFIN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SHRIRAMFIN.csv | 5949 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| SUNPHARMA | SUNPHARMA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUNPHARMA.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| SUZLON | SUZLON.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/SUZLON.csv | 5094 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TATACONSUM | TATACONSUM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATACONSUM.csv | 7641 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TATASTEEL | TATASTEEL.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TATASTEEL.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TCS | TCS.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TCS.csv | 5917 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TECHM | TECHM.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TECHM.csv | 4883 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TITAN | TITAN.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TITAN.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| TRENT | TRENT.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/TRENT.csv | 5946 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| ULTRACEMCO | ULTRACEMCO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/ULTRACEMCO.csv | 5916 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| UNOMINDA | UNOMINDA.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/UNOMINDA.csv | 4776 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |
| WIPRO | WIPRO.NS | reports/research_snapshots/v0_8_market_data_refresh/data_cache/WIPRO.csv | 7644 | 2026-06-12 | 2026-06-03 | Date | 0 |  |  | True | FRESH |  |

## Failures Or Stale Outputs
_No failed/stale outputs._

## Replay Integration Status
The snapshot was written under `reports/research_snapshots/v0_8_market_data_refresh/data_cache/`. Current V0.8 replay code is not modified by this task. If `replay_accepts_data_dir` is false, the next step is to patch the replay to accept a research-only data directory before rerunning V0.8 from the snapshot.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-13T17:26:16
