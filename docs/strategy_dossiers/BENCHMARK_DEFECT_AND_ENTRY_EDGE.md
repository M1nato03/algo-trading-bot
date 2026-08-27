# The benchmark was wrong, and the entries have no edge

Asked for: check whether a simple, common-sense mistake of mine has been
corrupting the strategies, the arena and eventually the backtest — because the
results looked implausibly bad.

**Answer: yes. Two mistakes, both in the benchmark, and one of them was in my own
first attempt to fix the first one.** Correcting them shrinks the strategies'
apparent shortfall from 846 points to 73. It does not rescue them, and a new test
built during the correction explains why.

---

## 1 — The benchmark was screened for survivors

`run_arena.py` built its close matrix like this:

```python
W = px[...].pivot_table(index="date", columns="symbol", values="close")
W = W.dropna(axis=1, thresh=int(len(W) * 0.9)).ffill()
EW = ((1 + W.pct_change().fillna(0).mean(axis=1)).cumprod().iloc[-1] - 1) * 100
```

That `dropna` is correct for the job it was written for — marking open positions
to market needs a dense price matrix. The defect is that `W` was then **also used
as the benchmark**, and for that job "must have bars on 90% of twelve years" is a
*still listed at the end* filter.

| | names | of which still trading in 2025 |
|---|---:|---:|
| point-in-time universe (what the strategies trade) | 716 | 569 |
| what reached the benchmark | 370 | **368** |

346 names were dropped, 147 of them because they stopped trading before 2025. The
strategies had to live through every one of those deaths. The index they were
scored against had excluded them.

This is the same family as the two defects found on 2026-08-15 — the panel was
rebuilt survivorship-free and then `in_univ` was collapsed to "ever in the
universe" — and it survived both audits because it hides inside a line that reads
like data cleanup.

## 2 — And it was silently rebalancing (this one was mine)

My first correction fixed the survivorship half, priced the result at 410.6%, and
was still wrong.

`ret.where(mask).mean(axis=1)` averages returns **every bar**. That is not
buy-and-hold — it is a ~400-name portfolio rebalanced back to equal weight daily,
for free, selling winners and buying losers every session. And that matters more
than usual here, because the open question from the time machine was precisely
that *the benchmark wins because it never sells*. A benchmark that secretly
trades every day cannot be the thing that claim is measured against.

It was caught by an internal inconsistency, not by re-reading the code: the
"benchmark" priced at 410.6% while random 19-name **buy-and-hold** draws from the
same pool averaged 731%. A portfolio cannot differ from the average of its own
constituents by 320 points. After the fix they agree — 246.5% against 247%.

## The corrected benchmark

One rupee into each name the bar after it first enters the point-in-time
universe, then never touched; cash until then. The strategies' own entry
eligibility, with no exit rule — which is exactly the advantage under test.

| construction | total | what it is |
|---|---:|---|
| screened + daily-rebalanced | **1019.0%** | what the board reported |
| all listed names, rebalanced | 910.5% | survivorship-free, wrong eligibility |
| in-universe, rebalanced daily | 368.3% | right eligibility, still trades daily |
| **point-in-time buy-and-hold** | **246.5%** | **the honest comparison** |

## The corrected board

| strategy | total | CAGR | gates | vs benchmark |
|---|---:|---:|---:|---:|
| MACD E2/X2 | 173.4% | 8.7% | 6/9 | −73 pts |
| Supertrend ST_21_3/CLOSE | 165.9% | 8.5% | 5/9 | −81 pts |
| PA52 52w breakout | 154.5% | 8.1% | 3/9 | −92 pts |
| **PIT buy-and-hold** | **246.5%** | **10.9%** | — | — |

**No strategy return moved and no gate verdict changed** — 173.4 / 165.9 / 154.5
before and after, and G9 fails against 246.5% exactly as it failed against
1019.0%. What changed is the size of the story: a 6.6x shortfall was really 1.4x.

---

## The question that actually mattered

Correcting the benchmark made something look promising. Take Supertrend's
entries and simply never sell, and the book returns **531.3%** — more than double
the 246.5% benchmark, and above the 95th percentile of random 19-name
portfolios. MACD's never-sell returns 429.0%. That reads as real entry skill
being destroyed by bad exits, and it would have put the trailing stop straight
back on the table.

It is an artifact, and the artifact is visible once stated: **a 19-slot book that
never sells funds only its first 19 signals**, and those landed in early 2014 with
twelve years to compound, while a random draw includes names that only became
eligible in 2023 and had two. That comparison measures holding periods, not stock
picking.

So entry quality was measured against nulls matched on what confounds it, across
every admitted signal rather than the first 19:

- **SELECTION** — same entry *date*, a different symbol from the names actually
  eligible that day
- **TIMING** — same *symbol*, a different eligible date for it
- **BOTH** — a random eligible (symbol, date)

| strategy | entries | held to end | date-matched null | verdict |
|---|---:|---:|---:|---|
| Supertrend | 1,271 | 150.4% | 151.1% | no edge |
| MACD | 677 | 138.2% | 154.0% | **worse than random** |
| PA52 | 79 | 148.8% | 177.6% | no edge |

And over the period each trade was actually held — what the strategy really
collects — Supertrend 3.1% vs 2.8%, MACD 5.6% vs 6.0%, PA52 39.7% vs 42.6%.
Nothing anywhere near the 95th percentile.

### Why this negative result can be believed

"The test is broken" and "there is no edge" produce identical output, so the
instrument was calibrated before its verdict was accepted:

| planted book | required | got |
|---|---|---|
| hindsight-picked best eligible name each day | ~100th pctile | **100.0** |
| hindsight-picked *worst* name each day | ~0th pctile | **≤1.0** |
| symbols drawn from the null's own distribution | ~50th pctile | inside 5–95 |

It was also wrong once in the flattering direction: the nulls first drew from
`in_univ` lagged one bar, while `run_arena.win()` admits an entry only where
`in_univ` is true on the entry bar itself. Fixed; the verdicts did not move.

**⚠️ CORRECTION 2026-08-16 — G7 had the same defect, and I cited it as
corroboration before finding that out.**

This section originally read: *"Independent corroboration, from a gate that
already existed — Supertrend 198% at the 4.3th pctile of random timing, MACD at
the 3.4th. G7 has been reporting this the whole time."*

**Those percentiles were void.** `random_entry_null` drew its random entries
uniformly over the columns of `closes`, and `closes` is `W` — the same
survivorship-screened 370-name frame this document is about. The gate that asks
"did the signal beat random timing" was comparing against random picks from names
that survived to 2025, and applying no point-in-time mask at all. That makes the
null far too strong, so G7 failed strategies harder than the evidence warranted.
It was the second place the screened frame was being used as something it is not.

Drawing instead from the point-in-time eligible set:

| strategy | actual | old null median | old pctile | new null median | **new pctile** | gates |
|---|---:|---:|---:|---:|---:|---:|
| PA52 | 157% | 150% | 54.0 | 68% | **96.0** | 3/9 → **4/9** |
| Supertrend | 198% | 260% | 4.3 | 167% | **84.2** | 5/9 |
| MACD | 191% | 273% | 3.4 | 156% | **84.2** | 6/9 |

So the truth is close to the opposite of what I reported: on a fair null these
books beat 84–96% of random ones, and **PA52 now passes G7**.

*The fix is verified, not merely different.* G7 randomises symbol AND date, which
is the same question `entry_edge_null`'s BOTH null asks; the two were written
days apart and now agree to within ~2 percentile points (96.0 vs 96.1, 84.2 vs
86.3, 84.2 vs 82.2). Before the fix they disagreed by 80.

**The no-entry-edge finding is unaffected**, because it never rested on G7. It
rests on the SELECTION null, which holds the entry date fixed and swaps only the
symbol — and that one drew from the correct point-in-time pool from the start.

The two nulls are not in conflict; they ask different questions:

| null | what it randomises | what it therefore measures | result |
|---|---|---|---|
| G7 / BOTH | symbol **and** date | avoiding bad periods — market timing | 84–96th pctile |
| SELECTION | symbol only, date held | stock picking, given the day | **38–48th pctile** |

**These strategies time market exposure better than random. They do not pick
better names.** And the timing is not worth enough: the shortfall decomposition
puts 41–73 points on capital sitting in cash, which is the price of that timing,
and it exceeds what the timing buys back.

---

## Where the missing points actually go

If the entries really are random, the whole shortfall has to be explained by
things that are not stock picking — costs, and capital sitting in cash. A large
unexplained residual would mean the story was incomplete.

The gap is split against a **matched-null book**: the same entry dates, the same
holding periods, the same 19 slots and the same cash mechanics, but a randomly
chosen eligible symbol in each slot, averaged over 200 draws. That holds trading
frequency and holding period fixed, so what is left is attributable rather than
assumed.

| strategy | gap | exposure (cash) | selection | cost | **residual** |
|---|---:|---:|---:|---:|---:|
| PA52 | 92.0 | **73.0** | +16.7 | 2.4 | **0.000** |
| Supertrend | 80.6 | **62.2** | −13.9 | 32.3 | **0.000** |
| MACD | 73.1 | **40.9** | +14.7 | 17.4 | **0.000** |

*Positive selection = the strategy's own names and exits did WORSE than random
ones on the same calendar.*

**The residual is zero to three decimals for all three.** Nothing is
unaccounted for. The dominant term everywhere is **exposure** — 41 to 73 of the
73 to 92 missing points are simply capital not being in the market. Cost is next,
and it is brutal for Supertrend at **32.3 points** across 1,271 round trips.

Selection is small and, where it is favourable at all, not significant:
Supertrend's real book returns 198.2% gross against a matched null of 184.3%,
which sits comfortably inside the null's own 5–95% band of 131%–232%. That is
the same verdict the entry-edge test reached by a different route.

## What this means

**The strategies are not broken and their exits are not the problem. There is no
NAME-SELECTION edge for a better exit to protect.** They enter names that are
indistinguishable from a random eligible name on the same day, hold them for a
while, and collect roughly the market's drift on the capital they happen to have
deployed. They lose to buy-and-hold for the two most ordinary reasons available:
**they are often in cash, and they pay to trade.**

What they *do* have — visible only once G7's null was fixed — is market timing:
they are out of the way during bad stretches, which is why they beat 84–96% of
randomly-dated books. That is a real property and it is the reason PA52 passes
G7. It is simply not worth what it costs, because being out of the way is the
same thing as being in cash, and cash is the single largest line in the
shortfall.

That also settles two things that were queued:

- **The trailing stop is not worth building.** Not because the ceiling is out of
  reach (the previous reasoning, which rested on the wrong benchmark) but because
  there is nothing under it.
- **The regime-conditional overlay is not worth running.** Timing *when* to
  deploy a strategy requires the strategy to have something to deploy. The
  −0.95 correlation between benchmark return and strategy edge that motivated it
  is mostly arithmetic: `edge = strat − bench`, so that correlation is negative by
  construction for any beta below 1, and the betas are 0.68 / 0.31 / 0.18.

The one number that still looks like skill is MACD's +5.9%/yr regression alpha at
beta 0.18. The null test is the more direct measurement of the same thing and it
says no: a book that is in cash much of the time will show a positive intercept
when a straight line is fitted through it, and that intercept is not an edge.

## What was NOT found

No look-ahead, no mistimed fill, no sign error, no accounting fault. The
strategies do what they say. The panel is sound — the 2026-08-15 audit stands at
9 PASS / 0 FAIL and `px.parquet` was not touched here. **The mistake was in what
they were being compared to, twice.**

## Guarding it

`test_benchmark_construction.py` (7) — buy-and-hold must equal the mean of its own
constituents (the check that caught the rebalancing imposter); nothing may move
before a name is eligible; a delisted name must stay flat; `EW` may not be
computed from the screened frame; both numbers must stay printed.

`test_entry_edge_null.py` (5) — the instrument must flag a planted edge, flag a
planted anti-edge, stay neutral on a null-distribution book, and draw its
alternatives from the same bars the arena would have allowed.

## Provenance

`arena_book.py` (shared panel + admitted books, refuses to serve any book that
does not reproduce the board) · `benchmark_audit.py` · `exit_ceiling_measurements.py`
· `entry_edge_null.py` · `run_arena.py` (F18) · reports under
`E:/Python/quant_panel/reports/`.

Suites green: 154 (project) · 36 (engines and traces) · 12 (new). Board
unchanged; `px.parquet` untouched.
