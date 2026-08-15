# GTF: the final answer, and what nine configurations of raw returns could not see

**GTF's demand/supply zones carry no measurable alpha on NSE daily bars.** Everything
they earned was the market rising underneath them.

This supersedes the headline of `GTF_V9_OUT_OF_SAMPLE.md`, which reported the 6/7 score
floor as a confirmed finding. The 73.6% and 26.2% figures in that report are correct;
the interpretation was not.

---

## The measurement that changed the answer

Nine configurations were scored on **raw returns**. In a market that tripled, a raw
return tells you very little: any strategy that holds stock some of the time will post a
large positive number and look like it works.

The question was never "did it make money" but "did it make more than its own market
exposure would have made anyway":

```
alpha = trade return  −  what the equal-weight index did over the SAME days
                         the position was open
```

**Same days, not a fixed horizon.** A trade held 7 bars is charged 7 bars of market; one
held 60 is charged 60. Anything coarser lets a strategy that happens to hold through
strong stretches book the difference as skill.

## The result, across every slice tested

| universe | window | config | trades | raw/trade | market, same days | **alpha** | net of 50bps | 95% CI on alpha |
|---|---|---|---|---|---|---|---|---|
| top-200 | 2021–25 | 7/7 | 352 | 1.680% | 1.599% | **+0.081%** | −0.419% | [−0.815%, +0.997%] |
| top-200 | 2021–25 | 6/7 | 1,332 | 1.323% | 1.332% | **−0.009%** | −0.509% | [−0.444%, +0.405%] |
| never-top-200 | 2021–25 | 7/7 | 214 | 2.958% | 1.654% | **+1.304%** | +0.804% | [−0.343%, +3.092%] |
| never-top-200 | 2021–25 | 6/7 | 1,149 | 1.731% | 1.551% | **+0.181%** | −0.319% | [−0.440%, +0.820%] |
| never-top-200 | **2014–20** | 7/7 | 142 | 0.390% | 1.407% | **−1.017%** | −1.517% | [−2.270%, +0.166%] |
| never-top-200 | **2014–20** | 6/7 | 701 | 1.313% | 1.762% | **−0.450%** | −0.950% | [−1.063%, +0.193%] |

**Not one of the six is statistically significant.** Alpha ranges from −1.017% to
+1.304% and straddles zero throughout. Net of a 50bps round trip it is negative in five
of six. Intervals are date-block bootstrapped at 4,000 draws, because trades cluster
heavily on the same days and resampling them independently would shrink every interval
to nothing.

## What this overturns

**The 6/7 finding was exposure, not edge.** Relaxing GTF's hard 7/7 cutoff took returns
from 26.2% to 73.6% out of sample, and I reported that as GTF's Ep8 claim vindicated.
The decomposition shows why it replicated so cleanly: it raised **market exposure** from
14.4% to 62.0%, and beta replicates trivially in a rising market. Its alpha is +0.181%,
which is −0.319% after costs.

**The one alpha that looked real does not survive.** The +1.304% on small caps in
2021–25 was the best number in the project. Its confidence interval includes zero, and
on the **2014–20 window of the same universe — never used for anything** — it reverses
to **−1.017%**.

**Holding longer is beta too.** Raw returns rise steeply with horizon (+24.30% at 250
bars); market-adjusted they go *negative* (−1.61%). So the exit rule was not the
constraint, and no trailing stop or longer hold recovers anything.

**There is no lower-risk version to lever up.** The benchmark wins risk-adjusted as
well: Ret/DD 1.92 vs 10.27 on top-200, 4.66 vs 11.79 on small caps.

## Why nothing further is worth running

Alpha is the quantity every remaining idea would have to operate on — exits, sizing,
ranking, universe, regime. Across six measurements on independent slices it is
indistinguishable from zero and negative as often as positive. **No exit rule, position
size, ranking or universe can manufacture edge from a signal that has none.** That is
arithmetic, not pessimism.

The one mechanism that could have produced returns without stock-selection alpha —
timing market exposure — was tested separately in the regime work and failed to
generalise to any other strategy.

## What was actually true along the way

Several things reported earlier remain correct and are worth keeping:

- **The rig was constraining the strategy.** Jenil's challenge was right. The hard 7/7
  cutoff removed 93% of surviving signals, the harness was long-only against a doctrine
  with 16,699 supply zones, and G9 compared a 20%-deployed book to a fully-invested
  benchmark. All three were real defects and all three are fixed.
- **Risk-based sizing hurts this strategy** — it halves concurrent positions (~12 → ~6),
  and a 41.8% win rate with a 2.3:1 payoff needs many small bets. Sharpe 0.81 → 0.02.
  This contradicts GTF's own teaching.
- **Ranking admission by GTF's own score makes it worse** — 14.0% → 3.2%, with entry
  timing collapsing to the 8.3rd percentile of random.
- **The geometry is real.** The detector reproduces GTF's patterns, the body/wick
  asymmetry is implemented as taught, and the trade construction is coherent. Nothing
  here says the method is incoherent — only that it does not beat its own beta.

## Corrections I made to my own reporting

Three, all of which changed a conclusion:

1. **"GTF is closed, its edge is 6× smaller than its trading cost."** That measured
   57,446 *raw* zone touches. The strategy trades the ~2.4% that survive its filters,
   which carry ~14× that edge. A statement about the score in isolation was reported as
   a statement about the system.
2. **"The 6/7 effect is confirmed out of sample."** Confirmed, but the confirmed
   quantity was exposure. This document.
3. Two same-base reporting faults — G3 printing a gross figure beside a cash-constrained
   headline, and my own capital line putting deployed-capital return beside total-capital
   benchmark. Both fixed; the gates themselves were left untouched so no logged result
   moved.

## The verdict

GTF is a coherent, well-taught method whose zones are real and whose trade construction
is sound. Traded on NSE daily bars over fourteen years, across four universes and two
windows and nine configurations, **it returns what its market exposure returns, and
slightly less after costs.**

`gtf_alpha_decomposition.py` reproduces the table above. It is the measurement this
project should have run first, and the one worth keeping for every strategy that follows.
