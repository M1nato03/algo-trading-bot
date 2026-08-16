# What survived everything

After eight strategies, six retracted findings and every control I could think of, **one
thing is still standing** — and it is small, unglamorous, and not a strategy at all.

**Drop the worst-momentum decile from the index. Hold the rest.**
Worth roughly **0.5–1.2% a year**, positive in 4 of 4 universe-half combinations, and it
survives 200bps of costs.

---

## How it was found, which matters more than the number

Not by searching. By noticing the one thing that never varied.

Across every measurement, the **bottom momentum decile was always terrible**:

| universe | bottom decile | index |
|---|---|---|
| top-200 | −0.2% | 15.2% |
| never-top-200 | 5.9% | 24.5% |

Meanwhile the **top** decile was erratic — 0.4% against a 9.4% index in 2014-19, then
34.0% against 21.0% in 2020-25. And on the never-used small-cap universe, *no decile at
all* beat the index (best 20.1%, index 24.5%).

So the signal was never telling us what to buy. It was telling us what to avoid. The
rule follows from that rather than from a sweep.

## The result

Both sides costed, monthly rebalance, drifting weights, point-in-time universe:

| universe | variant | 2014-19 | 2020-25 | both |
|---|---|---|---|---|
| top-200 | plain index | 8.2% | 20.9% | 14.5% |
| top-200 | **minus worst 10%** | **10.3%** | **21.0%** | **15.6%** |
| never-top-200 | plain index | 13.7% | 26.1% | 19.9% |
| never-top-200 | **minus worst 10%** | **14.2%** | **27.3%** | **20.7%** |

Turnover rises only 8.2% → 10.5% and 10.2% → 12.5% per rebalance, which is why it
survives costs:

| universe | 25bps | 50bps | 100bps | 200bps |
|---|---|---|---|---|
| top-200 | +1.19% | +1.11% | +0.95% | +0.62% |
| never-top-200 | +0.94% | +0.85% | +0.67% | +0.33% |

## What is honestly weak about it

**Statistically marginal.** Date-block bootstrap on the daily edge, 3,000 draws:

| universe | 95% CI on the annual edge | |
|---|---|---|
| top-200 | [−0.13%, +1.95%] | **not significant** |
| never-top-200 | [+0.02%, +1.37%] | significant, barely |

One of two, and that one's lower bound is +0.02%. This is a small effect measured on
twelve years of one market. It is not a discovery.

**It is not a strategy.** It is a refinement to holding the index — same ~90% of the
names, same rebalance, marginally better. Nobody gets rich on it and it will not feel
like anything.

**It has a prior, which is the point.** That the short leg carries most of the momentum
premium is a standard result in the literature. This is not a novel pattern found in
noise; it is a known effect showing up where it should.

## Why this one is believed when six others were not

Every retracted finding shared a shape: a large number, reported before a control was
applied. This one is the opposite — a small number, produced after the controls, and it
was built on the single observation that had already replicated everywhere.

The six that died, and what killed each:

| finding | killed by |
|---|---|
| trend-gate ranking | re-ranked on a second window — Spearman −0.476, it inverted |
| GTF 6/7 score floor | market-adjusting: the gain was exposure, not edge |
| GTF distal stops | a width-matched control: it was stop width |
| the breakout's alpha | benchmarking against momentum instead of the index |
| momentum top decile | point-in-time membership: 39.3% → 13.0% |
| the D2 "sweet spot" | the never-used universe: no decile beat the index there |

Three controls caught all six, and none costs more than a minute of compute:

1. **benchmark held at the strategy's own exposure** — otherwise you are measuring
   participation, not skill
2. **a negative control** — something that ought to lose, scored identically. If it wins,
   the construction is broken
3. **point-in-time membership** — universe eligibility checked per day, never "anything
   that qualified at some point"

`final_scoreboard.py` makes all three mandatory rather than optional.

## The bottom line, plainly

Twelve years, eight strategies, one panel. **Nothing beats holding the index.** The best
available improvement is to hold the index minus its worst-momentum tenth, for perhaps
half a percent to one percent a year, marginally significant.

That is a real answer, and it took six retractions to earn it.
