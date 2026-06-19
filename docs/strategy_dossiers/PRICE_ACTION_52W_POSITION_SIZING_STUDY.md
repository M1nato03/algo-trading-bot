# Price Action 52W Position-Sizing Study

Research-only sizing study. No live trading, broker execution, tiny paper, production routing, runtime JSON mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
Final label: **PRICE_ACTION_52W_POSITION_SIZING_WATCH**.

## Why This Study Was Needed
The validated delayed-close candidate remains the Strategy Arena leader, but its max drawdown is about 30.7% and its top-five symbols contribute about 57.4% of positive P&L. This study tests whether fixed causal sizing can improve that balance without changing the trading signal.

## Baseline
- Net return: `1004.338%`
- Max drawdown: `-30.6668%`
- Top-five symbol share: `57.3926%`
- Top-five trade share: `57.3926%`

## Best Sizing Variants
| variant_id | net_return_fees_slippage_pct | max_drawdown_pct | top_5_symbol_positive_pnl_share | return_preservation_pct_vs_base | walkforward_status | stress_status | concentration_status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A_EQUAL_WEIGHT | 1004.3381 | -30.6668 | 57.3926 | 100.0 | PASS | PASS | WATCH |
| BASE_EXISTING | 1004.338 | -30.6668 | 57.3926 | 100.0 | PASS | PASS | WATCH |
| F_NIFTY_HALF_CAP15 | 975.1628 | -30.4032 | 57.0059 | 97.0951 | PASS | PASS | WATCH |
| D_NIFTY_HALF_BELOW200 | 975.1628 | -30.4032 | 57.0059 | 97.0951 | PASS | PASS | WATCH |
| D_NIFTY_SKIP_BELOW200 | 945.9982 | -30.1349 | 58.724 | 94.1912 | PASS | PASS | WATCH |
| B_VOL_CAP10 | 751.8784 | -32.553 | 52.3867 | 74.8631 | PASS | WATCH | PASS |
| B_VOL_CAP20 | 751.8674 | -32.6756 | 52.3793 | 74.862 | PASS | BLOCK | PASS |
| B_VOL_CAP15 | 751.8674 | -32.6756 | 52.3793 | 74.862 | PASS | BLOCK | PASS |
| F_VOL_CAP15 | 751.8674 | -32.6756 | 52.3793 | 74.862 | PASS | BLOCK | PASS |
| B_VOL_SCALED | 751.8674 | -32.6756 | 52.3793 | 74.862 | PASS | BLOCK | PASS |
| C_DD_TIERED | 625.6648 | -20.9739 | 54.5343 | 62.2962 | PASS | WATCH | PASS |
| C_DD_TIERED_CD60 | 625.6648 | -20.9739 | 54.5343 | 62.2962 | PASS | WATCH | PASS |
| F_DD_CAP15 | 625.6648 | -20.9739 | 54.5343 | 62.2962 | PASS | WATCH | PASS |
| E_BREAKOUT_CAP15 | 554.7269 | -18.8438 | 52.4534 | 55.2331 | PASS | BLOCK | PASS |
| E_BREAKOUT_CAP20 | 554.7269 | -18.8438 | 52.4534 | 55.2331 | PASS | BLOCK | PASS |
| E_BREAKOUT_CAP10 | 554.7269 | -18.8438 | 52.4534 | 55.2331 | PASS | BLOCK | PASS |
| F_BREAKOUT_CAP15 | 554.7269 | -18.8438 | 52.4534 | 55.2331 | PASS | BLOCK | PASS |
| F_VOL_DD | 465.4854 | -21.0092 | 49.8792 | 46.3475 | WATCH | BLOCK | PASS |
| A_EQUAL_MAX15 | 161.1841 | -10.5599 | 86.4882 | 16.0488 | BLOCK | BLOCK | BLOCK |
| A_EQUAL_MAX10 | 79.8377 | -8.8187 | 93.1807 | 7.9493 | BLOCK | BLOCK | BLOCK |

## Selected Balanced Sizing Candidate
- Candidate: `D_NIFTY_HALF_BELOW200`
- Selection status: `GATE_PASSING_CANDIDATE`
- Failed gates: ``
- Net return / max DD: `975.1628%` / `-30.4032%`
- Return preservation: `97.0951%`
- Top-five symbol/trade share: `57.0059%` / `57.0059%`
- OOS profitable windows: `3`
- Walk-forward / stress / concentration: `PASS` / `PASS` / `WATCH`

## Return Sacrificed Versus DD and Concentration
The displayed candidate changes drawdown by `0.2636` percentage points versus base and changes top-five symbol concentration by `-0.3867` percentage points. Positive drawdown delta is better; negative concentration delta is better.

## OOS / Walk-Forward Survival
Sizing rules were held fixed across annual 2022-2026 windows. No variant is treated as promotion-grade merely because it improves full-sample return or drawdown.

## Arena Status
Price Action remains the current #1 Arena research strategy. `D_NIFTY_HALF_BELOW200` is a WATCH-grade sizing alternative for recertification, not an automatic replacement for the validated base Arena row. This study does not alter production or router authority.

## Why Promotion Remains Disabled
OOS, walk-forward, concentration, stress, PIT/corporate-action, and live-execution evidence remain below promotion grade. `promotion_eligible=False`, `tiny_paper_allowed=False`, `production_allowed=False`, and `live_router_allowed=False`.

## Recommended Next Task
`RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_POSITION_SIZING`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T18:11:06

## Post-Sizing Arena Recertification
- Main shadow candidate: `PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200`
- Return / max DD: `975.1628%` / `-30.4032%`
- OOS / WF / stress / concentration: `WATCH / PASS / PASS / WATCH`
- Final label: `PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `UPDATE_ARENA_RANKER_WITH_POST_SIZING_PRICE_ACTION`

## Arena Ranker Adoption
- Arena rank: `1`
- Primary candidate: `PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200`
- Net return / max DD: `975.1628%` / `-30.4032%`
- Final label: `PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH`
- Walk-forward and stress: `PASS / PASS`; OOS, concentration, and drawdown remain `WATCH`.
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE`

## Price Action 52W Variant Family Router
- Best low-risk variant: `RISK::ATR2`.
- Best causal router: `ROUTER_C_RISK_ON_OFF`.
- Final label: `PRICE_ACTION_52W_VARIANT_ROUTER_WATCH`.
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER`.
- Promotion, tiny paper, production, and live routing remain disabled.
