# Momentum works on this panel — and the gates could not score it

> ## ⚠️ RETRACTED — the result below is look-ahead. See "The retraction" at the end.
>
> The universe was every name that was `in_univ & verified` **at any date in the
> window**. Over twelve years that means a stock which grew into the top 200 by 2024 was
> in the universe from 2014 — and it grew into it *because it went up*. Momentum selects
> past winners, so the look-ahead lands directly in its lap.
>
> With a true point-in-time universe on both sides:
>
> | | total | CAGR |
> |---|---|---|
> | momentum top decile | 307.5% | **13.0%** |
> | equal-weight benchmark | 409.9% | **15.2%** |
> | bottom decile (control) | −37.8% | −4.0% |
>
> **Momentum loses to the benchmark.** The 4,439% was the look-ahead.
>
> What survives: the signal genuinely ranks — top decile +13.0% against bottom −4.0%, a
> 17-point spread. Past winners do beat past losers. But the top decile does not beat
> the average, so long-only momentum is not a strategy here.
>
> Everything below is left as written, because the attacks it survived were real and the
> one it did not survive is the point.

**The first thing in this project that clearly beats buying the market.** It is also
**not certified**, because the QS-VALIDATE harness cannot represent it — a limitation of
the harness, not a failure of the strategy, and one that affects every long-window
comparison made here.

---

## The result

12-1 momentum: twelve-month return skipping the most recent month, top decile, monthly
rebalance, equal weight at rebalance drifting between them, long only, PIT top-200
universe, 2014-2025.

| | total | CAGR | max drawdown | Sharpe |
|---|---|---|---|---|
| **momentum @ 50bps** | **4,439%** | **39.3%** | **−47.9%** | **1.51** |
| equal-weight benchmark | 1,054% | 23.7% | −56.1% | 1.21 |
| momentum @ 100bps | 3,115% | 34.8% | | |
| bottom decile @ 50bps *(control)* | 78% | | | |

Higher return, **lower** drawdown, higher Sharpe, and it survives doubled costs despite
~50% monthly turnover.

## What it survived, all specified before it was run

**The rebalance artifact.** My basket originally took the equal-weight mean of held
names every day, which silently rebalances daily and harvests volatility nobody can
trade. Rebuilt so weights drift between monthly rebalances: **736.2% vs the daily
version's 640.8%** on top-200 2021-25. The artifact was working *against* momentum, not
for it.

*(A bug surfaced here too: the "monthly" and "daily" constructions printed identical
numbers to the decimal, because weights were pinned at equal weight and never drifted.
Two supposedly different constructions agreeing exactly is a bug signal, not a finding.)*

**The negative control.** The bottom decile by the same signal underperforms
equal-weight everywhere — 79.1% vs 255.3%, 49.4% vs 250.6%, 359.6% vs 433.6%, and 78%
vs 1,054% over the full window. Momentum predicts past losers underperform; they do. A
factor whose losers also won would have meant a broken construction, and a negative
control is what caught two separate bugs earlier in this project.

**Survivorship.** Only 1 name of 444 stops trading before the window ends (0.2%), and 1
of 392 on the small-cap slice. Mid-window delisting cannot be carrying this.

**Capacity.** Held names have a median daily turnover of ₹21.9 crore. A ₹1 crore book
trades 0.04% of one day's volume monthly; ₹100 crore is 4.31%, still inside the ~10%
rule of thumb.

**Regime.** Beat equal-weight in **11 of 12 years**, losing only 2016 (−6.1). Through
the 2018-19 correction it fell 16.9% against equal-weight's 29.2%. It did not need a
bull market.

## Why it is not certified — two structural problems in the harness

**1. G9 compares a non-compounding strategy with a compounding benchmark.**
`cash_constrained` books P&L against a fixed ₹10L and never grows position sizes; the
benchmark reinvests. On the same equal-weight series over 2014-2025:

| | |
|---|---|
| benchmark, compounded | **1,053.6%** ← what G9 compares against |
| benchmark, simple fixed base | **265.9%** ← how the strategy is scored |

**The convention alone is worth 4.0× over twelve years** — 1.91× over five. Every G9
result in this project carries this, and the distortion grows with window length. GTF's
conclusions survive it (20.7% against a fair ~126% still loses), but the margin was
overstated roughly twofold.

**2. The trade-list framework cannot hold a fully-invested basket.** A decile portfolio
needs ~100% of capital by construction, so the cash-constrained book refused **396 of
1,464** holding spells and returned 88.7% — a different strategy from the one measured.
The arena harness was built for signal-driven strategies taking fixed ₹50k positions;
a rebalanced basket does not fit it.

So the gates returned 5/8 and the number is not meaningful. **Not certified is the
correct status, and "could not be scored" is the correct reason.**

## What this is and is not

**Is:** evidence that a standard, published, decades-old factor works on Indian equities
over twelve years, with a negative control behaving correctly and no obvious artifact
explaining it.

**Is not:** a proprietary edge. Anyone can buy momentum, and several Indian funds and
index products already package it. Nothing here is unique to us.

**Also not:** live-ready. It is a paper portfolio with a simplified cost model — flat
basis points on turnover, no market impact and no slippage on the rebalance day. The
50bps and 100bps columns bracket a plausible range; they are not an execution model.

## Why this got a certification attempt when GTF never did

GTF was one course tested nine ways until something looked good, so every finding had to
survive the suspicion it was found by looking — and three of them did not. Momentum is a
single pre-specified factor with decades of out-of-sample evidence across markets;
testing it here confirms a prior rather than searching a space. That is a materially
weaker multiple-comparison problem, and it is the whole reason it was worth running.

## What to fix next in the harness

1. **G9 must compare like with like** — either compound the strategy or measure the
   benchmark on a fixed base. This affects every logged result and is the higher priority
   of the two.
2. **A portfolio-mode path** for basket strategies, scoring a weight series rather than a
   trade list.

Both matter beyond momentum: any strategy holding a full book over a long window has been
scored against a benchmark it was never allowed to compete with fairly.

---

## The retraction

Everything above was measured on a universe defined as **every name that was
`in_univ & verified` at any date in the window**. That is a look-ahead, and over a
twelve-year window it is a large one: a stock that grew into the top 200 by 2024 sits in
the universe from 2014, and it grew into the top 200 *because it went up*. Momentum
selects past winners, so the bias lands exactly where it does the most damage.

This is the same defect I found and fixed in the GTF arena runner earlier — membership
must be earned at each date, not anywhere in the window — and I did not carry the fix
across to this probe.

Re-run with a true point-in-time universe on **both** sides (the benchmark is the
equal-weight of the names eligible that day, not of all 554):

| | total | CAGR |
|---|---|---|
| momentum top decile | 307.5% | **13.0%** |
| equal-weight of the PIT universe | 409.9% | **15.2%** |
| bottom decile (control) | −37.8% | −4.0% |

**Momentum underperforms the benchmark.** The 39.3% CAGR and the 4,439% total were the
look-ahead, not the factor.

**What genuinely survives.** The negative control still separates hard: top decile
+13.0% against bottom −4.0%, a **17-point annual spread**. The signal really does rank —
past winners beat past losers by a lot. What it does not do is beat the *average*,
because the middle deciles outperform the extremes. So the ranking is real and long-only
top-decile momentum is not a strategy on this panel.

**What was learned about the process, again.** Five findings in this project have now
looked real and died to a control that had not been held fixed:

1. the trend-gate ranking — inverted between windows (Spearman −0.476)
2. the 6/7 score floor — market exposure, not edge
3. GTF distal stops — stop width, not geometry
4. the breakout's alpha — momentum exposure, and mixed against it
5. momentum itself — look-ahead in universe membership

The pattern is identical every time: a large number, and one control I had not applied.
The controls that caught them are cheap and there are only three — hold a benchmark at
the strategy's own exposure, run a negative control, and make every membership and
signal decision point-in-time. **None of them costs more than a minute of compute.**
