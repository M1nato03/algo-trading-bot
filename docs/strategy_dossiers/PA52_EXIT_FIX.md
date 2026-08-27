# PA52's headline was the bug

The certified PA52 book returns 344.0% at 7/9 gates. Two of the nine it fails say
the number is not real:

```
G6 STABILITY  1/5 positive years  2021:-9% 2022:-5% 2023:-2% 2024:-1% 2025:+362%
G8 REALIZED   -16.0% from closed trades (16 still open at the final bar)
```

Closed trades **lose money**. Four of five years lose money on closed trades.
Essentially the whole 344% is unrealised marks on 16 positions the exit rules
never closed — the same defect that made the original +1004% meaningless. The
cash-constrained fix shrank the number without curing it.

## The cause, in three lines of engine

```python
if c > entry_price + entry_atr:
    progress = True                       # permanent
elif bars_held >= 30 and not progress:
    reason = "Time_Stop_No_Progress"
```

Once `progress` latches, the time stop is disabled **forever** and the only
remaining exit is a hard stop at `entry − 2*ATR`. A winner that runs up 300% and
rolls over does not exit until it has given the whole gain back plus two ATR — or
it never exits and is force-closed at the final bar.

There is no trailing stop, no profit target, and no time limit for winners. The
edge was never a signal. It was the absence of an exit.

## What was tested

Two exits added, both binding **only after `progress`**, so entries and
losing-trade behaviour are untouched: a trailing stop from the high-water mark
(2/3/4 × ATR) and a hard hold limit (252/504 bars). 12 configs, charged to the
deflated Sharpe gate.

**Success was defined before running, and it is not a higher return.** A smaller
but *realised* number is the win. A variant that lifts the headline while leaving
the profit unrealised has fixed nothing.

The replica is asserted to reproduce `pa52_engine` exactly before any variant is
trusted — 1059 raw trades, baseline 344.0% / 52 admitted / 16 open. A first
attempt shifted `volume_avg20` and produced 372.4% / 48, which is precisely the
near-miss trap the engine's own docstring warns about.

## Result

| exit | total | gates | G8 realized |
|---|---:|---:|---|
| **none (today's engine)** | **344.0%** | 6/9 | **False (−16.0%)** |
| max_hold 252 | 171.2% | **7/9** | **True (+162.3%)** |
| trail 4×ATR | 118.0% | 7/9 | True |
| trail 3×ATR | 73.3% | 5/9 | True |
| trail 2×ATR | 47.8% | 5/9 | True |

**11 of 12 variants flip G8 positive.** The best is `max_hold = 252` — one year:

| gate | before | after |
|---|---|---|
| G6 stability | **1/5** positive years | **4/5** |
| G8 realized | **−16.0%** | **+162.3%** |
| G1 executable | pass | pass (204 trades, peak 9.5L) |
| G3 concentration | pass | pass (133.6% without top-3) |
| G4 bootstrap | pass | pass (P(≤0)=0.002) |
| G7 vs random entry | pass | pass (98.1st pctile) |

The strategy becomes coherent: it banks what it earns, and it earns in four years
out of five instead of one.

## And then it fails the gate that matters

```
G9 VS BENCHMARK  171.2% vs 229.9% equal-weight
```

**PA52 with a working exit does not beat buying the universe equally weighted.**
The 344% that beat the benchmark was the unrealised marks. Take those away and
the strategy underperforms a passive equal-weight book by 58 points.

G5 also fails, at DSR 0.902 against a 0.95 bar, and part of that is this run
paying for 12 searched configs. That charge is correct — the grid *was* searched.
Choosing `max_hold = 252` a priori would be a defensible prior (one year is not a
tuned number), but it was not chosen a priori here, and claiming the lower config
count would be exactly the fudge G5 exists to prevent.

## What follows

**Adopt the exit anyway.** A book whose profit sits in positions its own rules
never close is not a strategy, whatever the headline says. 171.2% realised is
worth more than 344.0% unrealised because only one of them is a number you could
have had.

**And stop treating PA52 as the arena's best.** On the certified board it leads at
344.0%; with a working exit it sits below the passive benchmark. The right
comparison for anything is the equal-weight book, and PA52 does not clear it once
its profits have to be banked.

MACD is now the only arena member at 8/9, and it is also the only one nearly
uncorrelated with the benchmark (0.16) — see `arena_correlation_matrix.csv`. That
is where attention should go.

## Provenance

`E:/Python/quant_panel/pa52_exit_experiment.py` ·
`reports/strategy_arena/pa52_exit_experiment.csv` · `run_ledger.jsonl`.
`px.parquet` untouched. The engine itself is **not** modified — this measures what
an exit would do; changing `pa52_engine.py` would invalidate every prior
certification in the ledger and should be a separate, deliberate step.
