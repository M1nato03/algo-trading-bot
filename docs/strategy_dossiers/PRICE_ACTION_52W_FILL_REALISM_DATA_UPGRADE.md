# Price Action 52W Fill Realism Data Upgrade

Research-only fill-realism validation for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final fill realism label: `PRICE_ACTION_52W_FILL_REALISM_BLOCKED`
- Fill realism status: `BLOCK`
- Selected candidate variant: `VOL_TOP25_SKIP`
- OHLCV data available: `True`
- Baseline net/DD: `976.632%` / `-31.7092%`
- Next-open net/DD: `969.6843%` / `-32.219%`
- Delayed-close net/DD: `-30.1057%` / `-30.098%`
- Worse-of open/close net/DD: `939.8764%` / `-38.6165%`
- Arena rank eligible after fill realism: `False`
- Promotion eligible: `False`
- Exact next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## OHLCV Availability
| symbol | has_open | has_high | has_low | has_close | has_volume | missing_dates_count | usable_for_next_open_fill | usable_for_intraday_stop_proxy | usable_for_worse_of_open_close | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ADANIENT | True | True | True | True | True | 0 | True | True | True |  |
| ADANIPORTS | True | True | True | True | True | 0 | True | True | True |  |
| APARINDS | True | True | True | True | True | 0 | True | True | True |  |
| APOLLOHOSP | True | True | True | True | True | 0 | True | True | True |  |
| ASIANPAINT | True | True | True | True | True | 0 | True | True | True |  |
| AXISBANK | True | True | True | True | True | 0 | True | True | True |  |
| BAJAJ-AUTO | True | True | True | True | True | 0 | True | True | True |  |
| BAJAJFINSV | True | True | True | True | True | 0 | True | True | True |  |
| BAJFINANCE | True | True | True | True | True | 0 | True | True | True |  |
| BEL | True | True | True | True | True | 0 | True | True | True |  |
| BHARTIARTL | True | True | True | True | True | 0 | True | True | True |  |
| BLUESTARCO | True | True | True | True | True | 0 | True | True | True |  |
| BSE | True | True | True | True | True | 0 | True | True | True |  |
| CIPLA | True | True | True | True | True | 0 | True | True | True |  |
| COALINDIA | True | True | True | True | True | 0 | True | True | True |  |
| DIXON | True | True | True | True | True | 0 | True | True | True |  |
| DRREDDY | True | True | True | True | True | 0 | True | True | True |  |
| EICHERMOT | True | True | True | True | True | 0 | True | True | True |  |
| ETERNAL | True | True | True | True | True | 0 | True | True | True |  |
| GODFRYPHLP | True | True | True | True | True | 0 | True | True | True |  |
| GRASIM | True | True | True | True | True | 0 | True | True | True |  |
| HCLTECH | True | True | True | True | True | 0 | True | True | True |  |
| HDFCBANK | True | True | True | True | True | 0 | True | True | True |  |
| HDFCLIFE | True | True | True | True | True | 0 | True | True | True |  |
| HEROMOTOCO | True | True | True | True | True | 0 | True | True | True |  |
| HINDALCO | True | True | True | True | True | 0 | True | True | True |  |
| HINDUNILVR | True | True | True | True | True | 0 | True | True | True |  |
| ICICIBANK | True | True | True | True | True | 0 | True | True | True |  |
| ICICIGI | True | True | True | True | True | 0 | True | True | True |  |
| INDHOTEL | True | True | True | True | True | 0 | True | True | True |  |
| INDIGO | True | True | True | True | True | 0 | True | True | True |  |
| INFY | True | True | True | True | True | 0 | True | True | True |  |
| IRCTC | True | True | True | True | True | 0 | True | True | True |  |
| ITC | True | True | True | True | True | 0 | True | True | True |  |
| JSWSTEEL | True | True | True | True | True | 0 | True | True | True |  |
| KOTAKBANK | True | True | True | True | True | 0 | True | True | True |  |
| LT | True | True | True | True | True | 0 | True | True | True |  |
| LUPIN | True | True | True | True | True | 0 | True | True | True |  |
| M&M | True | True | True | True | True | 0 | True | True | True |  |
| MARUTI | True | True | True | True | True | 0 | True | True | True |  |
| MAXHEALTH | True | True | True | True | True | 0 | True | True | True |  |
| MAZDOCK | True | True | True | True | True | 0 | True | True | True |  |
| MCX | True | True | True | True | True | 0 | True | True | True |  |
| MEDANTA | True | True | True | True | True | 0 | True | True | True |  |
| NATIONALUM | True | True | True | True | True | 0 | True | True | True |  |
| NESTLEIND | True | True | True | True | True | 0 | True | True | True |  |
| NTPC | True | True | True | True | True | 0 | True | True | True |  |
| OBEROIRLTY | True | True | True | True | True | 0 | True | True | True |  |
| ONGC | True | True | True | True | True | 0 | True | True | True |  |
| PIIND | True | True | True | True | True | 0 | True | True | True |  |
| POLYCAB | True | True | True | True | True | 0 | True | True | True |  |
| POWERGRID | True | True | True | True | True | 0 | True | True | True |  |
| RELIANCE | True | True | True | True | True | 0 | True | True | True |  |
| SHRIRAMFIN | True | True | True | True | True | 0 | True | True | True |  |
| SUNPHARMA | True | True | True | True | True | 0 | True | True | True |  |
| SUZLON | True | True | True | True | True | 0 | True | True | True |  |
| TATACONSUM | True | True | True | True | True | 0 | True | True | True |  |
| TATASTEEL | True | True | True | True | True | 0 | True | True | True |  |
| TCS | True | True | True | True | True | 0 | True | True | True |  |
| TECHM | True | True | True | True | True | 0 | True | True | True |  |

_Showing 60 of 65 rows._

## Fill Timing Comparison
| fill_scenario | fill_status | missing_fill_count | avg_gap_drag_pct | trade_count | status |
| --- | --- | --- | --- | --- | --- |
| CLOSE_BASELINE | OK | 0 | 0.0 | 144 | PASS |
| NEXT_CLOSE_DELAYED | BLOCKED_MISSING_OHLC_FIELDS | 52 | 0.0 | 92 | BLOCK |
| NEXT_OPEN | OK | 0 | -0.1683 | 144 | PASS |
| WORSE_OF_OPEN_CLOSE | OK | 0 | 0.0 | 144 | WATCH |
| ATR_STOP_INTRADAY_PROXY | OK | 0 | 0.0 | 144 | WATCH |
| GAP_RISK_PROXY | OK | 0 | -0.1683 | 144 | PASS |

## Performance Summary
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | fill_scenario | status | fill_slippage_or_gap_drag_pct | oos_profitable_window_count | worst_oos_window_return | total_oos_return |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-06 | 2026-06-12 | 981.8953 | 979.0539 | 976.632 | 44.7031 | -31.7092 | 144 | 288 | 37.5 | 136.3743 | -26.3321 | 5.2633 | 24218952.64 | 30.7996 | CLOSE_BASELINE | PASS | 0.0 | 3 | -0.2053 | 167.5109 |
| 2020-01-07 | 2026-04-02 | -28.0783 | -29.2137 | -30.1057 | -5.5837 | -30.098 | 92 | 184 | 8.6957 | -6.104 | -27.6923 | 2.0273 | 8919217.01 | -1.0003 | NEXT_CLOSE_DELAYED | BLOCK | 0.0 | 0 | -3.4329 | -8.7228 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | NEXT_OPEN | PASS | -0.1683 | 3 | -0.4631 | 175.1697 |
| 2020-01-06 | 2026-06-12 | 945.0646 | 942.2615 | 939.8764 | 43.9237 | -38.6165 | 144 | 288 | 37.5 | 131.259 | -26.3321 | 5.1882 | 23850646.02 | 24.3387 | WORSE_OF_OPEN_CLOSE | WATCH | 0.0 | 3 | -0.6947 | 159.8503 |
| 2020-01-06 | 2026-06-12 | 945.3989 | 942.5953 | 940.2099 | 43.9308 | -40.0647 | 144 | 288 | 37.5 | 131.3054 | -32.4492 | 5.1889 | 23853988.37 | 23.4673 | ATR_STOP_INTRADAY_PROXY | WATCH | 0.0 | 3 | -0.7447 | 159.1685 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | GAP_RISK_PROXY | PASS | -0.1683 | 3 | -0.4631 | 175.1697 |

## OOS Summary
| fill_scenario | split_id | is_oos | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CLOSE_BASELINE | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 217.14 | 216.3958 | 215.7686 | 216.0174 | -8.7539 | 41 | 82 | 43.9024 | 105.9219 | -17.3288 | 1.3714 | 6271400.01 | 24.6484 |
| CLOSE_BASELINE | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 595.6082 | 594.408 | 593.3524 | 597.9783 | -12.0659 | 46 | 92 | 34.7826 | 258.9601 | -26.3321 | 2.2558 | 10556081.69 | 49.1761 |
| CLOSE_BASELINE | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 71.8547 | 71.603 | 71.3911 | 71.7085 | -4.2405 | 14 | 28 | 21.4286 | 102.6496 | -10.8904 | 0.4636 | 2118547.27 | 16.8354 |
| CLOSE_BASELINE | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 93.7651 | 93.288 | 92.8943 | 93.33 | -4.407 | 30 | 60 | 46.6667 | 62.51 | -8.043 | 0.8708 | 3937650.59 | 21.0786 |
| CLOSE_BASELINE | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.6688 | 3.589 | 3.5253 | 3.5278 | -1.0886 | 6 | 12 | 33.3333 | 12.2292 | -5.9037 | 0.1434 | 636687.64 | 3.2383 |
| CLOSE_BASELINE | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.0695 | -0.1454 | -0.2053 | -0.206 | -1.0041 | 6 | 12 | 16.6667 | -0.2316 | -6.7911 | 0.1358 | 599305.2 | -0.2045 |
| CLOSE_BASELINE | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.072 | -0.0846 | -0.0945 | -0.2129 | -0.0836 | 1 | 2 | 0.0 | -1.4395 | -1.4395 | 0.0225 | 99280.25 | -1.1308 |
| NEXT_CLOSE_DELAYED | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | -10.1188 | -10.3995 | -10.6194 | -10.6262 | -10.6096 | 23 | 46 | 4.3478 | -8.799 | -27.6923 | 0.5005 | 2198811.56 | -1.0009 |
| NEXT_CLOSE_DELAYED | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | -10.0816 | -10.4636 | -10.7635 | -10.7984 | -10.7537 | 31 | 62 | 6.4516 | -6.5043 | -21.6322 | 0.6819 | 2999183.68 | -1.0009 |
| NEXT_CLOSE_DELAYED | OOS_2022 | True | 2022-01-01 | 2022-12-31 | -3.1902 | -3.3261 | -3.4329 | -3.4445 | -3.4224 | 11 | 22 | 0.0 | -5.8004 | -16.8729 | 0.2427 | 1068098.19 | -1.0031 |
| NEXT_CLOSE_DELAYED | OOS_2023 | True | 2023-01-01 | 2023-12-31 | -2.9432 | -3.1553 | -3.3224 | -3.3336 | -3.3118 | 17 | 34 | 23.5294 | -3.4626 | -8.3644 | 0.3792 | 1670568.01 | -1.0032 |
| NEXT_CLOSE_DELAYED | OOS_2024 | True | 2024-01-01 | 2024-12-31 | -0.7269 | -0.7768 | -0.8161 | -0.8166 | -0.8052 | 4 | 8 | 0.0 | -3.6346 | -7.0538 | 0.0892 | 392730.84 | -1.0135 |
| NEXT_CLOSE_DELAYED | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.8795 | -0.9419 | -0.991 | -0.9944 | -0.9802 | 5 | 10 | 20.0 | -3.518 | -5.5748 | 0.1115 | 491205.16 | -1.011 |
| NEXT_CLOSE_DELAYED | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.138 | -0.1506 | -0.1604 | -0.3613 | -0.1495 | 1 | 2 | 0.0 | -2.7609 | -2.7609 | 0.0224 | 98619.56 | -1.073 |
| NEXT_OPEN | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 210.5513 | 209.8139 | 209.1933 | 209.4325 | -9.8269 | 41 | 82 | 43.9024 | 102.7079 | -15.1702 | 1.358 | 6205512.9 | 21.2878 |
| NEXT_OPEN | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 587.5606 | 586.3688 | 585.3212 | 589.8659 | -11.6896 | 46 | 92 | 36.9565 | 255.4611 | -17.4691 | 2.2394 | 10475605.56 | 50.0719 |
| NEXT_OPEN | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 78.8576 | 78.5986 | 78.3797 | 78.7346 | -4.0504 | 14 | 28 | 21.4286 | 112.6537 | -13.5341 | 0.4779 | 2188576.2 | 19.3513 |
| NEXT_OPEN | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 95.1512 | 94.6727 | 94.2776 | 94.7212 | -4.1359 | 30 | 60 | 46.6667 | 63.4341 | -7.308 | 0.8736 | 3951511.87 | 22.7949 |
| NEXT_OPEN | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.2633 | 3.184 | 3.1207 | 3.1229 | -1.3172 | 6 | 12 | 33.3333 | 10.8778 | -7.6936 | 0.1426 | 632633.36 | 2.3692 |
| NEXT_OPEN | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.3278 | -0.4034 | -0.4631 | -0.4647 | -0.999 | 6 | 12 | 16.6667 | -1.0927 | -7.0795 | 0.1353 | 596722.1 | -0.4635 |
| NEXT_OPEN | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.1228 | -0.1354 | -0.1452 | -0.3271 | -0.1343 | 1 | 2 | 0.0 | -2.4564 | -2.4564 | 0.0224 | 98771.8 | -1.0813 |
| WORSE_OF_OPEN_CLOSE | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 207.0061 | 206.2724 | 205.6554 | 205.8894 | -11.347 | 41 | 82 | 43.9024 | 100.9786 | -19.5984 | 1.3507 | 6170061.02 | 18.1242 |
| WORSE_OF_OPEN_CLOSE | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 576.5878 | 575.4074 | 574.3708 | 578.8053 | -14.1558 | 46 | 92 | 34.7826 | 250.6903 | -26.3321 | 2.217 | 10365877.53 | 40.575 |
| WORSE_OF_OPEN_CLOSE | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 68.9976 | 68.7488 | 68.5398 | 68.8422 | -5.132 | 14 | 28 | 21.4286 | 98.5679 | -14.2792 | 0.4578 | 2089975.57 | 13.3554 |
| WORSE_OF_OPEN_CLOSE | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 89.9593 | 89.4863 | 89.0963 | 89.5105 | -5.1971 | 30 | 60 | 46.6667 | 59.9729 | -8.8323 | 0.863 | 3899593.2 | 17.1436 |
| WORSE_OF_OPEN_CLOSE | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.1999 | 3.1206 | 3.0574 | 3.0596 | -1.3508 | 6 | 12 | 33.3333 | 10.6663 | -7.6936 | 0.1425 | 631998.93 | 2.2635 |
| WORSE_OF_OPEN_CLOSE | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.5599 | -0.6352 | -0.6947 | -0.6971 | -1.2306 | 6 | 12 | 16.6667 | -1.8663 | -7.0795 | 0.1348 | 594401.22 | -0.5645 |
| WORSE_OF_OPEN_CLOSE | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.1261 | -0.1387 | -0.1485 | -0.3346 | -0.1376 | 1 | 2 | 0.0 | -2.5229 | -2.5229 | 0.0224 | 98738.54 | -1.0794 |
| ATR_STOP_INTRADAY_PROXY | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 209.3342 | 208.5981 | 207.9787 | 208.2161 | -12.1595 | 41 | 82 | 43.9024 | 102.1142 | -22.7388 | 1.3555 | 6193341.98 | 17.1042 |
| ATR_STOP_INTRADAY_PROXY | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 575.277 | 574.0979 | 573.0627 | 577.4841 | -14.5835 | 46 | 92 | 34.7826 | 250.1204 | -32.4492 | 2.2143 | 10352769.64 | 39.2953 |
| ATR_STOP_INTRADAY_PROXY | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 68.9957 | 68.7469 | 68.5379 | 68.8403 | -5.1621 | 14 | 28 | 21.4286 | 98.5653 | -13.8776 | 0.4578 | 2089957.16 | 13.2771 |
| ATR_STOP_INTRADAY_PROXY | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 89.2995 | 88.8271 | 88.4378 | 88.8483 | -5.3306 | 30 | 60 | 46.6667 | 59.533 | -9.5287 | 0.8617 | 3892995.17 | 16.5904 |
| ATR_STOP_INTRADAY_PROXY | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.2612 | 3.1819 | 3.1186 | 3.1208 | -1.285 | 6 | 12 | 33.3333 | 10.8707 | -6.6042 | 0.1426 | 632612.11 | 2.4269 |
| ATR_STOP_INTRADAY_PROXY | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.61 | -0.6854 | -0.7447 | -0.7473 | -1.3082 | 6 | 12 | 16.6667 | -2.0335 | -7.0551 | 0.1347 | 593899.57 | -0.5693 |
| ATR_STOP_INTRADAY_PROXY | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.1587 | -0.1712 | -0.1811 | -0.4078 | -0.1701 | 1 | 2 | 0.0 | -3.1745 | -3.1745 | 0.0223 | 98412.76 | -1.0642 |
| GAP_RISK_PROXY | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 210.5513 | 209.8139 | 209.1933 | 209.4325 | -9.8269 | 41 | 82 | 43.9024 | 102.7079 | -15.1702 | 1.358 | 6205512.9 | 21.2878 |
| GAP_RISK_PROXY | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 587.5606 | 586.3688 | 585.3212 | 589.8659 | -11.6896 | 46 | 92 | 36.9565 | 255.4611 | -17.4691 | 2.2394 | 10475605.56 | 50.0719 |
| GAP_RISK_PROXY | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 78.8576 | 78.5986 | 78.3797 | 78.7346 | -4.0504 | 14 | 28 | 21.4286 | 112.6537 | -13.5341 | 0.4779 | 2188576.2 | 19.3513 |
| GAP_RISK_PROXY | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 95.1512 | 94.6727 | 94.2776 | 94.7212 | -4.1359 | 30 | 60 | 46.6667 | 63.4341 | -7.308 | 0.8736 | 3951511.87 | 22.7949 |
| GAP_RISK_PROXY | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.2633 | 3.184 | 3.1207 | 3.1229 | -1.3172 | 6 | 12 | 33.3333 | 10.8778 | -7.6936 | 0.1426 | 632633.36 | 2.3692 |
| GAP_RISK_PROXY | OOS_2025 | True | 2025-01-01 | 2025-12-31 | -0.3278 | -0.4034 | -0.4631 | -0.4647 | -0.999 | 6 | 12 | 16.6667 | -1.0927 | -7.0795 | 0.1353 | 596722.1 | -0.4635 |
| GAP_RISK_PROXY | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.1228 | -0.1354 | -0.1452 | -0.3271 | -0.1343 | 1 | 2 | 0.0 | -2.4564 | -2.4564 | 0.0224 | 98771.8 | -1.0813 |

## Stress Flags
| fill_scenario | status | evidence |
| --- | --- | --- |
| CLOSE_BASELINE | PASS | net 976.632%, DD -31.7092%, missing fills 0 |
| NEXT_CLOSE_DELAYED | BLOCK | net -30.1057%, DD -30.098%, missing fills 52 |
| NEXT_OPEN | PASS | net 969.6843%, DD -32.219%, missing fills 0 |
| WORSE_OF_OPEN_CLOSE | WATCH | net 939.8764%, DD -38.6165%, missing fills 0 |
| ATR_STOP_INTRADAY_PROXY | WATCH | net 940.2099%, DD -40.0647%, missing fills 0 |
| GAP_RISK_PROXY | PASS | net 969.6843%, DD -32.219%, missing fills 0 |

## Source Inventory
| source_name | path | exists | row_count | symbol_count | columns | has_open | has_high | has_low | has_close | has_volume | latest_data_date | usable_for_fill_realism | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| adapter_script | research/strategy_adapter_price_action_breakout_52w.py | True | 0 | 0 |  | False | False | False | False | False |  | False |  |
| overlay_script | research/price_action_52w_risk_overlay_experiment.py | True | 0 | 0 |  | False | False | False | False | False |  | False |  |
| stress_script | research/price_action_52w_robustness_stress_tests.py | True | 0 | 0 |  | False | False | False | False | False |  | False |  |
| overlay_trade_ledger | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_trade_ledger.csv | True | 3246 | 69 | strategy_id;trade_id;symbol;entry_date;entry_price;exit_date;exit_price;side;shares_or_units;gross_pnl;gross_return_pct;holding_days;trading_bars_held;exit_reason;caveat;overlay_variant;base_trade_id | False | False | False | False | False | 2026-04-22 | True |  |
| overlay_child_order_ledger | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_child_order_ledger.csv | True | 6492 | 0 | strategy_id;component;source_variant;trade_id;order_id;date;symbol_or_asset;side;quantity_or_units;price;gross_turnover;gross_notional_before;gross_notional_after;data_source_mode;caveat;brokerage;stt;exchange_transaction_charges;sebi_charges;stamp_duty;dp_charges;gst;total_fees;slippage_bps;slippage_cost;total_execution_cost;net_turnover;cost_model_version;overlay_variant | False | False | False | False | False | 2026-06-12 | True |  |
| overlay_readiness | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_readiness.csv | True | 1 | 0 | risk_overlay_experiment_created;previous_selected_shadow_candidate_variant;previous_selected_net_return_fees_slippage_pct;previous_selected_max_drawdown_pct;previous_drawdown_first_selected_candidate;previous_drawdown_first_net_return_fees_slippage_pct;previous_drawdown_first_max_drawdown_pct;previous_drawdown_first_validation_status;best_drawdown_reduction_variant;best_return_preservation_variant;selected_frontier_candidate_variant;selected_frontier_net_return_fees_slippage_pct;selected_frontier_max_drawdown_pct;selected_frontier_oos_wf_status;selected_frontier_drawdown_band;selected_frontier_selection_reason;best_target_dd_candidate_variant;best_target_dd_net_return_fees_slippage_pct;best_target_dd_max_drawdown_pct;best_watch_dd_candidate_variant;best_watch_dd_net_return_fees_slippage_pct;best_watch_dd_max_drawdown_pct;base_max_drawdown_pct;base_net_return_fees_slippage_pct;validation_first_selection_applied;target_drawdown_success;watch_drawdown_accepted;return_preserved_reasonably;selected_return_preservation_pct_vs_base;selected_drawdown_reduction_pct_points_vs_base;final_overlay_label;arena_rank_eligible;promotion_eligible;tiny_paper_allowed;production_allowed;live_router_allowed;exact_next_task;hard_warning;generated_at | False | False | False | False | False |  | True |  |
| overlay_champions | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_champion_candidates.csv | True | 7 | 0 | candidate_type;variant_id;net_return_fees_slippage_pct;max_drawdown_pct;return_preservation_pct_vs_base;drawdown_reduction_pct_points_vs_base;return_drawdown_score;oos_profitable_window_count;walkforward_status;oos_wf_status;stress_status;drawdown_band;selection_reason;promotion_eligible | False | False | False | False | False |  | True |  |
| overlay_frontier | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_risk_return_frontier.csv | True | 22 | 0 | variant_id;overlay_group;net_return_fees_slippage_pct;max_drawdown_pct;return_preservation_pct_vs_base;drawdown_reduction_pct_points_vs_base;return_per_drawdown_score;drawdown_band;oos_wf_status;rank_within_band;caveat | False | False | False | False | False |  | True |  |
| base_trade_ledger | reports/strategy_arena/price_action_breakout_52w/price_action_52w_trade_ledger.csv | True | 166 | 69 | strategy_id;trade_id;symbol;entry_date;entry_price;exit_date;exit_price;side;shares_or_units;gross_pnl;gross_return_pct;holding_days;trading_bars_held;exit_reason;caveat | False | False | False | False | False | 2026-04-22 | True |  |
| base_child_order_ledger | reports/strategy_arena/price_action_breakout_52w/price_action_52w_child_order_ledger.csv | True | 332 | 0 | strategy_id;component;source_variant;trade_id;order_id;date;symbol_or_asset;side;quantity_or_units;price;gross_turnover;gross_notional_before;gross_notional_after;data_source_mode;caveat;brokerage;stt;exchange_transaction_charges;sebi_charges;stamp_duty;dp_charges;gst;total_fees;slippage_bps;slippage_cost;total_execution_cost;net_turnover;cost_model_version | False | False | False | False | False | 2026-06-12 | True |  |
| snapshot_data_cache | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | 72 | 72 | Date;Open;High;Low;Close;Adj Close;Volume | True | True | True | True | True |  | True | Validated snapshot OHLCV; root data_cache not used. |
| universal_child_order_execution_ledger | research/universal_child_order_execution_ledger.py | True | 0 | 0 |  | False | False | False | False | False |  | False |  |

## Interpretation
`VOL_TOP25_SKIP` survives only as a shadow research candidate if next-open, delayed-close, and worse-of open/close tests remain profitable without missing OHLC fields. Promotion remains disabled because fill tests are still research proxies, PIT/corporate-action evidence is not production-grade, and no live execution proof exists.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:11:24

## Price Action 52W Fill Missing Forensics Update
- Missing fill count: `52`
- Dominant reason: `END_OF_SAMPLE_BOUNDARY`
- Repaired comparable count: `92`
- Fill realism blocker status: `BLOCKER_REQUIRES_DATA_VENDOR_UPGRADE`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## Price Action 52W Data Vendor OHLC Upgrade
- Data upgrade label: `PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_PASS`
- External fetch available: `True`
- Required/successful symbols: `52` / `52`
- Delayed-close missing before/after: `52` / `0`
- Arena rank eligible after data upgrade: `True`
- Promotion eligible: `False`
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS`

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
