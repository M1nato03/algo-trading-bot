# Low-Vol PIT Sector Membership — Rebuild

Generated 2026-08-14 by `research/low_vol_pit_sector_blocker_update.py`.

## Verdict

- `PIT_sector_membership` -> **REDUCED_TO_WARN** (PIT_SECTOR_MEMBERSHIP_PARTIAL_DOCUMENTED)
- Coverage **49/64 rebalance dates = 77%**, proven from **2022-03-31**
- Strict bar is 85% (`build_pit_universe.py`), so this does NOT clear the blocker.

## What was wrong before

Every sector source in the repo is a change-event stream; none states who the
members ARE at a date. Rolling `IndexInclExcl.xlsx` forward is provably wrong:

| Index | forward-rolled | actual | missing |
|---|---:|---:|---|
| Nifty Bank | 8 | ~12 | HDFCBANK, ICICIBANK, SBIN |
| Nifty Auto | 4 | ~15 | — |

Those three banks were founding members, so no inclusion event exists for them.
The dossier's "4 sources, 0 found" was the right verdict from the wrong
diagnosis: a kind-of-data problem, not a coverage problem.

## Method

1. **Anchor** — today's roster per index from NSE Indices (`fetch_sector_index_constituents.py`), 21 of 22 retrieved, ISIN complete.
2. **Deltas** — 235 dated inclusion/exclusion events parsed from 12 press releases (`parse_sector_index_press_releases.py`); inclusions 117 vs exclusions 118, the near-balance expected of replacements.
3. **Backward roll** — un-apply each delta walking back from the anchor.
4. **Symbol renames** — resolved through `nse_symbol_changes.csv`; 10 events remapped (ADANITRANS->ADANIENSOL, SUVENPHAR->COHANCE and similar). Without this the set operations never reconcile and member counts drift.

## Self-checks

- **Newest segment equals the anchor: 21/21 indices, exactly.**
- **Member count stability: 17/21 indices constant** through every replacement. NSE sector indices are fixed-size, so drift means a symbol did not reconcile.
- The 4 that drift are marked, not smoothed: segments carry `SIZE_DRIFT_ON_BALANCED_REVIEW` and drop to `MEDIUM_OFFICIAL_DERIVED` confidence. One is a genuine resize (Consumer Durables 15->13, +1/-3).

## Coverage and what is missing

- Proven rows 1,997 · placeholder 412
- Uncovered: 15 rebalance dates before 2022-03-31
- The gap needs the Sep-2020, Sep-2021 and Mar-2022 **sectoral** reviews. A recovery sweep retrieved `ind_prs10032021.pdf`, but it is the **strategy**-index review for that date (Alpha 50, High Beta 50, Low Volatility 50) — not sectoral, so it adds no events. Recorded rather than counted.

## Blocker ledger

| blocker | status | evidence | promotion_impact |
|---|---|---|---|
| PIT_sector_membership | REDUCED_TO_WARN | low_vol_pit_sector_membership.csv · 1997 proven rows · 49/64 rebalance dates (77%) from 2022-03-31 | Below the 85% strict bar; usable for research from 2022-03-31 onward, documented warning before that. |
| current_universe_sector_bias | CLEARED | membership is anchored on NSE's published rosters and rolled backward through dated reviews, not a current-day snapshot | Static-map bias removed for the covered window. |
| constituent_survivorship_risk | WATCH_BLOCKER | delisted constituents inherit the panel's coverage; not separately evidenced for sector membership | Unchanged. |
| corporate_action_data_guard | WATCH_BLOCKER | symbol renames resolved via nse_symbol_changes.csv (10 events remapped); mergers/amalgamations not covered — 4 indices carry SIZE_DRIFT_ON_BALANCED_REVIEW | Unchanged. |

## Scope

Clearing this alone does **not** promote `V0_8_CORE_PLUS_LOWVOL_5`. Four other
blockers remain: `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`, `WARN_STALE`,
`HMM_HARD_GATE_BLOCKED`, `POOL_B_GLOBAL_WATCH_STATUS`.

## No-Production-Mutation Disclaimer

Research only. No live trading was enabled, no orders placed, no broker or
execution code called, and no production state mutated. `px.parquet` is
untouched — this is a side table, so the panel SHA and every existing
`run_ledger.jsonl` entry stay valid.

## Exact Next Task

`WIRE_LOW_VOL_SECTOR_ROTATION_TO_DATED_MEMBERSHIP` — replace the one-shot
`on="Ticker"` merge in `low_vol_sector_rotation_rebalance_experiment.py::build_features()` with an as-of join on `(Ticker, score_date)`, then rerun
and report old-vs-new side by side.
