# Benchmark Governance Policy

Date: 2026-06-03  
Policy version: `BENCHMARK_GOVERNANCE_2026_06_03`

## Purpose

This policy prevents research-only modules from being presented as production-ready and prevents raw Old Pool A results from being treated as a clean champion after the survivorship/PIT stress audit.

No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, or `approved_universe.json` mutation is authorized by this document.

## Current Benchmark Status

Old Pool A remains useful, but it is no longer a clean production-grade champion.

Current label:

`PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`

Why:

- PIT evidence is only `PARTIAL_EVIDENCE_FOUND`.
- Survivorship remains a `WATCH_BLOCKER`.
- Symbol-change/delisted evidence remains `BLOCKING`.
- Removing the top 10 contributing symbols drops return from `251.40%` to `82.00%`.
- Randomly removing 30% of symbols still leaves a worst-run return near `99.06%`, so the result is not trash, but stress resilience does not clear PIT evidence.
- The break-even haircut versus NIFTY return is about `23.08%`.

Pool B label:

`WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`

Pool B remains `RESEARCH_ONLY_NOT_PROMOTABLE` until freshness, PIT universe evidence, survivorship, corporate-action safety, close-execution realism, and the `B_RECOVERY_TREND` versus `A_BASELINE` default-variant issue are all resolved.

## Required Benchmark Set

Every future HMM, v0.7, v0.8, router, or challenger report must compare against:

1. NIFTY benchmark.
2. Raw Old Pool A historical reference.
3. Old Pool A with survivorship haircut.
4. Old Pool A top-winner-removal stress interpretation.

The default haircut range is `20-25%` until better PIT and symbol-lineage evidence exists.

The conservative default single haircut reference is `25%`.

## How To Use Old Pool A

Raw Old Pool A can be used as:

- Historical reference.
- Provisional benchmark.
- Challenger comparison anchor.
- Evidence that old momentum logic had real historical signal.

Raw Old Pool A must not be used as:

- A clean champion label.
- A production-ready strategy.
- A router substrate without caveats.
- Proof that current-universe-derived backtests are safe.

## Promotion Rule

No strategy, sleeve, router, dashboard label, or report may be marked production-ready, ACTIVE, approved, or promotable while the central data-integrity checklist says:

- `FAIL`
- `UNKNOWN`
- `promotable = false`
- `RESEARCH_ONLY_NOT_PROMOTABLE`

Stress resilience alone cannot clear PIT, survivorship, symbol-change, corporate-action, or close-execution blockers.

## Required Report Metadata

Future reports should include:

```json
{
  "benchmark_policy_version": "BENCHMARK_GOVERNANCE_2026_06_03",
  "old_pool_a_status": "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS",
  "old_pool_a_haircut_reference": "REQUIRED_20-25%_UNTIL_PIT_EVIDENCE_CLEARS",
  "nifty_reference": "REQUIRED",
  "data_integrity_promotable": false
}
```

## Dashboard Rule

Dashboard views must visibly distinguish:

- Actual paper holdings.
- Runtime pool accounting.
- Shadow orders.
- Diagnostic-only scanner sheets.
- Research-only strategy outputs.
- Stale data.
- Data-integrity FAIL/UNKNOWN/WARN.
- Provisional benchmark versus production-ready strategy.

Diagnostic-only Pool A trade sheets must never show actionable buy orders.

## Next Required Evidence

The exact next data task is to build or source date-by-date historical universe membership and symbol-change/delisted mapping evidence for Old Pool A, then rerun:

- Old Pool A survivorship/PIT stress audit.
- Central data-integrity promotion checklist.
- Dashboard source-of-truth audit.
