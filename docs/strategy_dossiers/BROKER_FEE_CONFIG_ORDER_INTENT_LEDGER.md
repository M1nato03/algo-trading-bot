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
Zerodha/Kite equity-delivery brokerage, STT, exchange transaction charges, GST, SEBI charges, stamp duty, and DP charges are sourced from the official Zerodha charges page. Slippage and impact cost remain assumption-only placeholders.

## Governance
This audit does not promote any strategy, approve tiny paper, or change router permissions.

## Next Step
Recompute Pool B canonical 2026-05-29 cost-adjusted replay with the verified Zerodha delivery fee model plus configurable slippage.
