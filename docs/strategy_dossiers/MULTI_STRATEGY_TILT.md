# The blend works — and so does the timing, once the structure is right

> **⚠️ SUPERSEDED IN PART, 2026-08-16. Read this box before the rest.**
>
> This document originally concluded *"the blend works, the timing does not."*
> **That conclusion was wrong, and the reason it was wrong is instructive.**
>
> Jenil asked the right question: *did you build a structure for deciding which
> strategy to use when, or did you pick a point?* The honest answer was **half
> structure, half my preference** — the direction was measured and the threshold
> untuned, but I took the strongest of six signals without charging for the
> search, tested one lookback (63 bars), and set the tilt at 70/30 because the
> literature says "modest".
>
> Mapping the whole space — **6 signals × 4 lookbacks × 5 tilt magnitudes = 120
> configurations** — the best cell is **trailing 126-day market return, full
> switch**:
>
> | | timed switch | static 50/50 | momentum alone |
> |---|---:|---:|---:|
> | total | **865.5%** | 590.1% | 653.6% |
> | max drawdown | **−22.0%** | −27.6% | −29.8% |
> | Sharpe | **1.41** | 1.32 | 1.22 |
> | 2014-19 / 2020-25 | 240.4% / 183.6% | 189.3% / 138.6% | 163.0% / 186.6% |
>
> It beats both baselines on **every** measure, in **both** halves, after 168
> points of switching cost, with only 16 regime changes in twelve years. Against
> a block-shuffled timing null at **5,000 draws, zero beat it** — p = 0.0002
> against a Bonferroni bar of 0.000417 for having searched 120 cells.
>
> **The caveat, which is not small:** the effect is horizon-specific. At a
> 126-bar lookback the tilt gradient is monotone up (590 → 640 → 692 → 747 →
> 866); at 252 it is weaker; at **21 and 63 bars it runs the wrong way
> entirely**. A narrow peak is the classic signature of overfitting. What argues
> against that reading is a prior that existed before the test: six months is the
> canonical momentum formation horizon, and NSE's own Nifty200 Momentum 30 index
> is built on **6-month and 12-month** returns — not 3-month. My original 63-bar
> choice was outside the horizon the literature uses, which is why it failed.
>
> **Removing the 30% cash cap, as asked:** more cash is monotonically worse.
> 0% → 865.5% / −22.0% / 1.41 · 25% → 644.1% · 50% → 471.8% · 75% → 338.1% ·
> 100% → 234.7% / **−31.7%**. Drawdown does not improve at all until 50% and
> then gets *worse*. **Illiquidity is already the defensive sleeve, and unlike
> cash it still earns** — the two-strategy switch is self-hedging, so cash has
> nothing to add.
>
> Everything below documents the first, narrower attempt. Its findings about
> correlation, the corrected premise, and the 240-point turnover bug all stand.

---

# The original conclusion: the blend works, the timing does not

Asked for: work out *why* illiquidity won one window and momentum the other, then
let each take the reins when conditions favour it — because no single strategy
keeps its edge forever.

**Answer: the reasoning is right, the mechanism is real and measurable, and
tilting on it still loses to simply holding both.** A static 50/50 mix is the
thing worth running.

---

## 1 — The premise, corrected before building on it

Put both books on the **same universe** and the lead changes hands **six times in
eleven years**, not once:

| illiquidity wins | momentum wins |
|---|---|
| 2015, 2016, 2018, 2022, 2023, 2025 | 2017, 2019, 2020, 2021, 2024 |

The impression of a clean 2014-2020 / 2021-2025 split came from the earlier grid
search, where the 2014-2020 leaders were illiquidity at **annual cadence, top 5**
— a far more concentrated configuration, and on a different universe threshold.
Not the same strategy.

They are also **0.803 correlated** day to day. Both are long-only books holding
nineteen names from one universe, so switching between them is a bet on two
versions of the same exposure. Nothing in the whole tested set is
anti-correlated; the matrix runs 0.49 to 0.80, and the least-correlated thing
(Supertrend, 0.54) is only that low because it sits in cash.

## 2 — The mechanism you predicted is real

Regressing next quarter's momentum-minus-illiquidity spread on lagged, observable
conditions:

| condition (all knowable before the bar) | corr | \|t\| |
|---|---:|---:|
| **trailing 63-day market return** | **+0.358** | **2.49** |
| trailing 63-day market volatility | −0.284 | 1.92 |
| market above its 200-day average | +0.257 | 1.74 |
| breadth · dispersion · drawdown | ~0 | <0.7 |

`|t|` uses the **effective** sample size (bars/63) — overlapping forward windows
would otherwise inflate every statistic roughly eightfold.

All three live signals say the same thing, and it is exactly the hypothesis:
**momentum wins after a rising quarter, illiquidity after a falling or volatile
one.** It is also weak-to-moderate evidence — `|t|` 2.49 on ~45 effective
observations.

## 3 — What happened when it was traded

| book | total | CAGR | max DD | Sharpe | 2014-19 | 2020-25 |
|---|---:|---:|---:|---:|---:|---:|
| momentum alone | **653.6%** | 18.3% | −29.8% | 1.22 | 163.0% | 186.6% |
| illiquidity alone | 517.0% | 16.4% | −26.1% | 1.29 | 213.2% | 97.0% |
| benchmark (buy & hold) | 552.1% | 16.9% | −46.8% | 1.07 | 96.0% | 232.8% |
| **static 50/50** | 590.1% | 17.5% | **−27.6%** | **1.32** | 189.3% | 138.6% |
| inverse-volatility blend | 540.8% | 16.7% | −26.2% | 1.29 | 183.8% | 125.8% |
| Arm A · timed tilt 70/30 | 570.3% | 17.2% | −30.8% | 1.27 | 167.2% | 150.8% |
| Arm B · tilt + 30% cash | 455.2% | 15.4% | −31.3% | 1.18 | 146.2% | 125.5% |

**The pass mark, declared before running, was better risk-adjusted — similar
return with materially lower drawdown, or more return at equal drawdown.**

- **Static 50/50 passes.** −63.5 points of return buys +2.2 points of drawdown
  and +0.10 of Sharpe, and it is *lower drawdown in both halves* (−22.3% and
  −16.8% against momentum's −25.6% and −19.7%). That is diversification behaving
  as diversification, not a one-window artifact.
- **Arm A fails.** It gives up 83 points of return *and* draws down deeper
  (−30.8% vs −29.8%). Only Sharpe is marginally better.
- **Arm B fails worse**, on both axes.

### The shuffled-timing null

Scramble the regime signal in 63-bar blocks, keeping its duty cycle, 200 draws:

| arm | real | shuffled median | percentile |
|---|---:|---:|---:|
| Arm A · total return | 570.3% | 497.5% | **95.5th** |
| Arm A · Sharpe | 1.27 | 1.20 | 91.5th |
| Arm B · total return | 455.2% | 391.4% | 89.0th |
| Arm B · Sharpe | 1.18 | 1.15 | 64.5th |

Arm A's timing clears the 95th percentile on return and misses it on Sharpe. So
the signal is **marginally real and practically useless** — real timing beats
random timing, and both lose to not timing at all.

## 4 — The pre-registered predictions, scored

| | prediction | result |
|---|---|---|
| P1 | 0.803 correlation ⇒ the 50/50 returns less than momentum alone | **right** — 590.1% vs 653.6% |
| P2 | any blend's drawdown lands between the two, not below both | **right** — −26.1 / −27.6 / −29.8 |
| P3 | the weak signal ⇒ the tilt fails the shuffled null | **right, mixed** — 95.5th on return, 91.5th on Sharpe |
| P4 | cash cuts drawdown more than Arm A, at the cost of return | **WRONG** |

**P4 is the interesting failure.** Adding a capped cash sleeve made the drawdown
*worse* — −31.3% against Arm A's −30.8% — while costing 115 points of return. It
loses on both axes at once. The reason is the ordinary one: de-risking *after* a
down quarter means being out of the market for the rebound, and the rebound is
where the recovery from a drawdown comes from. Cash did not cut the drawdown; it
delayed the recovery.

## 5 — A 240-point bug in this file, found and fixed

The first version re-read the regime **every bar**. A trailing return oscillates
around zero, so the sign flipped **103 times in twelve years**, summing to 82.4
in weight change and burning **240 points**: Arm A printed 368.7% where the same
weights uncharged give 608.7%.

That is not a fact about regime tilting — it is a fact about rebalancing a
quarterly book daily, and it inverted the conclusion until it was caught. The
tell was that *random* tilting scored 337.8%, nearly the same as real tilting:
when the null is as good as the signal and both are far below the static blend,
the cost structure is the problem, not the timing.

The regime is now sampled only at quarterly rebalance bars and held between them.
`test_multi_strategy.py` pins it: more than 60 regime changes in twelve years
fails the suite.

## What this means

**Hold both. Do not try to time between them.**

The static 50/50 is the recommendation: 590.1% against momentum's 653.6%, with a
shallower drawdown in every half and the best Sharpe of anything tested (1.32).
You give up ~64 points of headline return for a book that is less dependent on
one strategy continuing to work — which is precisely the durability you were
asking for.

This matches the literature rather than contradicting it. AQR's *Factor Timing is
Hard* concludes factor return predictability is "empirically too weak to produce
timing benefits, with buy-and-hold portfolios accounting for a dominant fraction
of factor momentum returns." That is what happened here, measured on this panel.

## Provenance

`multi_strategy.py` · `preregistration/multi_strategy.json` ·
`test_multi_strategy.py` (8 tests) · `reports/multi_strategy.json`.
Components: `momentum_plus.rank_and_hold_buffered` and
`factor_lib.rank_and_hold`, both on the ≥₹0.5 cr universe, marked with
`wide_universe.mark_frame`. Board unchanged; `px.parquet` untouched.

Sources: [Factor Timing is Hard — AQR](https://www.aqr.com/Insights/Perspectives/Factor-Timing-is-Hard) ·
[Dynamic Factor Allocation Leveraging Regime-Switching Signals](https://arxiv.org/pdf/2410.14841)
