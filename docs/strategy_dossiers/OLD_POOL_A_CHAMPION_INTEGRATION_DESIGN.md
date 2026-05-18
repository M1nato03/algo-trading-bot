# Old Pool A Champion Integration Design

## Purpose

This document defines how the old Quant Sniper v8 walk-forward engine should become the Pool A Champion inside the newer multi-model architecture.

This is a design artifact only. It does not enable live trading, place orders, call broker routing, mutate production JSON state, modify Pool A or Pool B execution, or change `approved_universe.json`.

## 1. Current Decision

The Pool A Champion comparison confirmed that the old walk-forward engine remains the strongest proven Pool A reference.

| Engine | Common-Period Return | Common-Period Max DD | Current Role |
|---|---:|---:|---|
| Old walk-forward champion | 121.32% | -25.62% | Pool A Champion |
| C466 breakout challenger | 29.64% | -13.06% | Challenger |
| C466 defensive challenger | 33.03% | -5.64% | Low-drawdown challenger |
| NIFTY common benchmark | 62.97% | -17.23% | Benchmark |

Decision:

- Old walk-forward engine remains the Pool A Champion.
- C466 remains a challenger/satellite.
- C466 cannot replace the champion until it beats the old engine under identical assumptions.
- The full-system router must preserve the champion's selectivity instead of forcing equity exposure.

## 2. Required Pool A Champion Interface

Any future Pool A Champion adapter should output a normalized trade-intent record. The router and dashboard should consume this interface rather than reaching into strategy internals.

Required fields:

| Field | Meaning |
|---|---|
| `candidate_symbol` | NSE/Yahoo ticker being evaluated. |
| `probability_score` | Model probability or comparable ranked confidence score. |
| `regime_state` | Regime used by the champion, especially SMA200 bull/bear state. |
| `threshold_used` | Entry threshold used for this candidate. |
| `entry_allowed` | Boolean yes/no decision after gates. |
| `position_size` | Suggested quantity or notional allocation. |
| `stop_loss` | Initial stop-loss price. |
| `take_profit` | Initial take-profit price. |
| `time_exit` | Maximum holding-period date or number of days. |
| `volume_veto_result` | Liquidity gate result, including the volume observed. |
| `risk_allocation_used` | Account risk and capital cap used for sizing. |
| `reason_codes` | Machine-readable reason tags explaining allow/reject/sizing decisions. |

Recommended reason codes:

- `PASS_PROBABILITY_GATE`
- `FAIL_PROBABILITY_GATE`
- `PASS_VOLUME_VETO`
- `FAIL_VOLUME_VETO`
- `PASS_PORTFOLIO_CAP`
- `FAIL_MAX_POSITIONS`
- `FAIL_CAPITAL_CAP`
- `ATR_SIZE_APPLIED`
- `BULL_THRESHOLD_050`
- `BEAR_THRESHOLD_065`
- `RANKED_BY_PROBABILITY`

## 3. Mapping Old Logic To The Interface

| Old Champion Logic | Integration Interface Mapping |
|---|---|
| Ranked probability entries | `probability_score`, sorted candidate list, `RANKED_BY_PROBABILITY` reason code. |
| Bull threshold 0.50 above SMA200 | `regime_state`, `threshold_used`, `BULL_THRESHOLD_050`. |
| Bear threshold 0.65 below SMA200 | `regime_state`, `threshold_used`, `BEAR_THRESHOLD_065`. |
| ATR risk sizing | `position_size`, `risk_allocation_used`, `ATR_SIZE_APPLIED`. |
| Max position/capital caps | `entry_allowed`, `reason_codes`, portfolio guard fields. |
| Volume veto | `volume_veto_result`, `PASS_VOLUME_VETO`, `FAIL_VOLUME_VETO`. |
| Hard TP/SL/time exits | `stop_loss`, `take_profit`, `time_exit`. |
| Walk-forward discipline | Adapter must clearly label OOS predictions and avoid lookahead. |

The most important behavior to preserve is not a fixed 0.60 gate. It is:

**Regime-aware probability selectivity.**

## 4. Router Integration

The router and Pool A Champion have separate responsibilities.

Router responsibilities:

- Decide capital sleeve allocation by broad regime.
- Decide how much risk budget Pool A is allowed to use.
- Send unused risky allocation to the defensive sleeve when no valid Pool A entries exist.
- Prevent the system from becoming always-risk-on.

Pool A Champion responsibilities:

- Rank individual equity candidates.
- Apply probability gates.
- Apply volume/liquidity veto.
- Size positions under ATR and portfolio caps.
- Emit TP/SL/time-exit instructions.
- Explain accept/reject decisions with reason codes.

Critical rule:

**The router may allocate capital to Pool A, but it must not force Pool A trades if the champion rejects all candidates.**

If Pool A has a 40% sleeve but only enough valid candidates for 15% exposure, the remaining 25% should flow to the defensive sleeve or cash-equivalent protection layer according to the current router design.

## 5. C466 Role

C466 remains useful, but it is not the Pool A Champion today.

Current role:

- Research challenger.
- Possible low-drawdown satellite.
- Possible breakout-specific sleeve after additional allocation testing.

Restrictions:

- Do not merge C466 into Pool A Champion unless it preserves old-style selectivity or beats the old champion.
- Do not let C466 replace ranked probability entries merely because it has lower drawdown.
- Do not let defensive-sleeve performance hide weak C466 entry alpha.

Promotion requirements:

1. Beat old champion on the same period.
2. Use the same or stricter cost assumptions.
3. Produce daily equity, drawdown, yearly returns, and trade-level audit outputs.
4. Preserve or improve return/drawdown tradeoff.
5. Prove no lookahead or universe leakage.

## 6. Required Future Implementation

Create:

`research/old_pool_a_champion_adapter.py`

Purpose:

Research-only adapter that converts the old champion's signal logic into the normalized Pool A Champion interface.

Initial scope:

- Load old walk-forward signals/equity/trades where available.
- Recreate or expose candidate-level decisions without mutating production state.
- Emit a research CSV of normalized champion decisions.
- Compare adapter decisions against historical old walk-forward behavior.
- Prove the adapter can reproduce old metrics before any dashboard or router use.

Suggested outputs:

- `reports/pool_a_champion_adapter/champion_candidate_decisions.csv`
- `reports/pool_a_champion_adapter/champion_adapter_summary.csv`
- `reports/pool_a_champion_adapter/champion_adapter_report.md`

The adapter must not call `execution_router`, broker APIs, Telegram action alerts, or live/paper state mutation functions.

## 7. Safety Rules

1. No live trading changes.
2. No router replacement until the adapter reproduces the old champion behavior.
3. Preserve walk-forward discipline.
4. No lookahead in feature, target, regime, or threshold construction.
5. Do not use current fundamentals or valuation as historical gates unless point-in-time data exists.
6. Do not modify `approved_universe.json`.
7. Do not mutate production JSON state during research.
8. Keep C466 as challenger until evidence promotes it.
9. Treat Pool B, sector rotation, and defensive sleeve as complements, not replacements for Pool A entry alpha.

## 8. Integration Sequence

### Phase 1: Freeze Champion Contract

Adopt this interface as the target contract for Pool A Champion research outputs.

### Phase 2: Build Research Adapter

Implement `research/old_pool_a_champion_adapter.py` and reproduce old champion behavior.

### Phase 3: Compare Adapter To Old Walk-Forward

Verify that the adapter reproduces:

- Total return.
- CAGR.
- Max drawdown.
- Win rate.
- Trade count.
- Yearly returns.
- Dynamic threshold behavior.

### Phase 4: Router Simulation

Only after reproduction, test:

- Old Champion alone.
- Old Champion + Defensive Sleeve.
- Old Champion + Pool B.
- Old Champion + C466 satellite.
- Old Champion under full-system router.

### Phase 5: Paper-Mode Integration Design

If research is clean, design a paper-only dashboard/trade-sheet integration. Production execution remains out of scope until separately approved.

## 9. Final Verdict

The old walk-forward engine should become the Pool A Champion inside the multi-model architecture through a research-first adapter.

C466 remains a serious challenger, but it cannot replace the champion today. The correct integration is not "old vs new"; it is:

- Old Champion owns proven Pool A entry alpha.
- Router controls regime capital allocation.
- Defensive Sleeve receives unused risky capital.
- Pool B handles bear/correction dip behavior.
- C466 remains a satellite/challenger until it earns promotion.

Next implementation task:

**Build `research/old_pool_a_champion_adapter.py` as a research-only adapter.**

