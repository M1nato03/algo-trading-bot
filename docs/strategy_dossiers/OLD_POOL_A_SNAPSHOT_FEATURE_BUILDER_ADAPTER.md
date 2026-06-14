# Old Pool A Snapshot Feature Builder Adapter

Research-only feature-builder adapter. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Readiness decision: `OLD_POOL_A_FEATURE_BUILDER_BLOCKED_SIDE_EFFECT_RISK`
- Feature builder ready: `False`
- Feature sample emitted: `True`
- Feature columns count: `16`
- Model contract available: `True`
- Scaler contract available: `False`
- PIT universe available: `True`
- Missing dependencies: ``
- Side-effect risk: `True`
- Hard warning: `This does not authorize live trading, broker execution, tiny paper, or production routing.`

The archive feature formulas were mirrored into a research-only adapter without importing or running archive modules. A snapshot feature sample was emitted from the V0.8 research snapshot. The adapter is not enough to create a signal surface yet because research dependencies are missing and archive scripts still need a side-effect-free signal/replay wrapper.

## Feature Logic Found
| feature_order | feature_name | adapter_formula_status | formula | lookback_window | required_input | source_file | data_source_mode |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | RSI_14 | MIRRORED_FROM_ARCHIVE | Wilder RSI over 14 periods from Close. | 14 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 2 | MACD_Hist | MIRRORED_FROM_ARCHIVE | EMA12(Close) - EMA26(Close), minus EMA9 signal. | 12/26/9 EMA | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 3 | HV_20 | MIRRORED_FROM_ARCHIVE | 20-day rolling std of daily returns times sqrt(252). | 20 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 4 | Dist_SMA_200 | MIRRORED_FROM_ARCHIVE | (Close - SMA200) / SMA200 * 100. | 200 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 5 | india_vix | MIRRORED_FROM_ARCHIVE | Neutral placeholder 0.0 in archive contract. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 6 | brent_crude_pct | MIRRORED_FROM_ARCHIVE | Neutral placeholder 0.0 in archive contract. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 7 | usdinr_change | MIRRORED_FROM_ARCHIVE | Neutral placeholder 0.0 in archive contract. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 8 | volume_ratio_20d | MIRRORED_FROM_ARCHIVE | Volume divided by 20-day average volume. | 20 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 9 | price_to_52w_high | MIRRORED_FROM_ARCHIVE | Close divided by rolling 252-day high with min 60. | 252 min 60 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 10 | sector_relative_strength | MIRRORED_FROM_ARCHIVE | Ticker 20D return minus cross-sectional average 20D return by date. |  | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 11 | Sector | MIRRORED_FROM_ARCHIVE | Mapped from archive/universe_metadata.json, Unknown fallback. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 12 | Log_Market_Cap | MIRRORED_FROM_ARCHIVE | Log clipped market cap from archive/universe_metadata.json. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 13 | Sector_Relative_RSI | MIRRORED_FROM_ARCHIVE | Z-score of RSI_14 within Date/Sector group. |  | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 14 | BBW_20 | MIRRORED_FROM_ARCHIVE | Bollinger band width over SMA20 and 2*rolling std20. | 20 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 15 | OBV_ROC_5D | MIRRORED_FROM_ARCHIVE | 5-day rate of change of cumulative OBV. | 5 | OHLCV | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |
| 16 | Sentiment_Score_Lag1 | MIRRORED_FROM_ARCHIVE | Neutral placeholder 0.0 in archive contract. |  | metadata_or_neutral_placeholder | archive/walk_forward_engine.py | RESEARCH_SNAPSHOT |

## Source Inventory
| source | path | exists | role | safe_to_import | side_effect_risk | write_risk_if_run | row_count | min_date | max_date | columns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| archive_walk_forward_engine | archive/walk_forward_engine.py | True | authoritative feature formulas and model training loop | False | Imports require xgboost; main writes archive/walk_forward_oos_signals.parquet. | archive/walk_forward_oos_signals.parquet |  |  |  |  |
| archive_pool_a_daily_scanner_api | archive/pool_a_daily_scanner_api.py | True | daily scanner context only, not walk-forward feature contract | False | Scanner/API module should not be imported for research adapter without deeper review. | derived scanner outputs |  |  |  |  |
| snapshot_data_dir | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | feature input source | True |  |  | 72 |  |  | csv_files |
| archive_universe_metadata | archive/universe_metadata.json | True | sector and market-cap metadata | True |  |  |  |  |  | json |
| pit_membership | reports/pit_universe/pit_index_membership.csv | True | PIT universe contract evidence | True |  |  | 3005 |  |  | symbol,company_name_raw,index_name,inclusion_date,exclusion_date,membership_start,membership_end,source_id,source_sheet_or_file,source_confidence,symbol_resolution_status,symbol_resolution_candidates,notes |
| prior_signal_surface_audit | reports/full_system_replay_snapshot_components/v0_8_old_pool_a_signal_surface_dependency_inventory.csv | True | previous blocker evidence | True |  |  | 14 |  |  | dependency,path,role,exists,read_only,snapshot_compatible,archive_canonical_dependency,runtime_mutation_risk,blocker_reason,row_count,date_column,min_date,max_date,columns,missing_close_files |
| archive_walk_forward_trades | archive/walk_forward_trades.csv | True | comparison only | True |  |  | 965 | 2017-01-02 | 2026-03-30 | entry_date,exit_date,ticker,entry_probability,entry_threshold,entry_regime,dist_sma_200,entry_volume,risk_amount,risk_per_share,capital_cap,shares,entry_price,exit_price,exit_reason,atr_14,initial_stop_loss_price,stop_loss_price |
| archive_walk_forward_equity | archive/walk_forward_equity.csv | True | comparison only | True |  |  | 2304 | 2017-01-02 | 2026-04-30 | Date,Cash,Open_Positions,Open_Market_Value,Total_Equity,Running_Max,Drawdown_Pct |

## Actions
| action | status | output | mutation_performed | notes |
| --- | --- | --- | --- | --- |
| READ_ARCHIVE_FEATURE_CONTRACT | COMPLETED | reports/full_system_replay_snapshot_components/old_pool_a_snapshot_feature_contract.csv | False | Parsed FEATURE_COLUMNS from archive/walk_forward_engine.py without importing the module. |
| MIRROR_FEATURE_FORMULAS | COMPLETED | reports/full_system_replay_snapshot_components/old_pool_a_snapshot_feature_contract.csv | False | Implemented minimal formulas in research adapter; archive module was not imported. |
| BUILD_SNAPSHOT_FEATURE_SAMPLE | COMPLETED | reports/full_system_replay_snapshot_components/old_pool_a_snapshot_feature_sample.csv | False | Rows=150 from 5 requested symbols. |
| CHECK_RESEARCH_DEPENDENCIES | COMPLETED | reports/full_system_replay_snapshot_components/old_pool_a_snapshot_feature_builder_readiness.csv | False | xgboost=True; sklearn=True; pyarrow_or_fastparquet=True |

## Feature Sample
| Date | symbol | data_source_mode | RSI_14 | MACD_Hist | HV_20 | Dist_SMA_200 | india_vix | brent_crude_pct | usdinr_change | volume_ratio_20d | price_to_52w_high | sector_relative_strength | Sector | Log_Market_Cap | Sector_Relative_RSI | BBW_20 | OBV_ROC_5D | Sentiment_Score_Lag1 | ATR_14 | Is_Prof_20D |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-05-04 | ADANIPORTS | RESEARCH_SNAPSHOT | 78.58181583581847 | 15.216199701306536 | 0.287035805027097 | 20.36309056797874 | 0.0 | 0.0 | 0.0 | 1.8696867729640902 | 1.0 | 0.19663103559318712 | Industrials | 28.98176168037294 | 0.0 | 0.2516323221885118 | 0.002968801687946502 | 0.0 | 43.9571533203125 | 0.0 |
| 2026-05-04 | BHARTIARTL | RESEARCH_SNAPSHOT | 45.03841737491155 | 4.358180061319585 | 0.2033872539549849 | -6.9611375908583035 | 0.0 | 0.0 | 0.0 | 1.2185215108512926 | 0.8448236079146854 | -0.047425140184409395 | Communication Services | 30.075016645091345 | 0.0 | 0.05490666837096193 | -0.003984349850406908 | 0.0 | 36.09287806919648 | 0.0 |
| 2026-05-04 | CIPLA | RESEARCH_SNAPSHOT | 65.97126155690174 | 11.944393717048106 | 0.237039360956976 | -7.685765383136206 | 0.0 | 0.0 | 0.0 | 0.5663052964796893 | 0.8024765686413279 | 0.05126820694371499 | Healthcare | 27.68376193302941 | 0.0 | 0.14674316006747587 | -0.0009319632161178374 | 0.0 | 25.600001743861608 | 0.0 |
| 2026-05-04 | HDFCBANK | RESEARCH_SNAPSHOT | 44.26035595216228 | 0.7310166865327847 | 0.3072226622871306 | -16.872199284717578 | 0.0 | 0.0 | 0.0 | 0.7387015390347023 | 0.7694737936894869 | -0.03036805807453262 | Financial Services | 30.109876881241675 | 0.0 | 0.07325606334005758 | -0.01567666523430603 | 0.0 | 15.360713413783483 | 0.0 |
| 2026-05-04 | INFY | RESEARCH_SNAPSHOT | 34.14554513138951 | -8.964435001963132 | 0.3503845967439691 | -20.62332679785773 | 0.0 | 0.0 | 0.0 | 0.5457106476081643 | 0.6914427687609235 | -0.1701060442779601 | Technology | 29.196623144958647 | 0.0 | 0.22756173838979815 | 1.3922514638612816e-05 | 0.0 | 32.600001743861604 | 0.0 |
| 2026-05-05 | ADANIPORTS | RESEARCH_SNAPSHOT | 74.62783635460391 | 14.658802966853528 | 0.29718350142206956 | 19.026877548738756 | 0.0 | 0.0 | 0.0 | 1.1095377852483101 | 0.989900163070977 | 0.19055791090720337 | Industrials | 28.98176168037294 | 0.0 | 0.24368064599876355 | -0.0006002140850863095 | 0.0 | 43.17144775390625 | 0.0 |
| 2026-05-05 | BHARTIARTL | RESEARCH_SNAPSHOT | 41.54471614393674 | 0.5139759446773713 | 0.20821408948668382 | -8.003367347240257 | 0.0 | 0.0 | 0.0 | 1.2747503559255962 | 0.8351135230790053 | -0.04562534796096533 | Communication Services | 30.075016645091345 | 0.0 | 0.05186619960788125 | -0.020822867446063455 | 0.0 | 36.642874581473244 | 1.0 |
| 2026-05-05 | CIPLA | RESEARCH_SNAPSHOT | 65.50371572875443 | 11.243256567590644 | 0.23816451696448832 | -7.727393663386668 | 0.0 | 0.0 | 0.0 | 0.563342807246198 | 0.801695101433343 | 0.057539795585602585 | Healthcare | 27.68376193302941 | 0.0 | 0.14840226165631012 | -0.0004055799607429869 | 0.0 | 25.9857177734375 | 0.0 |
| 2026-05-05 | HDFCBANK | RESEARCH_SNAPSHOT | 42.086365654489434 | 0.47674593328607884 | 0.2950772120957389 | -17.53290787311151 | 0.0 | 0.0 | 0.0 | 0.9947826937667257 | 0.762464181240123 | -0.051357763959993516 | Financial Services | 30.109876881241675 | 0.0 | 0.07278853319464726 | -0.016479435880126854 | 0.0 | 15.046430315290179 | 0.0 |
| 2026-05-05 | INFY | RESEARCH_SNAPSHOT | 36.580765231002864 | -6.795571950519758 | 0.3521459751951423 | -19.850874448112393 | 0.0 | 0.0 | 0.0 | 0.5801076705100519 | 0.6971830639979854 | -0.15111459457184712 | Technology | 29.196623144958647 | 0.0 | 0.2323204253244563 | 0.0055508488865931935 | 0.0 | 31.128574916294642 | 0.0 |
| 2026-05-06 | ADANIPORTS | RESEARCH_SNAPSHOT | 76.32612370295172 | 14.517438051143309 | 0.29152325784823924 | 20.50352226643779 | 0.0 | 0.0 | 0.0 | 0.7527656677109358 | 1.0 | 0.20480867640531514 | Industrials | 28.98176168037294 | 0.0 | 0.23037597698341253 | -0.00025898851471676263 | 0.0 | 43.028590611049104 | 0.0 |
| 2026-05-06 | BHARTIARTL | RESEARCH_SNAPSHOT | 47.32778436242206 | -0.12894147084940455 | 0.20172734269040565 | -6.576770018237017 | 0.0 | 0.0 | 0.0 | 0.6315294230474451 | 0.847875337574346 | -0.05930048419084051 | Communication Services | 30.075016645091345 | 0.0 | 0.051584858927797884 | -0.022384009384658725 | 0.0 | 36.19287109375005 | 0.0 |
| 2026-05-06 | CIPLA | RESEARCH_SNAPSHOT | 70.77162717969046 | 12.113206863234183 | 0.24559785982999424 | -5.564325097462875 | 0.0 | 0.0 | 0.0 | 0.9993123441564621 | 0.8201491010081954 | 0.07357248643099872 | Healthcare | 27.68376193302941 | 0.0 | 0.15515691259442393 | 0.0006113767223985984 | 0.0 | 27.857151576450892 | 0.0 |
| 2026-05-06 | HDFCBANK | RESEARCH_SNAPSHOT | 50.94837037706321 | 1.9409613505955097 | 0.31516318122078185 | -14.854841338223283 | 0.0 | 0.0 | 0.0 | 0.9276334680217969 | 0.7864053397113434 | -0.029357547433030165 | Financial Services | 30.109876881241675 | 0.0 | 0.06929771210839271 | -0.004420654122055626 | 0.0 | 14.960719517299108 | 0.0 |
| 2026-05-06 | INFY | RESEARCH_SNAPSHOT | 35.013884425596615 | -5.492016222353705 | 0.33356024515850113 | -20.483397869895985 | 0.0 | 0.0 | 0.0 | 0.7143506256126461 | 0.6907325822255286 | -0.18972313121244316 | Technology | 29.196623144958647 | 0.0 | 0.23124832819637609 | 0.0007346234241780447 | 0.0 | 31.250008719308035 | 0.0 |
| 2026-05-07 | ADANIPORTS | RESEARCH_SNAPSHOT | 72.83355675566386 | 12.135027751904865 | 0.2582771253351432 | 19.31686460265536 | 0.0 | 0.0 | 0.0 | 0.8703619584101189 | 0.9911342449424574 | 0.16571154386791037 | Industrials | 28.98176168037294 | 0.0 | 0.22512578148108225 | 0.0013201047389443039 | 0.0 | 44.35716029575893 | 0.0 |
| 2026-05-07 | BHARTIARTL | RESEARCH_SNAPSHOT | 46.065256768992604 | -0.9458275427359402 | 0.1918770184793523 | -6.912983992415296 | 0.0 | 0.0 | 0.0 | 0.92705210339826 | 0.8445924154185978 | -0.0454104060797554 | Communication Services | 30.075016645091345 | 0.0 | 0.05233064306378449 | -0.018906887580084065 | 0.0 | 36.26429966517862 | 0.0 |
| 2026-05-07 | CIPLA | RESEARCH_SNAPSHOT | 69.98435190734003 | 11.80144916241536 | 0.2464840126402782 | -5.667690697101143 | 0.0 | 0.0 | 0.0 | 0.6954086343920248 | 0.8188867929913912 | 0.09379528173842859 | Healthcare | 27.68376193302941 | 0.0 | 0.1599331048177256 | 0.000755788685752685 | 0.0 | 27.807155064174108 | 0.0 |
| 2026-05-07 | HDFCBANK | RESEARCH_SNAPSHOT | 50.775845682363595 | 2.821622992302089 | 0.23774614332031924 | -14.816458827432324 | 0.0 | 0.0 | 0.0 | 1.2437317658973137 | 0.7859117075779162 | -0.05117742787829645 | Financial Services | 30.109876881241675 | 0.0 | 0.06353759919353112 | -0.004091030817195235 | 0.0 | 14.764290945870536 | 0.0 |
| 2026-05-07 | INFY | RESEARCH_SNAPSHOT | 34.35954911564997 | -4.378200883550427 | 0.3308943674356658 | -20.67569612905563 | 0.0 | 0.0 | 0.0 | 0.8835316656558269 | 0.6880695452566749 | -0.1629189916482871 | Technology | 29.196623144958647 | 0.0 | 0.22557519869235773 | -0.005654144732210221 | 0.0 | 30.821437290736608 | 0.0 |

## Readiness
| feature_builder_ready | readiness_decision | feature_sample_emitted | feature_columns_count | missing_feature_columns | sample_missing_symbols | model_contract_available | scaler_contract_available | pit_universe_available | missing_dependencies | side_effect_risk | exact_next_task | hard_warning | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| False | OLD_POOL_A_FEATURE_BUILDER_BLOCKED_SIDE_EFFECT_RISK | True | 16 |  |  | True | False | True |  | True | STOP_AT_CERTIFIED_ARCHIVE_REFERENCE | This does not authorize live trading, broker execution, tiny paper, or production routing. | 2026-06-15T03:17:05 |

## Exact Next Task
STOP_AT_CERTIFIED_ARCHIVE_REFERENCE

<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_START -->
## Final Shadow Governance Lock
- Final label: `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`
- Old Pool A status: `CERTIFIED_ARCHIVE_REFERENCE_ONLY`
- Old Pool A snapshot-native: `False`
- Dashboard shadow allowed: `True`
- Research comparison allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER`

This dossier is superseded by `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` for V0.8 governance. Stop chasing Old Pool A snapshot-native status unless a future explicit task provides a certified scaler/model contract and a side-effect-free simulator wrapper.
<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_END -->
