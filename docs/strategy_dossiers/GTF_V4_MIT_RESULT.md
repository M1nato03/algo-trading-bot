# GTF MIT cascade — the result

**Status:** NOT CERTIFIED · 5/9 gates · logged to `run_ledger.jsonl` as `GTF_MIT_v1`
**Run:** once, on a pre-registered configuration, 2026-08-15

---

## The headline

GTF's real monthly-income cascade — **Monthly location → Weekly trend → Daily
execution** — built from their own course, with their own numbers, on a clean 14-year
NSE panel, returns **20.7%** against a **240.8%** equal-weight benchmark over
2021-02-01 → 2025-12-31. It scores **5 of 9 gates**.

This is the answer, and it is a stronger answer than v3's.

v3 scored the same 5/9 but carried a real excuse: the panel began in 2020, leaving ~13
monthly bars, so location and trend were both collapsed onto the weekly frame. GTF
teach three timeframes and v3 tested two. That objection is now gone — the panel
reaches back to 2012-01-02, there are **106 monthly bars** before the window opens, and
**84% of symbols carry ≥24 completed months** of warmup.

Given the real third tier, the cascade performed **marginally worse** than the proxy:

| | return | max DD | Ret/DD | gates | positive years |
|---|---|---|---|---|---|
| v3 proxy (Weekly location) | 21.6% | −9.0% | 2.40 | 5/9 | 3/5 |
| **v4 real cascade (Monthly location)** | **20.7%** | **−8.9%** | **2.33** | **5/9** | **4/5** |
| benchmark (equal-weight PIT) | 240.8% | — | — | — | — |

Both were run on the identical rebuilt panel and identical 444-name universe, so this
is a like-for-like comparison. The monthly tier is not the missing ingredient.

## What the monthly tier *did* do

It improved **stability**: G6 went from 3/5 to 4/5 positive years, and 2022 flipped
from −0% to +1%. GTF's emphasis on monthly location is not baseless. It simply is not
worth enough to change the verdict.

## The falsification predictions

These directions were written down before the run. Two of the three had already been
falsified on the v3 panel and were repeated unchanged rather than quietly dropped.

| prediction | Ret/DD | predicted | observed | verdict |
|---|---|---|---|---|
| P2 remove the trend gate (C4) | 2.90 | REDUCE | INCREASE | **FALSIFIED** (2nd time) |
| P3 remove the curve gate (C6) | 1.63 | REDUCE | REDUCE | **HELD** |
| P4 trade all zones, not nearest (B1) | 2.36 | REDUCE | INCREASE | **FALSIFIED** (2nd time) |

baseline Ret/DD 2.33.

**One of GTF's three testable structural claims survives contact with the data.** The
curve/location rule is real: removing it costs 30% of risk-adjusted return. The trend
filter and the nearest-fresh-zone rule are not supported — removing either *improves*
the result, on two independent panels, in the same direction both times.

That is a specific, useful finding. It is not "GTF is wrong"; it is "GTF's location
concept has support, and two of their filters do not."

## The part that is easy to miss

The strategy is **starved, not broken**. 352 trades over five years across 444 names.
Peak capital deployed was **₹6.0L of ₹10L**, peak concurrency 12 of 19 slots. Max
drawdown is only −8.9% and Ret/DD of 2.33 is respectable.

GTF's 7/7 criteria are so restrictive that in a market where the average name returned
240%, the method sat in cash most of the time. It loses to the benchmark not mainly by
picking badly — G7 puts it at the 65th percentile of random entry timing, so entry
selection is mildly positive — but by **participating too little**.

## Scope limits, stated plainly

- **Equal notional**, not GTF's position sizing. This tests their zone-SELECTION claim
  and says nothing about their risk-management claim.
- **Long only**, daily bars. GTF teach intraday refinement of entries; that is not
  testable on this panel and was never claimed to be.
- The spec (`GTF_ZONE_SPEC_v2.md`) is still **UNSIGNED** — it is my reading of the
  course, not Jenil's confirmation of it.
- `n_configs_certifying = 4`. The deflated-Sharpe bar rose accordingly rather than
  being reset on the "the data changed, not the strategy" argument, which would have
  been the most defensible-sounding way to cheat available here.

## What was found on the way, which matters more than the result

Extending the panel to 2012 **silently broke every corporate-action adjustment before
Oct 2019**. Asian Paints' 1:10 split booked as a real −90.02% day; Axis Bank −80.09%;
three 1:1 bonuses at ~−50%. This is precisely the corruption that once sat undetected
beneath a "CERTIFIED" +1004% strategy for months.

Three independent failures had to line up, and all three are now fixed:

1. the yfinance reference window was the literal `"2019-12-01"` — correct when the
   panel began in 2020, silently wrong the moment it began in 2012. Now derived from
   the panel's own span.
2. the cache-validity guard checked *symbol* coverage but not *date* coverage, so it
   reused a cache holding every symbol and six of fourteen years. A guard written to
   catch stale caches, blind to the way this one was stale. Now checks span.
3. the heuristic fallback keyed on whole symbols, so a name whose reference began in
   2019 counted as "covered" for 2013 and got neither the reference path nor the
   fallback. Now keyed per symbol-date, which closes the gap for any name yfinance
   starts late on rather than only for today's window.

**The 10-check audit passed while this corruption was present.** A self-consistency
audit cannot see a wrong adjustment, because the panel is perfectly consistent with
itself. Only the externally-anchored, pre-committed split check caught it — five
corporate actions chosen from the raw feed and written to disk *before* the panel that
would be tested existed.

Two further defects surfaced from the same work:

- **Universe drift.** The arena universe was "every name ever top-200 anywhere in the
  panel". Extending history redefined that silently: 116 names (20.0%) entered on
  turnover they had in 2013 and never regained, and among pre-2020 names the ones
  yfinance can verify skew toward survivors — so the extension would have injected
  survivorship into the test window while every gate stayed green. Membership is now
  earned **inside** the window. The restriction removed 19 names from v3's universe;
  **none of the 19 ever ranked top-200 inside the window**, meaning v3's published
  result carried the same defect at 4.1%, just under the threshold that would have
  made it visible.
- **Monthly bar labelling.** `resample("ME")` stamps February 2020 at the 29th — a
  Saturday, a date with no session — so a completed February stayed invisible until 2
  March. The locked acceptance fixture caught it and the runner **refused to
  backtest** at 2/3 against a 70% bar. Fixed to stamp each bin at its last actual
  session. Recorded as `amendment_1` in the pre-registration: the change makes the
  engine one trading day *less* conservative, a direction that can only flatter a
  result, so the circumstances are stated rather than left to be inferred — it was
  made with **no v4 P&L in existence**, because the runner had halted before the
  backtest. The acceptance lock is now **spent** and cannot justify a further change.

## The pre-committed boundary

From the plan, written before any of this ran:

> If this fails and the response is to extend the panel again, the answer was already no.

It failed. The answer is no. The environment does not get extended a third time.

## What is worth keeping

- the curve/location finding (P3), which held twice
- the panel itself: 2012–2025, 6.24M rows, 4,387 symbols, 10 PASS / 0 FAIL, now with
  correct corporate actions across all fourteen years — this is a better asset than the
  strategy it was built to test
- three permanent fixes to the adjustment pipeline that would have corrupted any future
  strategy touching pre-2019 data
- the in-window universe rule, which every future run inherits
