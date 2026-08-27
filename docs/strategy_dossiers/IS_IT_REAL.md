# Is any of it real? The strongest tests available, and what survived

Jenil pushed back on a plan and asked whether it was foolproof. It was not. This
is what happened when the question was taken seriously, and **it retracts the
best number I produced today.**

---

## The hole in everything I had reported

Every result today passed a **block-shuffled timing null**, and the 126-day
switch passed it emphatically — 0 of 5,000 shuffles beat it.

That null asks: *given this configuration, is its timing better than random
timing?*

It never asks: *was choosing this configuration, out of 125, the overfit?*

Those are different questions, and a grid search always wins the first one,
because the shuffle is applied **after** the winner has been chosen. Only the
second question decides whether a backtest means anything.

## The test that answers it

Bailey, Borwein, López de Prado & Zhu's **Combinatorially Symmetric
Cross-Validation**. Split the timeline into 16 blocks, form all
**C(16,8) = 12,870** ways of choosing half as in-sample; in each, take the
configuration with the best in-sample Sharpe and see where it ranks out of
sample. **PBO** is the share of splits where the in-sample winner lands *below*
the out-of-sample median.

| | tilt grid (120 configs) | factor screen (42 configs) | momentum family (20) |
|---|---:|---:|---:|
| **PBO** | **73.0%** | **64.7%** | **62.3%** |
| median OOS rank of the winner | 16.2nd pctile | 36.9th pctile | 37.5th pctile |
| degradation slope (OOS on IS) | **−0.90** | **−0.97** | −0.82 |
| P(selected config loses money OOS) | 0.0% | 0.7% | — |

A degradation slope near **−1** means a better in-sample Sharpe predicts an
almost exactly *worse* out-of-sample one. Selection here is not merely
uninformative — it is counterproductive.

**Every selection layer in this project fails.** Choosing the best tilt, the best
factor, or the best member of the momentum family are all close to coin flips,
and the coin is weighted slightly against you.

### What the deflated Sharpe missed

`qs_validate.deflated_sharpe` substitutes `√(1/n_observations)` for the
dispersion of Sharpe across trials. The observed dispersion across 120 configs is
**0.038 annualised**; the assumed value is **0.295**. The approximation was
therefore *conservative*, so no earlier DSR needs revising upward — but it also
means **DSR was never going to catch this**. It read 0.98 on a configuration that
PBO condemns. The two measure different things, and for a grid search PBO is the
one that binds.

## The untouched sample

The panel starts **2012-01-02**. Every result in this project starts
**2014-01-01**. 495 trading days had never been seen by any strategy, grid or
null — the only genuinely clean sample in existence here.

| on 2012-2013 | return | max drawdown |
|---|---:|---:|
| **126-day switch** (the headline) | **−10.4%** | −33.0% |
| static 50/50 | +2.0% | −24.2% |
| **momentum alone** | **+13.4%** | **−17.1%** |
| illiquidity alone | −8.6% | −32.5% |
| benchmark | +5.8% | −29.3% |

One year, after warm-up, in a specific market. A smell test, not evidence — but
it agrees with PBO: the selected winner is the one that fails.

## Purged, embargoed cross-validation

Twelve folds, 63-bar embargo either side of each test block:

| | in-sample Sharpe | out-of-sample Sharpe |
|---|---:|---:|
| selecting the best configuration | 1.43 | **1.10** |
| the equal-weight ensemble | — | **1.28** |

**The ensemble beat the selected winner in 8 of 12 folds.** Not choosing is
better than choosing.

## What actually survives

**Established — no selection involved, so PBO does not apply:**

1. **The benchmark was wrong.** 1019.0% was survivorship-screened and silently
   rebalanced daily. Correct figure **246.5%**. A bug fix, not a choice.
2. **The universe was costing more than half the return.** The top-200 flag is
   far stricter than a ₹10L book needs — excluded names had ₹9.41 cr median daily
   turnover, so a ₹50,000 order is 0.053% of a day. Buy-and-hold: top-200
   **246.5%** vs liquidity-defined **552.1%**. Threshold declared in advance,
   sensitivity swept, delisting floor tested.
3. **The three original strategies have no name-selection edge** — date-matched
   null, with a calibrated instrument.
4. **G7's null was survivorship-biased**, and is fixed.

**NOT established:**

5. That momentum is the best factor — PBO 64.7%.
6. That the 126-day switch works — PBO 73.0%, and it loses on the held-out year.
7. That any particular configuration beats its siblings.

## So what should actually be held

Two defensible answers, and neither requires picking a winner:

| | total | max DD | Sharpe | 2014-19 | 2020-25 |
|---|---:|---:|---:|---:|---:|
| **buy & hold the liquid universe** | **552.1%** | −46.8% | 1.07 | 96.0% | 232.8% |
| **momentum family, equal-weighted** | 478.1% | **−26.6%** | **1.16** | 128.0% | 153.5% |

The momentum overlay trades **74 points of return for 20 points of drawdown** and
a better Sharpe. That is a legitimate risk-management choice. **It is not an
alpha claim, and it should not be sold as one.**

**The single largest and most reliable finding of the day is the universe, and it
required no strategy at all.**

## Retracted

- **865.5% / −22.0% / Sharpe 1.41** for the 126-day switch — PBO 73.0%, loses
  10.4% on the held-out year. Do not quote it.
- **"Momentum is the best factor"** — it won a search whose selection process is
  a coin flip. It may well be good; that has not been shown.
- The tilt surface's `n_beating_control_on_both = 45 of 96` reads as broad
  support. Under CSCV those cells do not hold their rank out of sample.

What stands from the earlier documents: the benchmark correction, the universe
finding, the entry-edge nulls, the G7 fix, the 240-point turnover bug, and the
cash-sleeve result.

## Provenance

`overfitting_tests.py` (CSCV/PBO, proper DSR) · `ensemble_and_holdout.py`
(ensembles, purged CV, held-out 2012-2013) · `pbo_factor_screen.py` ·
reports under `E:/Python/quant_panel/reports/`.

Board unchanged — 173.4 / 165.9 / 154.5. `px.parquet` untouched.
