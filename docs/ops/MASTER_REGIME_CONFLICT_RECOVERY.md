# Master Regime Conflict Recovery

## Executive Summary

`master_regime.json` had one pre-existing conflict block in the runtime backup copy. The active working-tree file was recovered to valid JSON with no conflict markers.

The chosen canonical state is conservative:

- `regime`: `BEAR`
- `is_bull`: `false`
- `is_bear`: `true`
- `nifty`: `23547.75`
- `sma200`: `24984.13`
- `gap_pct`: `-5.75`
- `timestamp`: `2026-05-31T23:36:29.498270+05:30`

This state keeps Pool A risk-on activation blocked and is safer than choosing any aggressive bull/risk-on interpretation.

## Backup Path

Backups were written under `_runtime_conflict_backup/`.

- `_runtime_conflict_backup/master_regime.json.conflicted`
- `_runtime_conflict_backup/master_regime.json.HEAD`
- `_runtime_conflict_backup/master_regime.json.updated_upstream`
- `_runtime_conflict_backup/master_regime.json.stashed_changes`
- `_runtime_conflict_backup/master_regime_git_stages.txt`

No active Git stage-1/stage-2/stage-3 conflict entries were available at recovery time. `git ls-files -u master_regime.json` returned no rows.

## Conflict Details

One conflict block was present in the backed-up conflicted file:

- `Updated upstream`: `timestamp = 2026-05-31T23:36:29.498270+05:30`
- `Stashed changes`: `timestamp = 2026-05-31T23:23:23.741189+05:30`

All other fields matched:

- `regime = BEAR`
- `is_bull = false`
- `is_bear = true`
- `nifty = 23547.75`
- `sma200 = 24984.13`
- `gap_pct = -5.75`
- `source = live`
- `pending_regime = null`
- `confirmation_count = 9`
- `regime_changed = false`
- `warning = null`

## Resolution Rationale

The newer timestamp from `Updated upstream` was selected because both sides agreed on the actual regime state and risk posture. Choosing the newer timestamp preserves the most recent non-live, paper-safe cached regime without changing trading behavior.

The resolved state remains conservative because it is `BEAR` with `is_bull = false`, meaning Pool A momentum activation remains blocked by current runtime readers.

## Required Reader Keys

The following keys are preserved because they are used by `regime_manager.py`, `state_validator.py`, `scripts/run_daily_paper_bot_ci.py`, dashboard/reporting code, and regime/routing logic:

- `regime`
- `is_bull`
- `is_bear`
- `nifty`
- `sma200`
- `gap_pct`
- `timestamp`
- `source`
- `pending_regime`
- `confirmation_count`
- `regime_changed`
- `warning`

## Validation

Commands run or inspected:

- `python -m json.tool master_regime.json`
- `rg -n "<<<<<<<|=======|>>>>>>>" master_regime.json`
- `git ls-files -u master_regime.json`
- `git diff --check`
- inspected `state_validator.validate_state_before_trading`
- inspected downstream readers of `master_regime.json`

Results:

- JSON parse: `PASS`
- Conflict marker search in active file: `PASS`, no markers found
- Required reader keys: `PASS`, no missing keys
- `git diff --check`: `PASS`; Git emitted only CRLF normalization warnings for unrelated files
- Active Git conflict stages: none available for `master_regime.json`

`validate_state_before_trading('.')` was not run because it writes a timestamped validation report JSON. That would mutate repository files beyond resolving the broken state file.

## Needs Confirmation

No regime value needs confirmation for conflict recovery because both sides agreed on the conservative `BEAR` state. Market freshness should still be handled by the normal regime refresh workflow, not by manual state editing.

## Safety Notes

No live trading was enabled. No orders were placed. No broker or execution router was called. `approved_universe.json` was not modified. Runtime state mutation was limited to keeping `master_regime.json` as valid JSON and creating backup/documentation artifacts.
