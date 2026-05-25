# Recovery Regime Middle-State Design

Research/design only. This dossier defines a middle state between binary BEAR and BULL runtime logic so Pool A recovery evidence can be tracked without manually flipping regime or mutating paper execution state.

## States

- `BEAR`
- `RECOVERY_PROBATION`
- `RECOVERY_CONFIRMED`
- `BULL_CONFIRMED`
- `CHOP`
- `RISK_OFF`

## Why Manual BULL Flip Is Not Allowed

- Destroys auditability.
- Breaks reproducibility.
- Can be overwritten by scheduler.
- Can accidentally trigger executor later.
- Hides whether model or human caused activation.

## Recovery Probation Concept

`RECOVERY_PROBATION` exists when NIFTY is still below SMA200, but scanner/HMM/short-trend evidence suggests an early recovery may be forming. In this state, real Pool A remains blocked by default, but Pool A shadow activation is allowed.

Candidate evidence:

- NIFTY below SMA200 but gap improving.
- Price above 20D or 50D moving average if available.
- HMM posture not `RISK_OFF`.
- Scanner candidates present.
- Top scanner candidates pass a higher recovery threshold.
- No data freshness FAIL.
- No corporate-action/data-guard FAIL for selected candidates.

## Threshold Policy

- Bull confirmed threshold can retain old champion style near `0.50`.
- Below-SMA/recovery should be stricter.
- Recovery probation threshold should begin at `0.65`, with `0.60` only after evidence supports it.

## Allowed Actions

- `BEAR`: real Pool A blocked; shadow allowed.
- `RECOVERY_PROBATION`: shadow active; optional tiny paper only after approval; 5-10% cap; high threshold.
- `RECOVERY_CONFIRMED`: limited paper after approval; 10-20% cap; HMM scaler required.
- `BULL_CONFIRMED`: normal Pool A paper rules allowed.
- `CHOP`: shadow or reduced only.
- `RISK_OFF`: no Pool A; defensive only.

## Next Implementation

Create `research/pool_a_shadow_daily_tracker.py` to track shadow MTM and forward returns without mutating `paper_trades.json`.

No live trading, broker calls, production JSON mutation, `paper_trades.json` mutation, `master_regime.json` mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
