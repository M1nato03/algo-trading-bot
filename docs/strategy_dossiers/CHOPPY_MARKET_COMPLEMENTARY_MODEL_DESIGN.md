# Choppy Market Complementary Model Design

Status: research design only  
Last updated: 2026-05-15

> Documentation only. This design does not change production trading logic, Pool A, Pool B, broker routing, approved universe files, or production JSON state.

## 1. Problem Statement

Config 466 is a 252D / 52-week high breakout strategy. It works best when market trend is constructive and volatility is not accelerating. Its losing-year forensics identified 2022 as the one year where the best regime-filtered variant lagged NIFTY:

- Strategy: -8.01%
- NIFTY: +1.06%
- Excess: -9.07%
- Max drawdown: -17.44%
- Win rate: 27.4%
- Profit factor: 0.693
- Avg trade return: -1.46%
- Median trade return: -5.11%
- Loss shape: many small losses

This is a classic hostile environment for 52-week breakout systems:

- Many small failed breakouts.
- Weak follow-through after signal day.
- Sector leadership rotates instead of trending cleanly.
- The benchmark can grind upward while individual breakout names chop.
- Costs accumulate because the strategy keeps taking marginal breakouts.

The goal is not to replace Config 466. The goal is to build a complementary model for choppy / weak-bull / leadership-rotation environments where Config 466 should stand down, reduce activity, or hand the capital sleeve to another research model.

## 2. Environment Definition: CHOPPY_WEAK_BULL

`CHOPPY_WEAK_BULL` is the environment where the index is not broken enough for a bear-market dip model, but not clean enough for a 52-week breakout model.

Definition:

- NIFTY is above SMA200.
- NIFTY is often below SMA50 or repeatedly crossing it.
- NIFTY switches between `BULL_TREND` and `WEAK_BULL`.
- vol20 / vol60 is near 1.0: not a panic spike, but not clean volatility cooldown.
- Many breakouts fail or reverse after entry.
- Sector leadership is narrow, unstable, or rotating.

2022 profile from forensics:

- NIFTY above SMA200: 66.46% of days.
- NIFTY above SMA50: 45.25% of days.
- Avg vol20 / vol60 ratio: 0.96.
- BULL_TREND days: 127.
- WEAK_BULL days: 83.
- BEAR_OR_CORRECTION days: 106.

## 3. Model Candidate A: Sector Rotation / Relative Strength Model

### Role

Allocate research exposure toward the strongest sectors rather than individual 52-week breakout names. This model is designed for periods where the market is not broadly bearish, but leadership is rotating and individual breakouts are unreliable.

### Inputs

- Sector breadth diagnostics.
- Sector 20D / 60D / 120D momentum.
- Sector distance from SMA50 and SMA200.
- Sector volatility state.
- Top stocks per sector.
- Liquidity filters.
- Data guard flags.
- Universe tier checks.

### Outputs

- Top ranked sectors.
- Sector exposure suggestion.
- Research-only sector watchlist.
- Sector leadership confidence.
- Warnings when leadership is too narrow or unstable.

### Why It Helps 2022

2022 did not look like a clean bear collapse or a smooth bull trend. The benchmark held up better than Config 466 because leadership was selective and rotating. A sector rotation model can participate in leadership pockets without forcing every entry to be a 52-week individual-stock breakout.

## 4. Model Candidate B: Broad Trend Participation Model

### Role

When NIFTY grinds upward but the stock breakout model fails, hold index / ETF / proxy exposure in research or paper simulation to reduce cash drag and missed benchmark participation.

### Inputs

- NIFTY above SMA200.
- NIFTY trend positive but breadth mixed.
- Low / normal volatility.
- Config 466 opportunity count low or recent breakout failure rate high.
- Sector leadership unclear.

### Outputs

- Index exposure signal.
- Suggested benchmark participation sleeve.
- Cash-drag reduction flag.

### Why It Helps 2022

The benchmark ended positive while Config 466 lost money. A broad trend participation model may capture grind-up years where the index advances through concentration or rotation rather than broad clean breakouts.

## 5. Model Candidate C: Breakout Quality Filter Upgrade

### Role

Make Config 466 more selective in choppy years without replacing the breakout model.

Possible filters:

- Require sector relative strength.
- Require sector breadth confirmation.
- Require stock above sector moving average.
- Require volume persistence, not just a one-day volume spike.
- Require follow-through close after breakout.
- Avoid repeated failed breakout symbols.
- Add cooldown after false breakout.

### Why It Helps 2022

The losing-year profile was many small losses, not one catastrophic failure. That suggests the strategy was repeatedly accepting low-quality breakouts. A quality filter can reduce churn and cost drag.

## 6. Decision

Recommended build order:

1. Phase 1: Sector Rotation / Relative Strength research.
2. Phase 2: Breakout quality filter upgrade.
3. Phase 3: Broad index / trend participation simulation.

The first model to build should be the Sector Rotation / Relative Strength Model.

Reason:

- It directly targets `SECTOR_LEADERSHIP_MISSED`.
- It can complement Config 466 without changing Config 466 itself.
- It produces interpretable research outputs.
- It can later feed both breakout filtering and allocation decisions.

## 7. Proposed First Implementation

Create:

- `research/sector_rotation_relative_strength_experiment.py`

Research-only outputs:

- `reports/sector_rotation/sector_rotation_scores.csv`
- `reports/sector_rotation/sector_rotation_backtest.csv`
- `reports/sector_rotation/sector_rotation_report.md`

Initial experiment scope:

- Use existing sector mapping where available.
- Rank sectors by 20D / 60D / 120D relative strength.
- Penalize high volatility and weak breadth.
- Test 2022 separately.
- Compare against NIFTY and Config 466 filtered variant.
- Do not place orders or mutate portfolio state.

## 8. Safety Rules

- No live trading.
- No approved-universe changes.
- Research / paper observation only.
- No auto-allocation.
- No broker or execution router calls.
- Must pass data guard checks.
- Must pass universe tier checks.
- Must write only under `reports/sector_rotation/`.

## 9. Relationship With Config 466

Current model roles:

- Config 466 active during `BULL_TREND` and not `HIGH_VOL`.
- Sector Rotation / Relative Strength model active during `CHOPPY_WEAK_BULL` or leadership-rotation environments.
- Pool B active during bear / sector dip environments.

Proposed handoff:

| Environment | Preferred Model |
|---|---|
| BULL_TREND + not HIGH_VOL | Config 466 breakout |
| CHOPPY_WEAK_BULL | Sector rotation / relative strength |
| NIFTY grind with low signal capture | Broad trend participation |
| BEAR_OR_CORRECTION / dip environment | Pool B / mean reversion research |

## 10. Next Research Tasks

1. Build sector rotation score table.
2. Test 2022 specifically.
3. Compare sector rotation against NIFTY.
4. Test whether sector rotation reduces Config 466 bad-year drag.
5. Later combine model allocation rules.

## 11. Sector Rotation Failure-Diagnostics Result

The initial Sector Rotation / Relative Strength experiment was tested against the 2022 "choppy" period with the following results:

- **Baseline Sector Rotation (2022):** -7.06% (NIFTY: +4.41%)
- **Full-Period Return:** 177.46% (NIFTY: 69.80%)

### Diagnostic Findings:
- **Rebound Chasing:** Baseline sector rotation failed in 2022 because it frequently "chased" unstable sector rebounds in Technology and Real Estate, which had the highest failed selection counts.
- **Low-Vol Mitigation:** The `LOW_VOL_SECTOR_FILTER` variant improved 2022 performance to **-0.31%**. While this significantly reduced the drawdown compared to the baseline, it still lagged the NIFTY benchmark.
- **Conclusion:** Pure sector rotation, even with volatility filtering, is insufficient to solve the 2022-style chop. This evidence shifts research priority toward a **Defensive Cash Allocation Model** to actively throttle exposure when stable leadership is absent.

## 12. Final Recommendation

Build the Sector Rotation / Relative Strength experiment first as a baseline, but prioritize the **Defensive Cash Allocation Model** as the primary risk-mitigation layer. The 2022 forensics prove that when broad leadership fails, "staying in the game" through cash preservation is superior to searching for rotation alpha.

