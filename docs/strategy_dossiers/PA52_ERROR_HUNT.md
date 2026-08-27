# PA52: the errors are real, and none of them point upward

The ask was to look for an error or configuration that, once fixed, **raises**
returns — on the precedent that a real bug had just been found and had cost
returns. Four errors were found and the slot-allocation lever was tested
properly. Every one of them moves the number **down**, and the last finding is
that the number was never really a strategy result at all.

The work is separated deliberately: **error hunting** (something is wrong
whichever way it moves the result) from **configuration search** (legitimate only
against an out-of-sample split and an honest config count). Blending the two is
how backtests get fooled.

## 1. The hard stop ignores intraday breaches — worth 197 points

`pa52_engine.py:91` triggers on `Close <= entry − 2*ATR`. A bar that trades
through the stop and closes back above it does not exit; a real stop order would
have been filled.

| variant | total | gates | trades |
|---|---:|---:|---:|
| **baseline (today's engine)** | **344.0%** | 6/9 | 52 |
| **stop fills on the LOW** | **147.4%** | 4/9 | 53 |
| ATR from the filled bar | 349.3% | 6/9 | 49 |
| both corrections | 155.9% | 4/9 | 53 |

**The certified headline is optimistic by 196.6 points** — more than half of it —
purely because stops that were hit intraday were never executed. This is not a
modelling preference. A stop order that the market traded through gets filled.

Calibrating `entry_atr` to the filled bar instead of the signal bar is roughly
neutral (+5.3 points) and can be left alone.

## 2. Two documented-but-harmless items, confirmed not changed

**`volume_avg20` is unshifted.** The "volume ≥ 2× average" test includes the
signal bar in its own average, which algebraically makes the real threshold
**2.11× the trailing 19-day mean**. Actual triggers median 3.03× that mean, which
is simply spikes overshooting a threshold, not a discrepancy. Everything is known
at the signal bar's close, so this is **not** look-ahead — the code and the prose
disagree and the code is what runs. Documented, not changed.

**`WARMUP_BARS = 472` is a series-length gate,** `if len(df) < WARMUP_BARS`, not a
rolling warmup. It excludes **34 of 463** universe symbols outright (recent
listings, median 271 bars) rather than delaying them. The binding warmup for a
signal is the rolling windows — the 252-bar high and 200-bar SMA. One caveat
worth recording: eligibility is decided from **full-sample** length, so whether a
symbol is tradeable in 2021 depends on bars it accumulates through 2025. That is
a minor look-ahead in universe construction, and it mostly cannot bite because a
2021 signal needs 252 bars of pre-2021 history regardless.

## 3. The slot lever is empty

The book funds ~52 of ~670 signals, and `admit` took them in **arrival order**.
Arrival order is not a choice — it is the absence of one, made 618 times. So
`qs_validate.admit` gained an optional `rank_key` (default `None` preserves
arrival order exactly; the certified 52 trades / 344.0% still reproduce), and
same-day candidates were ranked by volume ratio, ATR-normalised extension above
the 52-week high, distance above SMA200, and ATR share of price — **all known at
the signal bar**, because ranking on anything else would be look-ahead in the
costume of a selection rule.

Every ranking did **worse** than arrival order (185–224% against 344.0%). But the
control is the finding:

> **Random same-day selection: p10 187.2%, median 204.3%, p90 343.9%.
> Arrival order sits at the 90th percentile of that spread.**

The certified 344.0% is near the lucky end of a distribution that is 157 points
wide and is driven purely by which same-day candidate happened to be taken first.
That is not a property of the strategy. It is the draw.

## 4. Why there was no out-of-sample period at all

| year | signals | funded |
|---|---:|---:|
| 2021 | 208 | **37** |
| 2022 | 75 | 8 |
| 2023 | 209 | 6 |
| 2024 | 135 | 1 |
| 2025 | 43 | **0** |

The book funds 37 trades in 2021 and then stops. Slots never free, because
`progress` latches and positions never exit, so **2025 takes zero of its 43
signals**.

**PA52 is not a five-year strategy. It is a 2021 stock-picking event held
forever.** There is no later period in which it makes decisions, which is why the
out-of-sample split came back empty — there was nothing out of sample to measure.

## 5. Giving it an exit creates an out-of-sample period, and it is flat

With `max_hold = 252` the slots free and the book keeps trading (204 trades, 1018
fundable signals). Now 2024-01 → 2025-12 can be measured:

| ranking | full window | **out of sample** |
|---|---:|---:|
| arrival order | 171.2% | **−0.8%** |
| vol_ratio | 190.6% | −2.0% |
| ext_atr | 202.6% | +1.1% |
| dist_sma200 | 197.7% | +0.4% |
| atr_pct (prefer calm) | 149.1% | +2.2% |
| atr_pct (prefer volatile) | 203.1% | −0.8% |
| **RANDOM control** | — | **median +1.0%, p90 +5.2%** |

Two rankings beat the random *median*. Both sit **below the random p90**, so
neither is distinguishable from luck. And the number that matters is the column
itself: **out of sample, every configuration returns approximately zero** — the
best is +2.2% over two years, against an equal-weight benchmark that returned
229.9% over the full window.

The full-window 149–203% is in-sample performance from 2021-2023.

## What this answers

There is no configuration that honestly raises PA52's returns, and the search for
one surfaced why: **the 344.0% is not a return the strategy earned.** It is

- **unrealised** — G8 is −16.0% from closed trades, with 16 positions still open
  at the last bar,
- **optimistic by 196.6 points** from stops that were hit intraday and never
  executed,
- **a 2021 event**, with zero trades taken in 2025, and
- **at the 90th percentile of same-day selection luck**, in a spread 157 points
  wide.

Correcting any one of these lowers it. Correcting the stop alone takes it to
147.4%, well under the 229.9% equal-weight benchmark, before the exit problem is
even addressed.

**Recommendation: stop treating PA52 as the arena's best strategy.** The right
comparison for everything is the equal-weight book, and PA52 does not clear it
once its stops are executed and its profits have to be banked. MACD is the only
arena member at 8/9 and the only one nearly uncorrelated with the benchmark
(0.16) — that is where the attention belongs.

`pa52_engine.py` was deliberately **not** modified; every measurement runs through
a replica asserted against it (1059 raw trades, 344.0%, 52 admitted). Changing
the engine would invalidate every prior ledger certification and should be a
separate, deliberate step taken on this evidence.

## Provenance

`E:/Python/quant_panel/pa52_error_hunt.py` ·
`E:/Python/quant_panel/pa52_admission_ranking.py` ·
`reports/strategy_arena/pa52_error_hunt.csv` ·
`reports/strategy_arena/pa52_admission_ranking.csv` · `run_ledger.jsonl`.
`px.parquet` untouched.
