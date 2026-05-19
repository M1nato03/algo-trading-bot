# Pool B Swing-Low Guard

Status: shadow mode only.

## Why This Exists

The Pool B swing-low experiment rejected full structural exits for now.

Research result:

- Full swing-low exits improved drawdown but cut returns too much.
- Main full-exit false-stop rate was 71.13%, which is too high for production exits.
- Stop-add gate and hybrid behavior looked better:
  - C_STOP_ADD_GATE: 69.05% return, -8.61% max drawdown, 332 T2/T3 adds blocked in replay.
  - D_HYBRID: 71.59% return, -8.49% max drawdown, 352 T2/T3 adds blocked in replay.

Conclusion: use swing-low structure as a shadow risk layer and possible stop-add gate, not as a full exit.

## Current Production Behavior

Pool B exits are unchanged:

- 28% close-based catastrophic stop from average entry.
- Existing SMA200 recovery exit behavior.
- No swing-low full exit.

The swing-low guard currently reports structure state and whether a T2/T3 add would have been blocked. It does not block by default.

## Config Flags

Safe defaults:

```text
POOL_B_SWING_LOW_GUARD_ENABLED=false
POOL_B_SWING_LOW_SHADOW_MODE=true
POOL_B_SWING_LOW_PIVOT_N=2
POOL_B_SWING_LOW_ATR_BUFFER=0.5
POOL_B_SWING_LOW_CONFIRM_CLOSES=2
```

Only if `POOL_B_SWING_LOW_GUARD_ENABLED=true` and `POOL_B_SWING_LOW_SHADOW_MODE=false` will the scanner enforce a T2/T3 add block. That is intentionally off.

## State Labels

- `STRUCTURE_OK`: latest confirmed swing-low structure is holding.
- `STRUCTURE_WEAK`: price is below the swing low or has started closing below the structural stop.
- `STRUCTURE_BROKEN`: price has closed below the structural stop for the configured confirmation count.
- `RECOVERING`: price reclaimed the structural stop after a break, but has not reclaimed the swing low.

## Reporting Fields

`dip_buyer_status.json` now includes, per open position:

- `latest_swing_low`
- `latest_swing_low_date`
- `structural_stop`
- `atr_buffer_used`
- `consecutive_closes_below_stop`
- `structure_state`
- `would_block_add`
- `tranche_affected`

The top-level `swing_low_guard` object records the active configuration and any T2/T3 add candidates that shadow mode says would have been blocked.

## Production Recommendation

Keep this in shadow mode until it has enough live-forward evidence. The first production candidate, if promoted later, should be the stop-add gate only. Do not promote the full swing-low exit without a much lower false-stop rate.
