# Price Action 52W Concentration Reduction Study

Research-only concentration study. No live trading, broker execution, tiny paper, production routing, runtime JSON mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
Final label: **PRICE_ACTION_52W_CONCENTRATION_REDUCTION_FAILED**.

The delayed-close Price Action candidate was tested with a modest, pre-declared set of causal concentration overlays. Entry alpha, 252-day breakout threshold, volatility filter, exits, universe, verified costs, and 10 bps slippage were not optimized.

## Baseline Concentration Problem
- Top-1 symbol positive-P&L share: `25.1504%`
- Top-5 symbol positive-P&L share: `57.3926%`
- Top-5 trade positive-P&L share: `57.3926%`
- Baseline net return / max DD: `1004.338%` / `-30.6668%`

## Variants Tested
| variant_id | net_return_fees_slippage_pct | max_drawdown_pct | top_5_symbol_positive_pnl_share | top_5_trade_positive_pnl_share | return_preservation_pct_vs_base | return_drawdown_score |
| --- | --- | --- | --- | --- | --- | --- |
| BASE_DELAYED_CLOSE | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| A_MAX_POS_5 | 57.3114 | -4.7283 | 100.0 | 100.0 | 5.7064 | 12.1208 |
| A_MAX_POS_10 | 79.8377 | -8.8187 | 93.1807 | 93.1807 | 7.9493 | 9.0533 |
| A_MAX_POS_15 | 161.184 | -10.5599 | 86.4882 | 86.4882 | 16.0488 | 15.2638 |
| B_ONE_ACTIVE_SYMBOL | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| B_COOLDOWN_30 | 927.5217 | -29.1717 | 62.088 | 62.088 | 92.3515 | 31.7953 |
| B_COOLDOWN_60 | 900.7004 | -27.8813 | 63.9685 | 63.9685 | 89.681 | 32.3048 |
| C_PROFIT_SHARE_20_HALF | 1003.5604 | -29.9897 | 57.4731 | 57.4731 | 99.9226 | 33.4635 |
| C_TWO_WINS_40_HALF | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| D_SECTOR_25 | 646.3482 | -18.8515 | 63.8805 | 63.8805 | 64.3556 | 34.2863 |
| D_SECTOR_35 | 878.2068 | -22.9156 | 63.3191 | 63.3191 | 87.4414 | 38.3235 |
| E_EQUAL_WEIGHT | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| E_VOL_SCALED | 704.4966 | -31.7453 | 51.9588 | 51.9588 | 70.1454 | 22.1922 |
| E_CAP_10 | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| E_CAP_15 | 1004.338 | -30.6668 | 57.3926 | 57.3926 | 100.0 | 32.75 |
| F_MAX10_CD30 | 119.7228 | -8.8187 | 95.2981 | 95.2981 | 11.9206 | 13.5761 |
| F_MAX10_CAP10 | 79.8377 | -8.8187 | 93.1807 | 93.1807 | 7.9493 | 9.0533 |
| F_VOL_MAX10 | 71.9801 | -8.7236 | 93.0935 | 93.0935 | 7.1669 | 8.2511 |
| F_MAX10_SECTOR25 | 79.8377 | -8.8187 | 93.1807 | 93.1807 | 7.9493 | 9.0533 |

## Best Near-Miss Candidate
- Candidate: `E_VOL_SCALED`
- Selection status: `NEAR_MISS_NOT_SELECTED`
- Failed gates: `DRAWDOWN_WORSE_THAN_BASE`
- Net return / max DD: `704.4966%` / `-31.7453%`
- Top-5 symbol share: `51.9588%`
- Top-5 trade share: `51.9588%`
- Concentration reduced by this candidate: `True`
- At least 70% of the base return preserved: `True`

## Return Sacrificed Versus Concentration Reduced
Selected return preservation is `70.1454%`. Top-five symbol concentration changed by `5.4338` percentage points.

## Drawdown Effect
The candidate's max drawdown changed by `-1.0785` percentage points versus the delayed-close baseline. A negative value is worse. This drawdown gate is why a concentration-reducing near miss is not promoted to the selected concentration candidate.

## OOS / Walk-Forward Survival
The candidate remains WATCH-grade. Annual fixed-rule OOS windows include weak 2025-2026 evidence; no overlay is treated as promotion-grade.

## Arena Status
The validated `VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED` base candidate remains the current #1 Strategy Arena research candidate. No concentration overlay passed every declared gate, so this study does not replace the Arena row or update production or promotion authority.

## Why Promotion Remains Disabled
OOS, walk-forward, stress, concentration, PIT/corporate-action, and live execution proof remain below promotion grade. `promotion_eligible=False`, `tiny_paper_allowed=False`, `production_allowed=False`, and `live_router_allowed=False`.

## Recommended Next Task
`BUILD_PRICE_ACTION_52W_POSITION_SIZING_STUDY`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T17:50:30

## Price Action 52W Variant Family Router
- Best low-risk variant: `RISK::ATR2`.
- Best causal router: `ROUTER_C_RISK_ON_OFF`.
- Final label: `PRICE_ACTION_52W_VARIANT_ROUTER_WATCH`.
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER`.
- Promotion, tiny paper, production, and live routing remain disabled.
