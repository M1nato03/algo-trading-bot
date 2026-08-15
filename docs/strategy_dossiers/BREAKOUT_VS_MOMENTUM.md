# The breakout beats the market and loses to momentum

**Not established as an edge.** The 252-day breakout was the one engine that survived
the alpha decomposition. Measured against the benchmark that actually matters — a cheap
momentum basket rather than the equal-weight index — it wins in two slices and loses
badly in the third, and the third is the large-cap universe where most capital would go.

Also in this document: a **measurement error of my own** that inflated several numbers
reported earlier today, and how it was caught.

---

## Why momentum is the right benchmark

A 252-day breakout is a momentum strategy by construction: it buys what has just made a
one-year high. Momentum is a known factor that a cheap fund already sells. So "beats the
equal-weight index" is the weak question. The real one is whether it beats the thing
that already does what it does.

Benchmark: **12-1 momentum** — twelve-month return skipping the most recent month, top
decile, monthly rebalance, equal weight. The skip-month is standard and it matters,
because including the last month mixes in short-term reversal, which pulls the opposite
way. Monthly rebalance, not daily: a daily-rebalanced basket picks up a
volatility-harvesting bonus nobody could trade, and this basket exists to represent
something a person could actually hold.

## The result

Both sides on one convention — P&L on a fixed ₹10L base, and the benchmark held at the
strategy's *own daily exposure*, so nothing is compared against a fully-invested book.

| slice | exposure | strategy | vs equal-weight | **vs momentum** |
|---|---|---|---|---|
| top-200 2021-25 | 90.6% | 144.3% | +34.3% | **−34.3%** |
| small-cap 2021-25 | 89.0% | 133.4% | −2.4% | **+9.2%** |
| small-cap 2014-20 | 79.5% | 217.2% | +76.5% | **+37.6%** |
| *MACD — negative control* | | | | |
| top-200 2021-25 | 93.8% | 97.3% | −20.3% | −93.3% |
| small-cap 2021-25 | 93.0% | 99.8% | −39.9% | −32.2% |
| small-cap 2014-20 | 92.8% | 209.6% | +34.7% | −7.3% |

The control behaves coherently — MACD is negative against momentum in all three slices
and against equal-weight in two, matching its negative per-trade alpha. That coherence
is what says the method is working.

**The breakout beats the market and does not reliably beat momentum.** It loses 34.3
points to a momentum basket in large caps, where most capital would actually be
deployed, and beats it by 9.2 and 37.6 in small caps. Two of three is not a finding when
the failure is in the most investable slice and three earlier findings in this project
died at exactly this stage.

## Two errors found while doing this, both mine

**1. The momentum benchmark returned exactly 0.0% for the first year of every slice.**
The 12-1 signal needs 252 days of history and I built the price frame over the *window*
only, so the lookback was empty at the start. Not "momentum had a bad year" — an empty
benchmark, which made the strategy look enormously better than momentum (+180%, +394%).

**What caught it was the negative control.** MACD destroys 44–116 points against
equal-weight, yet appeared to *beat* momentum in two slices. A method that calls the same
engine terrible and excellent depending on the benchmark is broken, not insightful. That
is the whole reason MACD is carried through every row.

**2. I was compounding a fixed-base P&L series.** `daily_equity` returns daily P&L as a
fraction of the *starting* capital, so it **sums** to the simple return. I ran
`(1+r).cumprod()` on it, which treats a fixed-base P&L as a rate on a growing base:

| engine | `cash_constrained` (the real book) | `sum(daily)` | `(1+r).cumprod()` |
|---|---|---|---|
| BREAKOUT252 | 144.3% | **144.3%** | 287.0% |
| MACD | 97.3% | **97.3%** | 142.4% |
| MEANREV | 13.3% | **13.3%** | 8.4% |

`sum` matches the frame-independent book exactly; compounding doubled it. Worse, I was
compounding the strategy while the benchmark was compounded correctly — two different
conventions inside one comparison, which is why the selection number swung between
+35.0%, −23.8% and +104.9% across three attempts at the same measurement.

**What this affects.** Every return and max-drawdown figure I computed via
`(1+r).cumprod()` from `daily_equity` — in the portfolio-blend test and the stop-overlay
test. **Sharpe ratios and correlations are unaffected** (no compounding is involved in
either), and both of those conclusions were reached on Sharpe, so they stand:
GTF adds nothing to a blend, and GTF stops do not help other engines. The headline
GTF figures are also unaffected — they come from `cash_constrained`, not from a
compounded curve.

## Where this leaves it

The 252-day breakout is the best thing measured in this project: it genuinely beats the
equal-weight index in two of three slices, and its per-trade alpha was significant in
two. But against the correct benchmark it is mixed, and it is worst exactly where it
would matter most.

That is not a reason to certify it. It is a reason to say plainly that **no strategy
examined here has demonstrated an edge over a cheap passive alternative** — GTF over the
market, and the breakout over momentum.

The measurement stack built along the way is the durable output:
`gtf_alpha_decomposition.py`, `arena_alpha_decomposition.py`, `breakout_alpha_probe.py`.
Run them before a backtest, not after nine of them.
