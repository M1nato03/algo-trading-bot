# The arena threw away the survivorship-free panel it was built on

The panel was rebuilt in August 2026 specifically to be survivorship-free —
79/81 delisted NSE names present, corporate actions repaired, audit 9/9. The
arena runner then discarded that work in two places, and every certified number
on the board was built on top of it.

Found by adversarial review on 2026-08-15, **verified independently before
anything was changed**, and now fixed.

## The result

| strategy | as certified | corrected | gates |
|---|---:|---:|---|
| PA52 52w breakout | 344.0% | **116.6%** | 7/9 → **3/9** |
| MACD | 247.4% | **77.1%** | 8/9 → **5/9** |
| Supertrend | 127.5% | **64.2%** | 6/9 → **5/9** |
| **Equal-weight PIT benchmark** | 229.9% | **226.2%** | — |

The benchmark barely moves, so the comparison is like-for-like. **Every strategy
now loses heavily to simply buying the universe equally weighted.** Two of them
are worse than random entry: MACD sits at the **7.5th** percentile of random
timing, Supertrend at the **15.7th**.

## Defect 1 — a point-in-time flag used as a symbol list

`px.parquet` carries `in_univ` as a **(date, symbol)** boolean — top-200 by
*lagged* 60-day median turnover, series `EQ` — 284,197 True rows of 3.24M.
`build_panel.py:120-123` states the contract plainly: *"SELECTION happens later
via `in_univ` … so nothing untradeable can be entered, but a position already
held is still marked."*

The runner did this instead:

```python
UNIV = sorted(px.loc[px["in_univ"] & px["verified"], "symbol"].unique())
```

That is the set of symbols **ever** in the universe. Each one's entire history
was then fed to the engines with no per-bar mask, so a stock could be bought on a
date when it was nowhere near the top 200.

**28 of PA52's 52 admitted trades entered on a bar where `in_univ` was False.**
INTELLECT was bought 2021-03-17 and first qualified **2022-05-13** — fourteen
months later. Those names were in the tradeable set *because we know they later
became liquid*. That is incubation bias, and it is worth more than half the
headline: enforcing the mask per bar takes 984 signals to 380 and 344.0% to
136.8% on its own.

**Fixed** by keeping every bar in the data (so indicators stay continuous and
held positions are still marked) while rejecting *entries* on bars outside the
universe, in `win()` — the one function every strategy funnels through.

## Defect 2 — `verified` used as a universe gate, restoring survivorship

`verified` means the corporate-action ratio came from the yfinance reference
rather than the heuristic fallback. It is a **data-quality** flag. Gating the
tradeable universe on it turns it into a *"still listed today"* filter, because
Yahoo drops delisted NSE tickers.

Of the **727** symbols whose data ends before 2025-12, exactly **2** were
`verified`. So the gate discarded 725 delisted companies from a panel built at
length to keep them.

**Checked before removing it**, because the heuristic adjustment could have been
the weaker one and the 2026-08-12 corruption was exactly split-as-crash damage:

| cohort | symbols | residual −45..−55% days | per symbol |
|---|---:|---:|---:|
| verified | 544 | 4 | **0.01** |
| unverified | 3,276 | 35 | **0.01** |

Identical rates. The heuristic adjustment is as sound as the referenced one, so
dropping the gate restores survivorship-freedom without reintroducing corruption.
Delisted names now reachable: **46**, against 2 before.

## Defect 3 — the "market index" was noise

`VOL_TOP25_SKIP` skips entries when index volatility is in its top quartile. The
series it measured was a turnover-weighted average of **price levels**, across a
membership set whose weights are redrawn daily. Its `pct_change` is weight
rotation between ₹50 and ₹5,000 stocks, not market movement:

| | old series | proper return index |
|---|---:|---:|
| daily σ | **12.70%** | 1.12% |
| days beyond ±10% | **506** | **0** |
| correlation with real market returns | **0.032** | — |

It was a random number generator, and it moved the headline **72 points**. The
same series fed MACD's regime filter. **Fixed** by compounding an equal-weight
return index.

## Defect 4 — an equity breakout strategy holding gold

The adapter excludes ETFs and bond funds
(`strategy_adapter_price_action_breakout_52w.py:357-359`); the runner did not.
**GOLDBEES was in PA52's admitted book.** NSE ETFs carry series `EQ`, so the
`in_univ` series test does not catch them and the exclusion has to be explicit.
Restored. On its own this is worth about −1.4 points; it matters for what the
strategy *is*, not for the number.

## Verification

- **0 of 1,366** admitted entries across all three strategies now violate the
  point-in-time universe, and no ETFs remain.
- The corrected run reproduces exactly on a second execution.
- Universe is now **505** point-in-time names against 463 ever-members — *larger*,
  because dropping `verified` restored delisted companies.
- A stale-file trap was found during verification and fixed: trade files are
  named after the winning variant, so when a sweep picks a different variant the
  previous run's file survives and reads as current. Two such files showed 545
  "violations" that had already been fixed. `run_arena.py` now clears the
  directory each run.

## Still open

**`apply_vol_skip` is applied to PA52 and to nothing else**, in a runner whose
docstring promises *"every strategy gets the same panel, the same universe, … the
same gates."* It is also an undeclared search dimension: PA52 certifies with
`n_configs=1` while carrying a selected overlay, where Supertrend and MACD
honestly declare 12 and 15. Either apply it to all three or to none, and count it.

**G8 keys off `exit_date`, not `exit_reason`** (`qs_validate.py:294-296`). It
infers "still open" from the exit date matching the book's last date, when
`exit_reason == "Force_Close"` is sitting right there. Latent while the panel
truncates every symbol at 2025-12-31 — but now that 46 delisted names are
reachable, a force-close on a name that died early will be counted as *realized*.
This should be fixed before the next certification round.

**Costs are charged at 2× in `head()` and `daily_equity`** — full `cost_bps` per
leg where `cash_constrained` charges `cost_bps/2` per leg. G2/G4/G5 therefore
score a 100bps round trip against a headline computed at 50bps.

## What this means

The arena's job was to make thirteen incomparable headline returns comparable.
It did that, and the answer it now gives is that **none of the three certified
strategies beats buying the universe equally weighted** — and the previous
answer, that PA52 led at 344%, was an artifact of letting strategies trade
stocks on days those stocks were not in the universe.

No number on the board should be quoted from before 2026-08-15.

## Provenance

`E:/Python/quant_panel/run_arena.py` (universe block, `win()`, index
construction, trade-dir cleanup) · `reports/run_ledger.jsonl` · panel
`px.parquet` untouched, SHA-256 unchanged.
