# Pool A Shadow Activation Bridge

Documentation for the research-only shadow bridge that records hypothetical Pool A activation without changing real paper portfolio state.

## Purpose

The Pool A scanner can generate candidates while runtime Pool A execution is blocked by `master_regime.json`. The bridge writes a separate shadow state so those candidates can be tracked without mutating `paper_trades.json`.

## Safety Boundary

- Reads `archive/pool_a_daily_trade_sheet.json`.
- Reads `master_regime.json`.
- Reads `paper_trades.json`.
- Writes `paper_shadow_pool_a_trades.json`.
- Writes reports under `reports/pool_a_activation/`.
- Does not import `paper_trader.py`.
- Does not call broker or `execution_router`.
- Does not modify `paper_trades.json`, `master_regime.json`, Pool A/Pool B execution logic, or `approved_universe.json`.

## Recommended Use

Run after the Pool A scanner:

```powershell
python research/pool_a_shadow_activation_bridge.py
```

Use the resulting shadow files for dashboard/research labels, not for execution.

## Next Step

Add dashboard labels that clearly distinguish scanner candidates, shadow positions, executor state, and actual paper holdings.
