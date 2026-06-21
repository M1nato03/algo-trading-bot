# Supertrend Role Tests

## Verdict

The fixed Supertrend role pass is complete. Best tested role:
`EXIT_OVERLAY / ST_14_3` with status `HARMFUL`.

It produced `35.6681%` common-capital net return
and `-5.705%` drawdown. Supertrend helped the PA52 primary:
`False`.

## Scope

- ST_7_3 and ST_14_3 only
- Exit overlay, bullish confirmation, bearish veto, and half-size helper
- Frozen PA52 entries and common-capital comparator
- No parameter search or candidate replacement

The PA52 Arena headline and this common-capital role test use different capital
conventions and must not be compared directly.

## Final label

`SUPERTREND_ROLE_TESTS_NO_HELPFUL_ROLE`

## Exact next task

`RETAIN_SUPERTREND_STANDALONE_SHADOW_CANDIDATE`

## Permissions

Promotion, tiny paper, production, and live routing remain false.

## Hard warning

This does not authorize live trading, broker execution, tiny paper, production routing, or strategy-rule changes.
