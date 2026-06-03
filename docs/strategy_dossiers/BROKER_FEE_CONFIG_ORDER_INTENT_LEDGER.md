# Broker Fee Config and Order-Intent Ledger

This dossier documents the research-only broker fee configuration and netted order-intent ledger.

## Scope
The ledger transforms historical and shadow research records into order-intent rows and nets same-date/same-symbol buy/sell intents before applying fee assumptions.

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of runtime JSON state, `paper_trades.json`, `master_regime.json`, strategy live logic, or `approved_universe.json`.

## Fee Status
Brokerage, STT, exchange transaction charges, GST, SEBI charges, and stamp duty are `USER_CONFIG_REQUIRED`. Slippage and impact cost are assumption-only placeholders until verified.

## Governance
This audit does not promote any strategy, approve tiny paper, or change router permissions.

## Next Step
Replace assumption-only fee placeholders with verified broker/statutory fee values from an official schedule or contract note.
