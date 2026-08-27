# Twelve years instead of five, and the answer gets worse

The panel was rebuilt on 2026-08-15 back to **2012-01-02** (audit 10 PASS / 0
WARN / 0 FAIL). The arena's 2021-02-01 start had never been a choice — it was a
data limit, because the old panel began 2020-01-01 and PA52's 472-bar warmup ate
the rest. With 1,085 symbols now carrying ≥472 bars by 2014 and ~280 tradeable
names a year from 2015, the window moves to **2014-01 → 2025-12**.

## The board

| strategy | total | CAGR | gates |
|---|---:|---:|---:|
| MACD E2/X2 | 173.4% | 8.7% | 6/9 |
| Supertrend ST_21_3/CLOSE | 165.9% | 8.5% | 5/9 |
| PA52 52w breakout | 154.5% | 8.1% | 3/9 |
| ~~Equal-weight PIT universe~~ | ~~1019.0%~~ | ~~22.3%~~ | — |
| **PIT buy-and-hold benchmark** | **246.5%** | **10.9%** | — |

> **Benchmark corrected 2026-08-16.** The 1019.0% figure was screened for
> survivors — it kept 370 of 716 point-in-time names, 368 of which were still
> listed in 2025 — and it rebalanced to equal weight every bar. The honest
> comparison, one rupee into each name the bar after it enters the universe and
> never sold, is **246.5%**. The strategy rows are unchanged and no gate verdict
> moved. See [BENCHMARK_DEFECT_AND_ENTRY_EDGE.md](BENCHMARK_DEFECT_AND_ENTRY_EDGE.md).

**Buying the universe and doing nothing else still beats the best strategy here**,
by 73 points over twelve years — 10.9% compounded against roughly 8%. The
original claim of a 6.6× gap was an artifact of the screened benchmark; the
direction was right and the magnitude was not.

The five-year window said the same thing more quietly — nothing beat the
benchmark there either. Twelve years removes any argument that the sample was
unkind.

## Two gates that got *better*, and one that got much worse

**G8 REALIZED now passes for Supertrend and MACD**, both with `0 still open at
the final bar`. For those two the defect that made PA52's original +1004%
meaningless — profit sitting in positions the exit rules never closed — really
does dissolve once the window is long enough for positions to close.

**PA52 is the exception, and an earlier version of this page got it wrong by
saying all three passed.** PA52's G8 is still **False** at 3/9. Of its 79 trades,
21 are `Force_Close` — 18 still open at the window end, 3 delisted early — worth
**+3607 points**, while everything its exit rules actually closed comes to
**−470**. Twelve years of data did not cure it; the strategy simply has no exit
for a winner, so its entire profit remains a mark on positions it never sold.

**G6 STABILITY is now judged on twelve observations instead of five.** MACD
turns in 11/12 positive years and passes comfortably; Supertrend manages 7/12.
On the old window this gate was deciding a strategy's fate on five data points
inside a single regime cycle.

**G7 VS RANDOM ENTRY is the one that should end the discussion.** On twelve
years:

- Supertrend sits at the **4.3rd percentile** of random timing (198% actual
  against a random median of 260%)
- MACD sits at the **3.4th percentile** (191% against a random median of 273%)

Both were already below random on the five-year window (15.7th and 7.5th). With
more data it is not close. **Entering these names on randomly chosen dates beats
the signals that chose them**, in ~96% of draws.

That is a statement about the *entries*, not the exits or the sizing. Whatever
these strategies are contributing, it is not timing.

## What this does not say

It does not say the universe selection is worthless — the benchmark's 22.3% CAGR
is itself a result of the point-in-time top-200-by-turnover screen, and that
screen is doing real work. It says the **signals layered on top of it destroy
value** relative to holding the same names.

It also does not settle costs. The benchmark pays nothing to trade; the
strategies pay 50bps round trip on every entry and exit. A fair reading is that
the benchmark is the *free* version of the same universe exposure, and beating it
requires the signal to earn back its own turnover — which none of these do.

## Provenance

`E:/Python/quant_panel/run_arena.py` (window at `:50`) · `run_ledger.jsonl` ·
panel `px.parquet` rebuilt 2026-08-15 15:58, audit 10 PASS.

Each dashboard row now carries the window it was actually run on. Another
session is running GTF variants on the old 2021-02 window against the same
ledger, and a 12-year 173% beside a 5-year 21% under one header reads as
comparable when it is not — which is the exact failure the arena exists to end.
