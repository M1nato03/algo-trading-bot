# Price Action 52W Risk Overlay Experiment

Research-only risk-overlay experiment. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final overlay label: `PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE`
- Previous conservative selected candidate: `COMBO_ATR3_PARTIAL25` at `533.4667%` / `-3.006%`
- Previous drawdown-first selected candidate: `DD_BRAKE_NEW_HIGH` at `819.1457%` / `-24.5506%`, validation `BLOCK`
- Best low-drawdown candidate: `COMBO_ATR3_PARTIAL25`
- Best return preservation variant: `BASE`
- Best target-DD candidate: `DD_BRAKE_NEW_HIGH` at `819.1457%` / `-24.5506%`
- Best watch-DD candidate: `VOL_TOP25_SKIP` at `976.632%` / `-31.7092%`
- Selected frontier candidate: `VOL_TOP25_SKIP` with OOS/WF `PASS` and band `DD_BAND_WATCH`
- Base net return / DD: `988.1367%` / `-37.9308%`
- Selected frontier net return / DD: `976.632%` / `-31.7092%`
- Selected return preservation vs base: `98.8357%`
- Selected drawdown reduction: `6.2216` percentage points
- Validation-first selection applied: `True`
- Target drawdown success: `False`
- Watch drawdown accepted: `True`
- Return preserved reasonably: `True`
- Promotion eligible: `False`
- Exact next task: `BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE`

## Why Prior Selection Was Too Conservative
The prior selector ranked viable overlays by lowest drawdown first. That selected `COMBO_ATR3_PARTIAL25`, which cut max drawdown to roughly `-3%` but sacrificed too much return for the current research objective. The revised selector is validation-first: select the highest-return OOS/WF PASS candidate inside the `-32%` watch drawdown cap, and only allow WATCH validation if no PASS candidate exists.

## Why The Drawdown-First Candidate Was Demoted
`DD_BRAKE_NEW_HIGH` has the best target-band return/DD profile, but its OOS/WF validation status is `BLOCK`. A validation-blocked target-band candidate should not outrank a validation-passing watch-band candidate when the watch-band drawdown remains inside the accepted `-32%` research zone.

## Why The Selected Frontier Candidate Is Accepted
`VOL_TOP25_SKIP` is accepted as the validation-first frontier candidate because it preserves materially more return, stays inside the watch drawdown cap, and has OOS/WF `PASS`. It remains shadow research only because fill realism and execution-quality proof are still unresolved.

## New Target DD Logic
- Preferred cap: max drawdown at or better than `-28%`.
- Watch cap: max drawdown at or better than `-32%`.
- Reject zone: worse than `-35%`.
- Ultra-defensive variants are documented, but they are not selected merely because drawdown is lowest.
- Selection reason: `Highest net return among OOS/WF PASS candidates inside the -32% watch drawdown cap.`

## Why Risk Overlays Were Tested
Price Action 52W passed OOS/walk-forward checks but was stress-blocked by fill realism and drawdown. These overlays test fixed risk controls without changing the breakout entry alpha.

## Risk-Return Frontier
| variant_id | overlay_group | net_return_fees_slippage_pct | max_drawdown_pct | return_preservation_pct_vs_base | drawdown_reduction_pct_points_vs_base | return_per_drawdown_score | drawdown_band | rank_within_band | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PARTIAL40_ATR3 | SINGLE_OVERLAY | 539.8409 | -7.5121 | 54.6322 | 30.4187 | 71.8628 | DD_BAND_ULTRA_SAFE | 1 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| COMBO_ATR3_PARTIAL25 | TWO_OVERLAY_COMBO | 533.4667 | -3.006 | 53.9871 | 34.9248 | 177.4673 | DD_BAND_ULTRA_SAFE | 2 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| PARTIAL25_ATR3 | SINGLE_OVERLAY | 520.9794 | -6.3776 | 52.7234 | 31.5532 | 81.6889 | DD_BAND_ULTRA_SAFE | 3 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| MAX15 | SINGLE_OVERLAY | 141.9396 | -9.8794 | 14.3644 | 28.0514 | 14.3672 | DD_BAND_ULTRA_SAFE | 4 | Comparable for frontier, but validation status is BLOCK and requires review. |
| COMBO_NIFTY200_MAX10 | TWO_OVERLAY_COMBO | 123.6736 | -6.7563 | 12.5158 | 31.1745 | 18.3049 | DD_BAND_ULTRA_SAFE | 5 | Comparable for frontier, but validation status is BLOCK and requires review. |
| ATR4 | SINGLE_OVERLAY | 111.4253 | -5.9829 | 11.2763 | 31.9479 | 18.624 | DD_BAND_ULTRA_SAFE | 6 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| TIME120 | SINGLE_OVERLAY | 99.3041 | -8.2709 | 10.0496 | 29.6599 | 12.0064 | DD_BAND_ULTRA_SAFE | 7 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| MAX10 | SINGLE_OVERLAY | 75.2347 | -7.5635 | 7.6138 | 30.3673 | 9.9471 | DD_BAND_ULTRA_SAFE | 8 | Comparable for frontier, but validation status is BLOCK and requires review. |
| TIME90 | SINGLE_OVERLAY | 69.6985 | -7.5777 | 7.0535 | 30.3531 | 9.1978 | DD_BAND_ULTRA_SAFE | 9 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| ATR3 | SINGLE_OVERLAY | 69.0881 | -3.3483 | 6.9918 | 34.5825 | 20.6338 | DD_BAND_ULTRA_SAFE | 10 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| COMBO_ATR3_DD_BRAKE | TWO_OVERLAY_COMBO | 69.0881 | -3.3483 | 6.9918 | 34.5825 | 20.6338 | DD_BAND_ULTRA_SAFE | 11 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| COMBO_ATR3_NIFTY_SMA200 | TWO_OVERLAY_COMBO | 65.0935 | -2.627 | 6.5875 | 35.3038 | 24.7786 | DD_BAND_ULTRA_SAFE | 12 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| ATR2 | SINGLE_OVERLAY | 52.1057 | -2.7677 | 5.2731 | 35.1631 | 18.8264 | DD_BAND_ULTRA_SAFE | 13 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| TIME60 | SINGLE_OVERLAY | 48.2334 | -7.421 | 4.8812 | 30.5098 | 6.4996 | DD_BAND_ULTRA_SAFE | 14 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| COMBO_ATR3_TIME90 | TWO_OVERLAY_COMBO | 46.8202 | -3.3503 | 4.7382 | 34.5805 | 13.9749 | DD_BAND_ULTRA_SAFE | 15 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| NIFTY_SMA200_EXIT | SINGLE_OVERLAY | 166.0233 | -13.7251 | 16.8017 | 24.2057 | 12.0963 | DD_BAND_SAFE | 1 | Drawdown improved but return preservation is below the 55% preferred frontier threshold. |
| DD_BRAKE_NEW_HIGH | SINGLE_OVERLAY | 819.1457 | -24.5506 | 82.898 | 13.3802 | 33.3656 | DD_BAND_TARGET | 1 | Comparable for frontier, but validation status is BLOCK and requires review. |
| VOL_TOP25_SKIP | SINGLE_OVERLAY | 976.632 | -31.7092 | 98.8357 | 6.2216 | 30.7996 | DD_BAND_WATCH | 1 | Research-comparable frontier candidate; promotion remains disabled. |
| DD_BRAKE_COOLDOWN | SINGLE_OVERLAY | 891.4504 | -28.1299 | 90.2153 | 9.8009 | 31.6905 | DD_BAND_WATCH | 2 | Research-comparable frontier candidate; promotion remains disabled. |
| NIFTY_SMA100_CONTINUE | SINGLE_OVERLAY | 924.0049 | -33.6924 | 93.5098 | 4.2384 | 27.4247 | DD_BAND_HIGH_RISK | 1 | Research-comparable frontier candidate; promotion remains disabled. |
| BASE | BASE | 988.1367 | -37.9308 | 100.0 | 0.0 | 26.051 | DD_BAND_REJECT | 1 | Rejected from frontier selection because drawdown is worse than -35%. |
| NIFTY_SMA200_CONTINUE | SINGLE_OVERLAY | 932.4764 | -35.5592 | 94.3671 | 2.3716 | 26.2232 | DD_BAND_REJECT | 2 | Rejected from frontier selection because drawdown is worse than -35%. |

## Target And Watch Band Leaders
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | variant_id | top_5_trade_profit_share | best_year_profit_share | top_5_trade_profit_share_stress | best_year_profit_share_stress | stress_status | overlay_group | overlay_ids | return_preservation_pct_vs_base | drawdown_reduction_pct_points_vs_base | return_sacrifice_pct_points_vs_base | return_per_drawdown_score | drawdown_band | oos_profitable_window_count | oos_total_net_return | oos_status | walkforward_profitable_window_count | walkforward_total_net_return | walkforward_status | oos_wf_status | caveat | drawdown_band_order | rank_within_band |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-06 | 2026-06-12 | 981.8952 | 979.0539 | 976.632 | 44.7031 | -31.7092 | 144 | 288 | 37.5 | 136.3743 | -26.3321 | 5.2633 | 24218952.17 | 30.7996 | VOL_TOP25_SKIP | 0.565 | 0.6065 | 0.565 | 0.6065 | WATCH | SINGLE_OVERLAY | VOL_TOP25_SKIP | 98.8357 | 6.2216 | 11.5047 | 30.7996 | DD_BAND_WATCH | 3 | 167.5109 | PASS | 3 | 167.5109 | PASS | PASS | Research-comparable frontier candidate; promotion remains disabled. | 4 | 1 |
| 2020-01-06 | 2026-06-12 | 895.9494 | 893.5263 | 891.4504 | 42.8604 | -28.1299 | 118 | 236 | 36.4407 | 151.8558 | -26.3321 | 4.4991 | 20759493.88 | 31.6905 | DD_BRAKE_COOLDOWN | 0.5949 | 0.6749 | 0.5949 | 0.6749 | WATCH | SINGLE_OVERLAY | DD_BRAKE_COOLDOWN | 90.2153 | 9.8009 | 96.6863 | 31.6905 | DD_BAND_WATCH | 4 | 71.4876 | PASS | 4 | 71.4876 | PASS | PASS | Research-comparable frontier candidate; promotion remains disabled. | 4 | 2 |
| 2020-01-06 | 2026-06-12 | 823.0431 | 820.9488 | 819.1457 | 41.1882 | -24.5506 | 98 | 196 | 36.7347 | 167.968 | -26.3321 | 3.8974 | 18030430.53 | 33.3656 | DD_BRAKE_NEW_HIGH | 0.6484 | 0.734 | 0.6484 | 0.734 | WATCH | SINGLE_OVERLAY | DD_BRAKE_NEW_HIGH | 82.898 | 13.3802 | 168.991 | 33.3656 | DD_BAND_TARGET | 0 | -0.817 | BLOCK | 0 | -0.817 | BLOCK | BLOCK | Comparable for frontier, but validation status is BLOCK and requires review. | 3 | 1 |

## Champion Candidates
| candidate_type | variant_id | net_return_fees_slippage_pct | max_drawdown_pct | return_preservation_pct_vs_base | drawdown_reduction_pct_points_vs_base | return_drawdown_score | oos_profitable_window_count | walkforward_status | oos_wf_status | stress_status | drawdown_band | selection_reason | promotion_eligible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| best_low_drawdown_candidate | COMBO_ATR3_PARTIAL25 | 533.4667 | -3.006 | 53.9871 | 34.9248 | 177.4673 | 4 | PASS | PASS | WATCH | DD_BAND_ULTRA_SAFE | Lowest drawdown among variants with meaningful return. | False |
| best_target_dd_candidate | DD_BRAKE_NEW_HIGH | 819.1457 | -24.5506 | 82.898 | 13.3802 | 33.3656 | 0 | BLOCK | BLOCK | WATCH | DD_BAND_TARGET | Highest net return with max drawdown at or better than -28%. | False |
| best_watch_dd_candidate | VOL_TOP25_SKIP | 976.632 | -31.7092 | 98.8357 | 6.2216 | 30.7996 | 3 | PASS | PASS | WATCH | DD_BAND_WATCH | Highest net return with max drawdown at or better than -32%. | False |
| best_return_candidate | BASE | 988.1367 | -37.9308 | 100.0 | 0.0 | 26.051 | 4 | PASS | PASS | WATCH | DD_BAND_REJECT | Highest net return regardless of drawdown; warning if drawdown remains high. | False |
| selected_frontier_candidate | VOL_TOP25_SKIP | 976.632 | -31.7092 | 98.8357 | 6.2216 | 30.7996 | 3 | PASS | PASS | WATCH | DD_BAND_WATCH | Highest net return among OOS/WF PASS candidates inside the -32% watch drawdown cap. | False |
| previous_selected_shadow_candidate_variant | COMBO_ATR3_PARTIAL25 | 533.4667 | -3.006 | 53.9871 | 34.9248 | 177.4673 | 4 | PASS | PASS | WATCH | DD_BAND_ULTRA_SAFE | Prior conservative selector result kept for before/after comparison. | False |
| previous_drawdown_first_selected_candidate | DD_BRAKE_NEW_HIGH | 819.1457 | -24.5506 | 82.898 | 13.3802 | 33.3656 | 0 | BLOCK | BLOCK | WATCH | DD_BAND_TARGET | Prior drawdown-first frontier result kept for before/after comparison. | False |

## OOS Summary
| variant_id | split_id | is_oos | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BASE | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 219.098 | 218.2884 | 217.6093 | 217.8608 | -10.5515 | 46 | 92 | 41.3043 | 95.26 | -17.3288 | 1.4887 | 6790979.81 | 20.6235 |
| BASE | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 604.7184 | 603.4582 | 602.3534 | 607.0707 | -13.171 | 50 | 100 | 34.0 | 241.8874 | -26.3321 | 2.365 | 11047183.54 | 45.7332 |
| BASE | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 71.2473 | 70.9708 | 70.7396 | 71.0535 | -4.8921 | 16 | 32 | 18.75 | 89.0591 | -10.8903 | 0.5077 | 2312472.91 | 14.4598 |
| BASE | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 91.8789 | 91.3405 | 90.8986 | 91.323 | -6.4029 | 35 | 70 | 40.0 | 52.5022 | -14.4858 | 0.9802 | 4418788.55 | 14.1965 |
| BASE | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 6.023 | 5.8902 | 5.7842 | 5.7882 | -1.7381 | 10 | 20 | 30.0 | 12.0461 | -5.9037 | 0.2389 | 1060230.24 | 3.3279 |
| BASE | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 1.1014 | 1.0116 | 0.9405 | 0.9438 | -1.015 | 7 | 14 | 28.5714 | 3.1468 | -6.7911 | 0.1609 | 711013.69 | 0.9266 |
| BASE | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |
| ATR2 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 31.1238 | 30.5092 | 30.0181 | 30.0415 | -1.1596 | 46 | 92 | 58.6957 | 13.5321 | -11.7923 | 1.1057 | 4911237.74 | 25.8871 |
| ATR2 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 10.1213 | 9.4778 | 8.9677 | 8.9999 | -2.8397 | 50 | 100 | 46.0 | 4.0485 | -9.34 | 1.1535 | 5101212.2 | 3.158 |
| ATR2 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 3.9182 | 3.7116 | 3.5477 | 3.5601 | -3.1816 | 16 | 32 | 18.75 | 4.8977 | -10.8904 | 0.3705 | 1639181.76 | 1.1151 |
| ATR2 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 8.3349 | 7.8832 | 7.5249 | 7.5517 | -1.1077 | 35 | 70 | 42.8571 | 4.7628 | -8.043 | 0.81 | 3583348.75 | 6.7935 |
| ATR2 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 1.5268 | 1.3986 | 1.2971 | 1.298 | -0.4222 | 10 | 20 | 40.0 | 3.0536 | -4.5769 | 0.2297 | 1015268.08 | 3.0725 |
| ATR2 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 0.9037 | 0.8142 | 0.7433 | 0.7459 | -0.4477 | 7 | 14 | 42.8571 | 2.5821 | -5.2867 | 0.1604 | 709037.48 | 1.6602 |
| ATR2 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | 0.0523 | 0.027 | 0.0069 | 0.0156 | -0.0945 | 2 | 4 | 50.0 | 0.5233 | -1.4395 | 0.0454 | 200523.26 | 0.0731 |
| ATR3 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 35.6132 | 34.994 | 34.4984 | 34.5257 | -3.3483 | 46 | 92 | 54.3478 | 15.484 | -16.5241 | 1.1148 | 4956132.45 | 10.3034 |
| ATR3 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 12.0826 | 11.4372 | 10.9251 | 10.9646 | -2.5063 | 50 | 100 | 42.0 | 4.833 | -9.924 | 1.1575 | 5120825.59 | 4.3591 |
| ATR3 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 0.8821 | 0.6787 | 0.5178 | 0.5196 | -3.8162 | 16 | 32 | 18.75 | 1.1027 | -10.8903 | 0.3643 | 1608821.36 | 0.1357 |
| ATR3 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 19.1296 | 18.6668 | 18.2976 | 18.3659 | -2.1692 | 35 | 70 | 45.7143 | 10.9312 | -8.1509 | 0.832 | 3691296.46 | 8.4351 |
| ATR3 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 2.5916 | 2.4623 | 2.3597 | 2.3614 | -0.3754 | 10 | 20 | 60.0 | 5.1832 | -5.3151 | 0.2319 | 1025916.09 | 6.2867 |
| ATR3 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 2.7851 | 2.6936 | 2.6208 | 2.63 | -0.4296 | 7 | 14 | 57.1429 | 7.9575 | -6.7911 | 0.1643 | 727851.16 | 6.1008 |
| ATR3 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.0863 | -0.1115 | -0.1314 | -0.2961 | -0.1205 | 2 | 4 | 0.0 | -0.863 | -1.4395 | 0.0451 | 199136.96 | -1.0906 |
| ATR4 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 52.609 | 51.9721 | 51.4595 | 51.5026 | -5.5477 | 46 | 92 | 43.4783 | 22.8735 | -17.0409 | 1.1495 | 5126089.71 | 9.2759 |
| ATR4 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 16.8406 | 16.1902 | 15.6734 | 15.7312 | -4.9242 | 50 | 100 | 42.0 | 6.7362 | -13.6364 | 1.1672 | 5168405.41 | 3.1829 |
| ATR4 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 1.506 | 1.3019 | 1.1404 | 1.1444 | -4.3804 | 16 | 32 | 18.75 | 1.8826 | -10.8903 | 0.3656 | 1615060.56 | 0.2603 |
| ATR4 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 37.4032 | 36.9214 | 36.534 | 36.6801 | -2.7115 | 35 | 70 | 42.8571 | 21.3733 | -8.1509 | 0.8692 | 3874032.13 | 13.4739 |
| ATR4 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 4.4529 | 4.3217 | 4.2172 | 4.2202 | -0.3634 | 10 | 20 | 60.0 | 8.9058 | -5.3151 | 0.2357 | 1044528.86 | 11.6034 |
| ATR4 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 2.754 | 2.6625 | 2.5898 | 2.5988 | -0.4188 | 7 | 14 | 57.1429 | 7.8685 | -6.7911 | 0.1642 | 727539.92 | 6.1845 |
| ATR4 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |
| TIME60 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 15.1637 | 14.5657 | 14.0906 | 14.1009 | -7.421 | 46 | 92 | 47.8261 | 6.5929 | -17.3288 | 1.0732 | 4751637.31 | 1.8988 |
| TIME60 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 12.0061 | 11.3608 | 10.8488 | 10.888 | -5.0804 | 50 | 100 | 44.0 | 4.8025 | -13.6364 | 1.1574 | 5120060.83 | 2.1354 |
| TIME60 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 4.3432 | 4.1362 | 3.9719 | 3.9858 | -3.6887 | 16 | 32 | 18.75 | 5.4291 | -10.8903 | 0.3714 | 1643432.62 | 1.0768 |
| TIME60 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 14.4735 | 14.0154 | 13.651 | 13.7009 | -1.3582 | 35 | 70 | 48.5714 | 8.2706 | -8.1509 | 0.8225 | 3644734.93 | 10.0507 |
| TIME60 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.4869 | 3.3567 | 3.2532 | 3.2555 | -0.5053 | 10 | 20 | 60.0 | 6.9738 | -5.3151 | 0.2337 | 1034868.89 | 6.4379 |
| TIME60 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 2.7713 | 2.6798 | 2.6071 | 2.6161 | -0.4159 | 7 | 14 | 57.1429 | 7.918 | -6.7911 | 0.1643 | 727713.09 | 6.2691 |
| TIME60 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |
| TIME90 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 24.4324 | 23.8248 | 23.3403 | 23.3581 | -7.5777 | 46 | 92 | 47.8261 | 10.6228 | -17.3288 | 1.092 | 4844323.75 | 3.0801 |
| TIME90 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 20.8293 | 20.1748 | 19.654 | 19.7277 | -5.1351 | 50 | 100 | 46.0 | 8.3317 | -13.6364 | 1.1753 | 5208292.68 | 3.8274 |
| TIME90 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 2.6877 | 2.4824 | 2.3197 | 2.3277 | -4.0007 | 16 | 32 | 18.75 | 3.3596 | -10.8903 | 0.368 | 1626876.96 | 0.5798 |
| TIME90 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 18.5991 | 18.1368 | 17.7682 | 17.8343 | -1.7849 | 35 | 70 | 42.8571 | 10.6281 | -8.1509 | 0.8309 | 3685991.1 | 9.9545 |
| TIME90 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 3.2524 | 3.1225 | 3.0192 | 3.0213 | -0.5053 | 10 | 20 | 60.0 | 6.5049 | -5.3151 | 0.2332 | 1032524.32 | 5.9749 |
| TIME90 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 3.9527 | 3.86 | 3.7861 | 3.7993 | -0.403 | 7 | 14 | 57.1429 | 11.2935 | -6.7911 | 0.1667 | 739527.34 | 9.3942 |
| TIME90 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |
| TIME120 | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 39.3149 | 38.6919 | 38.1926 | 38.2232 | -8.2709 | 46 | 92 | 45.6522 | 17.0934 | -17.3288 | 1.1224 | 4993149.37 | 4.6177 |
| TIME120 | REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 28.1742 | 27.5121 | 26.9839 | 27.0881 | -5.3597 | 50 | 100 | 44.0 | 11.2697 | -13.6364 | 1.1903 | 5281741.79 | 5.0345 |
| TIME120 | OOS_2022 | True | 2022-01-01 | 2022-12-31 | 2.0178 | 1.8132 | 1.6512 | 1.6569 | -4.56 | 16 | 32 | 18.75 | 2.5222 | -10.8903 | 0.3666 | 1620178.09 | 0.3621 |
| TIME120 | OOS_2023 | True | 2023-01-01 | 2023-12-31 | 26.6973 | 26.2266 | 25.8499 | 25.9493 | -2.126 | 35 | 70 | 42.8571 | 15.2556 | -8.1509 | 0.8474 | 3766973.28 | 12.1591 |
| TIME120 | OOS_2024 | True | 2024-01-01 | 2024-12-31 | 5.1815 | 5.0495 | 4.9444 | 4.9478 | -0.8042 | 10 | 20 | 60.0 | 10.363 | -5.3151 | 0.2371 | 1051814.93 | 6.1484 |
| TIME120 | OOS_2025 | True | 2025-01-01 | 2025-12-31 | 2.0339 | 1.9432 | 1.8712 | 1.8777 | -0.4418 | 7 | 14 | 57.1429 | 5.8112 | -6.7911 | 0.1628 | 720339.24 | 4.2357 |
| TIME120 | OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |
| NIFTY_SMA200_CONTINUE | REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 162.9711 | 162.2957 | 161.7327 | 161.9053 | -9.1821 | 40 | 80 | 40.0 | 81.4856 | -17.3288 | 1.2384 | 5629711.08 | 17.614 |

_Showing 50 of 60 rows._

## Stress Summary
| variant_id | top_5_trade_profit_share | best_year_profit_share | max_drawdown_pct | net_return_30bps_slippage | net_return_50bps_slippage | stress_status |
| --- | --- | --- | --- | --- | --- | --- |
| BASE | 0.5552 | 0.6083 | -37.9308 | 982.8288 | 977.521 | WATCH |
| ATR2 | 0.4884 | 0.556 | -2.7677 | 48.6737 | 45.2417 | WATCH |
| ATR3 | 0.4312 | 0.4873 | -3.3483 | 65.6221 | 62.1561 | PASS |
| ATR4 | 0.4388 | 0.4552 | -5.9829 | 107.8745 | 104.3236 | PASS |
| TIME60 | 0.2479 | 0.2902 | -7.421 | 44.8092 | 41.385 | PASS |
| TIME90 | 0.224 | 0.3313 | -7.5777 | 66.2312 | 62.764 | PASS |
| TIME120 | 0.2527 | 0.3801 | -8.2709 | 95.7775 | 92.251 | PASS |
| NIFTY_SMA200_CONTINUE | 0.5705 | 0.6447 | -35.5592 | 927.5207 | 922.5649 | WATCH |
| NIFTY_SMA200_EXIT | 0.3587 | 0.4016 | -13.7251 | 162.6036 | 159.1839 | PASS |
| NIFTY_SMA100_CONTINUE | 0.5767 | 0.6507 | -33.6924 | 919.1663 | 914.3278 | WATCH |
| VOL_TOP25_SKIP | 0.565 | 0.6065 | -31.7092 | 971.7882 | 966.9444 | WATCH |
| DD_BRAKE_NEW_HIGH | 0.6484 | 0.734 | -24.5506 | 815.5396 | 811.9335 | WATCH |
| DD_BRAKE_COOLDOWN | 0.5949 | 0.6749 | -28.1299 | 887.2985 | 883.1466 | WATCH |
| MAX10 | 0.9137 | 1.0 | -7.5635 | 74.5026 | 73.7705 | WATCH |
| MAX15 | 0.8656 | 1.0 | -9.8794 | 140.8533 | 139.7671 | WATCH |
| PARTIAL25_ATR3 | 0.5111 | 0.5915 | -6.3776 | 516.6076 | 512.2357 | WATCH |
| PARTIAL40_ATR3 | 0.4938 | 0.5828 | -7.5121 | 535.4313 | 531.0217 | WATCH |
| COMBO_ATR3_NIFTY_SMA200 | 0.4604 | 0.468 | -2.627 | 61.8761 | 58.6586 | PASS |
| COMBO_ATR3_TIME90 | 0.2909 | 0.3216 | -3.3503 | 43.3988 | 39.9774 | PASS |
| COMBO_ATR3_DD_BRAKE | 0.4312 | 0.4873 | -3.3483 | 65.6221 | 62.1561 | PASS |
| COMBO_NIFTY200_MAX10 | 0.9469 | 0.556 | -6.7563 | 122.9046 | 122.1355 | WATCH |
| COMBO_ATR3_PARTIAL25 | 0.508 | 0.586 | -3.006 | 529.0699 | 524.673 | WATCH |

## Interpretation
The selected frontier candidate is the better research choice for the current objective than the prior ultra-defensive `COMBO_ATR3_PARTIAL25` only if it preserves materially more return while moving drawdown into the target/watch region. Promotion remains disabled until fill realism, PIT/corporate-action evidence, execution modeling, and governance checks are complete.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T02:00:34

## Price Action 52W Fill Realism Update
- Fill realism label: `PRICE_ACTION_52W_FILL_REALISM_BLOCKED`
- Fill realism status: `BLOCK`
- Selected candidate: `VOL_TOP25_SKIP`
- Next-open return/DD: `969.6843%` / `-32.219%`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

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

## Price Action 52W Variant Family Router
- Best low-risk variant: `RISK::ATR2`.
- Best causal router: `ROUTER_C_RISK_ON_OFF`.
- Final label: `PRICE_ACTION_52W_VARIANT_ROUTER_WATCH`.
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER`.
- Promotion, tiny paper, production, and live routing remain disabled.
