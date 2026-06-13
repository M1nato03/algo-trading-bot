# Old Pool A PIT Universe Loader

This dossier documents the research-only PIT universe loader in `research/build_pit_universe.py`.

## Scope
The loader inventories external PIT universe files, parses reliable CSV sources, records source provenance, and audits Old Pool A ticker coverage against parsed membership, lineage, and delisting evidence.

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of `approved_universe.json`, `paper_trades.json`, `master_regime.json`, or live strategy logic.

## Current Limitation
If raw PIT sources are missing or unsupported, the loader writes schema-correct empty tables and leaves the PIT blocker unchanged with documentation.

## Promotion Rule
V0.8 Simple Core cannot move beyond restricted shadow baseline on this loader alone unless dated PIT membership/lineage coverage is complete enough to clear the Old Pool A survivorship blocker.
