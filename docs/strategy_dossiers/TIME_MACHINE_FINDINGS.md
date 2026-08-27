# The time machine, and what it found

Built to answer one question: the twelve-year board says every strategy loses
badly to holding the universe — **is that real, or is a simple mistake breaking
the whole thing?** It was a fair question. Earlier the same day a single
universe bug had turned 344% into 137%.

**Answer: it is real. No mechanical fault was found in the strategies.** What the
rig did find is a design gap the three of them share, and it is legible in one
screen.

---

## The rig

`time_machine.py` over a per-bar decision trace. For every (symbol, bar) a
strategy evaluated: what it saw, which named conditions held, what it did — and
when it did nothing, **which condition stopped it**.

```
python time_machine.py build   --strategy PA52 --symbols DIXON
python time_machine.py why-not --trace pa52 --symbol INTELLECT --date 2021-03-17
python time_machine.py trade   --trace pa52 --symbol DIXON --n 1
```

### Why it can be believed

The certified engines are never edited here — `pa52_error_hunt.py` says so and
`gtf_arena_run.py` enforces it with a file hash. So the traced versions are
replicas, and replicas are exactly what went wrong earlier this same day: a
"careful" PA52 replica returned 372.4% instead of 344.0% from one unshifted
rolling mean, and a first draft of `arena_engines.py` invented a Supertrend
variant grid with the right count and the wrong parameters.

So the replicas are asserted trade-for-trade against the originals — **with
tracing off and again with tracing on** — across all 12 Supertrend variants, all
15 MACD variants and PA52. 68 tests. The extraction itself was proved by lifting
the original functions out of `run_arena.py`'s source with an AST parse and
comparing every field of every trade.

And the board did not move: **173.4 / 165.9 / 154.5**, benchmark **1019.0%**,
before and after.

> **Superseded 2026-08-16.** That 1019.0% benchmark was wrong — it was screened
> for survivors and silently rebalanced daily. The honest point-in-time
> buy-and-hold comparison is **246.5%**. The three strategy returns are
> unaffected. See [BENCHMARK_DEFECT_AND_ENTRY_EDGE.md](BENCHMARK_DEFECT_AND_ENTRY_EDGE.md),
> which also retires this document's closing recommendation.

### The trace shows what the ARENA did, not what the engine wanted

An engine decides in isolation; the arena then drops entries on bars where the
symbol was not in the point-in-time universe. A first version of the rig ignored
that and cheerfully reported that PA52 "already held INTELLECT for 64 bars" on a
date the arena had rejected outright. It now applies the gates above the engine,
and marks every subsequent bar of a rejected position as a holding that never
existed. Asked the question that exposed this morning's defect:

```
Why did PA52 not buy INTELLECT on 2021-03-17?
  Blocked at UNIVERSE_GATE: the symbol was NOT in the point-in-time
  universe that day, so the arena could not trade it at all.
  First tradeable from 2022-05-13.
```

### It explains; it never scores

Change a rule after seeing what happened next and the resulting curve is
hindsight in a backtest's clothes. Every trace carries an integrity stamp;
`DEBUG_ONLY` traces cannot print a total and `run_ledger.log_run` refuses them.
Verified in both directions. Numbers keep coming from `run_arena` / `qs_validate`.

---

## Finding 1 — they find the winners. They just do not keep them.

The obvious hypothesis was that the strategies miss the big names. They do not.
Of the twelve biggest winners in the universe over 2014-2025, **Supertrend held
six, MACD four, PA52 two**.

Here is what they did with them:

| strategy | symbol | buy & hold | strategy captured | time held |
|---|---|---:|---:|---:|
| Supertrend | ADANIENT | 5,337% | **−43%** | 8% |
| Supertrend | NAVINFLUOR | 11,185% | **−13%** | 1% |
| Supertrend | APLAPOLLO | 13,332% | 14% | 5% |
| Supertrend | SOLARINDS | 6,713% | **−7%** | 1% |
| MACD | ADANIENT | 5,337% | 11% | 13% |
| MACD | SRF | 6,805% | 28% | 18% |
| MACD | BAJFINANCE | 6,184% | 98% | 11% |
| PA52 | ADANIENT | 5,337% | **−14%** | 1% |
| PA52 | BAJFINANCE | 6,184% | **−8%** | 1% |

They hold the best names in the market for **1% to 18% of the window** and take
almost nothing out of them — frequently a loss.

### The clearest case, from the rig

Supertrend traded ADANIENT **47 times** in twelve years while the stock went from
₹41 to ₹2,240. The last nine round trips:

```
2024-05-14 ENTER 3037.55    2024-06-04 EXIT 2941.25   15 bars   −3.6%
2024-07-31 ENTER 3169.40    2024-09-06 EXIT 2975.45   26 bars   −7.5%
2024-09-25 ENTER 3105.10    2024-10-21 EXIT 2937.65   17 bars   −5.9%
2024-11-06 ENTER 3046.25    2024-11-21 EXIT 2183.65    9 bars  −26.5%
2024-12-30 ENTER 2592.35    2025-01-10 EXIT 2374.40    9 bars   −6.1%
2025-03-19 ENTER 2318.65    2025-06-19 EXIT 2420.60   61 bars   +3.5%
2025-06-27 ENTER 2646.30    2025-07-31 EXIT 2430.70   24 bars   −7.2%
2025-08-19 ENTER 2388.40    2025-11-03 EXIT 2467.00   51 bars   +3.3%
2025-11-17 ENTER 2462.00    2025-11-27 EXIT 2255.00    8 bars   −7.5%
```

Seven losses, two small gains, on a stock that returned +5,337%. Every exit is a
trend flip, and every flip is a pullback the stock then recovers from. **This is
the rules working, not failing.**

## Finding 2 — none of the three protects a gain

The same measurement across every trade, comparing the best unrealised gain
during a trade against what it actually exited at:

| strategy | trades | avg peak gain | avg exit | gave back |
|---|---:|---:|---:|---:|
| MACD | 677 | 21.4% | 5.6% | **15.8 pts** |
| Supertrend | 1,271 | 15.9% | 3.1% | **12.8 pts** |
| PA52 | 79 | 81.1% | 39.7% | **41.3 pts** |

All three reach a substantial unrealised gain and hand most of it back before
exiting. **There is no trailing stop, no profit target and no partial exit in any
of them.** Supertrend and MACD exit only when the signal flips, which happens
after the give-back; PA52 has no exit for a winner at all.

## Finding 3 — PA52's opposite pathology, made visible

Where Supertrend sells too early and too often, PA52 never sells at all. From the
rig, its single best position:

```
PA52 · DIXON · trade 1 of 1
  2020-06-03  BUY   close  1076.99
        close 1076.99 > 52w high 1049.80; volume 676,895 >= 2.0x avg 242,518
  2020-06-04  hold  ...                     WARMUP
        … 1377 bars held …
  2025-12-30  hold  close 11767.00  held 1383  P&L +1035.69%  PROGRESS_LATCHED
  2025-12-31  SELL  close 12102.00  held 1383  P&L +1068.02%  FORCE_CLOSE
        window ended with the position open after 1383 bars —
        the exit rules never closed it
```

`PROGRESS_LATCHED` on every held bar is the engine saying its time stop has been
permanently disabled. The position was held **1,383 bars — five and a half
years** — and closed only because the data ran out. That is why PA52's G8 still
fails: of its 79 trades, 21 are `Force_Close` worth **+3,607 points**, while
everything its rules actually closed comes to **−470**.

---

## What this means

**The strategies are not broken. They are trend-followers doing what
trend-followers do**, in a market where the passive alternative compounded at
22.3% for twelve years. Buying the universe equally weighted and never selling
beats all three by 6.6x, and it wins for the same reason they lose: it never
gives a gain back.

The three findings converge on one sentence: **every failure here is an exit
problem, and the benchmark's advantage is that it has no exits.**

That is a design gap, not a fault, and it points somewhere specific — a trailing
stop or partial exit is the one change that addresses all three at once. It is
also exactly the kind of change that must go through `qs_validate` with an honest
`n_configs_tried`, because "add a trailing stop and tune it until the number
improves" is the most natural way to overfit that exists.

> **Retired 2026-08-16, and the caution above is why.** Before building the
> trailing stop, entry quality was measured against date- and symbol-matched
> nulls: Supertrend's entries return 150.4% held to the end against a null of
> 151.1%, and MACD's are *worse* than random. **There is no edge for a better
> exit to protect.** The give-back measured on this page is real; it is the
> give-back of a position that was never better than a coin flip to begin with.
> `qs_validate`'s G7 had been saying the same thing all along — Supertrend sits
> at the 4.3th percentile of random entry timing, MACD at the 3.4th. See
> [BENCHMARK_DEFECT_AND_ENTRY_EDGE.md](BENCHMARK_DEFECT_AND_ENTRY_EDGE.md).

## What was NOT found

No look-ahead in any engine. No mistimed fills. No sign errors. No mechanical
fault of the kind that produced this morning's 344%→137% correction. The
diagnostics that preceded the rig said the entries were sound — MACD's are
marginally better than random at every horizon — and the rig confirms the rest of
the machinery is doing what it says.

**A finding of "no bug" is a real result.** The board's numbers are trustworthy.

## Provenance

`arena_engines.py` · `trace_engines.py` · `decision_trace.py` ·
`time_machine.py` · `test_arena_engines_extraction.py` · `test_trace_engines.py`.
Traces under `E:/Python/quant_panel/traces/`. `px.parquet` untouched; board
reproduced before and after.
