# Pool B Exit Rule Experiment

Mode implemented: Current Open Position Replay.

Mode 2, a full historical sample backtest with entry simulation, is intentionally left as TODO. This pass does not rewrite Pool B entries or mutate production state.

## Variants

- **A_BASELINE**: Mirrors current production logic: 28% close-based stop, then 2 consecutive closes above SMA200.
- **B_RECOVERY_TREND**: Marks recovery on first close above SMA200, then holds until SMA200 breakdown or 3x ATR trailing stop.
- **C_HYBRID_PARTIAL**: Sells 50% on first SMA200 recovery when quantity allows, then trails the remainder like Variant B.

## Summary

| variant | positions_tested | closed_positions | open_mtm_positions | total_return_pct | average_return_pct | win_rate_pct | profit_factor | average_holding_days | max_drawdown_pct | max_giveback_after_recovery_pct | sma_exits | atr_trailing_exits | stop_loss_exits | partial_exits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A_BASELINE | 8 | 0 | 8 | 0.33 | 0.82 | 37.5 | 5.07 | 12.0 |  | 0.0 | 0 | 0 | 0 | 0 |
| B_RECOVERY_TREND | 8 | 0 | 8 | 0.33 | 0.82 | 37.5 | 5.07 | 12.0 |  | 0.0 | 0 | 0 | 0 | 0 |
| C_HYBRID_PARTIAL | 8 | 0 | 8 | 0.33 | 0.82 | 37.5 | 5.07 | 12.0 |  | 0.0 | 0 | 0 | 0 | 0 |

## Limitations

- This is not a full portfolio simulation; max drawdown is not computed.
- Open positions are marked to market at the latest available close when no exit has triggered.
- Variant B/C keep the production 28% hard stop as a catastrophic safety rule.
- ATR trailing stops use intraday Low against the trailing stop after recovery activation.
- Recovery activates only after an end-of-day close above SMA200, so it cannot stop out on the same recovery day.
