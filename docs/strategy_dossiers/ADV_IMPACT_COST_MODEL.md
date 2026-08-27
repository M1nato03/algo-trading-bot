# Market impact: the config was dead, and the gate never needed it

`impact_cost = 0.0` sat in the broker fee config and read as an admission that
every cost-adjusted number was optimistic by an unmeasured amount. Two things
turned out to be true, and they point in opposite directions.

## 1. The wiring was the defect, not the value

The row was read by its own module and by nothing else. Grepping `impact` across
the three arena adapters — `macd_sma200_arena_adapter.py`,
`strategy_adapter_price_action_breakout_52w.py`,
`pool_b_fee_adjusted_canonical_replay.py` — returned **zero hits in all three**.
All three copies of `load_fee_rates()` omitted the key entirely, and
`macd_sma200_arena_adapter.py:620` charged a positionally-hardcoded
`apply_order_costs(rows, 10.0)`, overriding the config's slippage as well.

So changing the number would have changed no result anywhere. **Dead config is
worse than a wrong number, because it looks like a decision.**

Fixed: `impact_bps` added to all three `load_fee_rates()`, charged in both
adapters' cost functions as its own `impact_cost` column, and the hardcoded
slippage replaced by the config value.

## 2. The model, and what it is not

Impact is a function of participation — order notional over average daily value
traded — so a scalar in a config table is the wrong shape for it. The
square-root law is standard:

    impact_bps = K * sqrt(participation_pct),  K set so 1% participation = 10bps

**`K` is an assumption, not a measurement.** No fill data exists in this project
to fit it against, and inventing a calibration would be the failure mode this
codebase keeps hitting. It stays `ASSUMPTION_ONLY`; the sizing table it implies
is written to `reports/turnover_cost/adv_impact_calibration.csv` so the tiers are
auditable rather than asserted.

ADV20 is computed with turnover **shifted one day** — the panel audit's D10
finding was a 60-day turnover feature using same-day volume on 57.6% of bars, and
this is the same trap.

| sizing | participation p50 | p95 | impact p50 | p95 |
|---|---:|---:|---:|---:|
| arena fixed Rs 50k | 0.003% | 0.007% | **0.56 bps** | 0.84 |
| Rs 5L position | 0.031% | 0.070% | 1.76 bps | 2.64 |
| Rs 25L position | 0.154% | 0.349% | 3.93 bps | 5.90 |
| PA52 Rs 119L / 19 slots | 0.370% | 0.838% | **6.08 bps** | 9.15 |

The universe is liquid — median ADV20 **Rs 175 crore**, p05 still Rs 71 crore —
so the whole realistic range is 0.6 to 9 bps. A per-order-book model would be
precision the data does not reward. A symbol with no usable ADV history is
charged the top of the band, not zero: an unmeasurable name is the one most
likely to be expensive, and defaulting to free is how this survived so long.

## 3. The certified numbers were never optimistic because of this

This is the part worth stating plainly, because the expectation written down
before the run was wrong.

`run_arena.py` and `qs_validate.py` **do not read the fee config at all.** They
charge a flat `cost_bps = 50.0` — 25 bps per side. The full modelled cost,
impact included, is:

| | bps per side |
|---|---:|
| STT | 10.00 |
| exchange transaction | 0.31 |
| SEBI + GST | 0.17 |
| stamp duty (buy only) | 1.50 |
| slippage | 10.00 |
| **impact** | **0.84** |
| **buy total** | **22.82** |
| **sell total** | **21.32** |
| **round trip** | **44.14** |

The gate charges **50 bps** round trip against a modelled **44.14** — it is
already conservative by 5.86 bps *including* impact, which is itself 1.68 bps of
the round trip, or 3.4% of what is charged.

**So no certified arena return moves because of this fix, and none of them were
inflated by the missing impact charge.** The plan predicted headline returns
would fall 1-2% at arena sizing; they fell 0%. The prediction was written down in
advance precisely so this could be seen rather than quietly reframed.

Where the fix does bite is the adapter-produced execution cost ledgers, which
now carry an `impact_cost` column instead of an implicit zero, and any future
book sized above arena notional — at PA52's Rs 6L per slot the charge is 6 bps a
side, which a flat 25 bps still covers but not by much.

## 4. A reproducibility defect found by running the canonical runner

Re-running `run_arena.py` produced PA52 at **4/9 with a 102.5L peak**, against
the certified **7/9 at 9.5L**. The cause was not this change — the return was
identical at 344.04%, which is what confirmed the cost path was untouched.

The 19-slot portfolio admission certified on 2026-08-14 **lived outside
`run_arena.py`**. `certify()` never accepted `max_slots`, so the canonical runner
scored every signal the engine emitted, including ones a Rs 10L book could never
fund, and G1 measured peak capital across all of them.

Fixed by adding `admit()` and `default_slots()` to `qs_validate.py` and applying
admission in `run_arena.py` before the gates. `admit()` mirrors
`cash_constrained()`'s loop and is asserted to agree with its `taken` count at
several slot settings, so the two cannot silently drift.

The runner now reproduces the certified board:

| strategy | total | gates | peak | funded / emitted |
|---|---:|---:|---:|---:|
| PA52 52w breakout | 344.0% | 7/9 | 9.5L | 52 / 670 |
| MACD E1/X2 | 247.4% | 8/9 | 9.5L | 469 / 3070 |
| Supertrend ST_10_3/CLOSE | 127.5% | 6/9 | 9.5L | 537 / 6467 |
| Equal-weight PIT (benchmark) | 229.9% | — | 10.0L | — |

**A certified result the canonical runner cannot reproduce is not certified.**
That is what the run ledger exists to catch, and it took running it to see.

## Verification

1. all three `load_fee_rates()` return `impact_bps = 0.84` — **PASS**
2. ADV excludes same-day turnover (0.03% match against an unshifted recompute) — **PASS**
3. every tier's charged impact lands in [0.5, 15] bps — **PASS**
4. impact only adds cost: 0.84 bps/side, 1.68 round trip, was 0.0 — **PASS**
5. all gates re-run, not assumed: PA52 7/9, MACD 8/9, Supertrend 6/9 — **PASS**
6. `px.parquet` unchanged — one distinct SHA-256 across 24 ledger runs
   2026-08-12..2026-08-14, matching the panel on disk — **PASS**

## Still open

- `slippage = 10 bps` remains `ASSUMPTION_ONLY` and is a separate question from
  impact. It is 10 of the 22 bps per side — by far the largest unverified term,
  and a bigger lever than impact ever was.
- `K` cannot be fitted without fill data. If live fills accumulate, that is the
  first thing to calibrate against.
- G8 REALIZED still fails for PA52: the profit is not in closed trades. Impact
  has no bearing on that, and it remains the reason PA52's 344% is not a
  certified result.
