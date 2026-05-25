# Pool A Activation Path Audit

Documentation/audit only. This dossier explains why scanner candidates are not the same thing as active Pool A paper positions.

## Current Finding

Pool A momentum did not activate on 2026-05-25 because:

- `master_regime.json` reported `regime=BEAR` and `is_bull=false`.
- `paper_trader.py` only calls momentum execution when `is_bull` is true.
- The GitHub workflow runs `archive.pool_a_daily_scanner_api.run_daily_scanner()`, which writes `archive/pool_a_daily_trade_sheet.json`.
- The GitHub workflow does not run `paper_trader.py`, the mutating paper executor.

## Operational Distinction

- Scanner output means `SCANNER_CANDIDATES_ONLY`.
- Executor output means `paper_trades.json` changed.
- Regime BEAR means `REGIME_BLOCKED` for Pool A momentum.
- Current defensive ETF holdings mean `PAPER_PORTFOLIO_UNCHANGED` unless the executor mutates state.

## Safe Next Step

Create a paper-only shadow activation bridge that writes a separate shadow file, such as `paper_shadow_pool_a_trades.json`, without mutating `paper_trades.json`.

Do not manually flip regime. Do not add a mutating GitHub executor step until shadow reporting, backups, and explicit paper-mode environment gates are reviewed.

## Generated Evidence

Run:

```powershell
python research/pool_a_activation_path_audit.py
```

Outputs are written under `reports/pool_a_activation/`.

No live trading, broker calls, production JSON mutation, `paper_trades.json` mutation, `master_regime.json` mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
