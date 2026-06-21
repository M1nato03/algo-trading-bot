# MACD + SMA200 Arena Adapter

## Verdict

`MACD_SMA200_STANDALONE_SHADOW_CANDIDATE`

Best fixed variant: `E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE`.
Net return / max drawdown: `166.6085%` /
`-11.3618%`.

OOS / walk-forward / stress: `WATCH /
WATCH / PASS`.

Standalone Arena rank eligible: `True`.

## Role profile

| role_id | role_hypothesis | evidence_from_standalone_result | evidence_from_oos_walkforward | evidence_from_stress | role_score_0_to_100 | role_status | exact_next_test | validation_scope |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| STANDALONE_ALPHA | Fixed MACD/SMA200 trend strategy. | Best E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE: net 166.6085%, DD -11.3618%. | OOS WATCH; WF WATCH. | Stress PASS. | 87.41 | PROMISING | Evaluate as an unranked Arena standalone candidate. | HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF |
| CONFIRMATION_FILTER | Bullish MACD/SMA200 state may confirm other trend entries. | Best E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE: net 166.6085%, DD -11.3618%. | OOS WATCH; WF WATCH. | Stress PASS. | 71.11 | PROMISING | Build causal interaction role tests. | HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF |
| VETO_FILTER | Non-bullish MACD/SMA200 state may veto weak trend entries. | Best E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE: net 166.6085%, DD -11.3618%. | OOS WATCH; WF WATCH. | Stress PASS. | 68.64 | WATCH | Build causal interaction role tests. | HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF |
| REGIME_HELPER | Breadth of bullish MACD/SMA200 states may annotate trend regime. | Best E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE: net 166.6085%, DD -11.3618%. | OOS WATCH; WF WATCH. | Stress PASS. | 64.33 | WATCH | Build a separate breadth/regime contract. | HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF |
| EXIT_OVERLAY | Bearish cross or SMA200 loss may serve as an exit overlay. | Best E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP / NEXT_CLOSE: net 166.6085%, DD -11.3618%. | OOS WATCH; WF WATCH. | Stress PASS. | 59.64 | WATCH | Build causal interaction role tests. | HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF |

The leading role is a research hypothesis only. No interaction role is enabled
by this adapter.

## Governance

- Fixed MACD 12/26/9, SMA200, and ATR14 x3 only.
- Symbol-level child orders with verified delivery fees and 10 bps slippage.
- Report-local validated OHLCV only; root `data_cache` is not used.
- Current-universe PIT membership caveat remains.
- Promotion, tiny paper, production, and live-router permissions are false.

## Exact next task

`RECERTIFY_MACD_SMA200_ARENA_REGISTRATION`

## Hard warning

**Research-only. This does not authorize live trading, broker execution, tiny paper, production routing, or runtime mutation.**
