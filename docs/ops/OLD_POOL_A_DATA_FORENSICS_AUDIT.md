# Old Pool A Data Forensics Audit

This file is updated by the PIT loader to document the current status of point-in-time universe reconstruction.

## Scope
- Research-only PIT membership extraction
- Old Pool A coverage audit
- Source-provenance tracking

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of `approved_universe.json`, `paper_trades.json`, `master_regime.json`, or live strategy logic.

## Current Rule
Lineage or delisted evidence may help explain a symbol, but it does **not** count as true PIT membership coverage.
