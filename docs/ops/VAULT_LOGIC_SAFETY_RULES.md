# Pool B Emergency Vault Logic Safety Rules

## Purpose

The Pool B emergency vault is a protected rescue reserve. It must not be
accidentally consumed by normal entries, tiny symbolic buys, diagnostic outputs,
or report-only research scripts.

## Current Policy

- Emergency vault total: `INR 50,000`.
- Minimum meaningful trade value: `INR 5,000`.
- T1/new entries use standard capital only.
- T1/new entries must never use emergency vault cash.
- T2 and T3 are add-tranches for existing positions only.
- T2 requires an existing T1.
- T3 requires an existing T2.
- T2/T3 may use vault support only if the final executable trade value passes
  the minimum meaningful trade-value rule.
- No tranche may execute if it buys zero shares or creates a trade below
  `INR 5,000`, except that a one-share trade is acceptable when the share price
  itself is above the floor.
- Vault balance must never go negative.
- Missing or malformed `vault_balance` fails closed for vault-funded adds.
- Diagnostic-only or report-only states cannot access Pool B capital.

## What Was Failing

`test_vault_logic.py` had two failures:

- `test_vault_decrements_on_t3_entry`
- `test_vault_recharges_on_profitable_exit`

Both failed with `KeyError: 'TEST.NS'` because the tests called
`_buy_tranche()` directly for a T3 position without passing prevalidated
`std_cash` or `vault_cash`. Current Pool B design requires `_validate_buy()` to
approve and return capital routing before `_buy_tranche()` executes.

## What Was Actually Wrong

There were two issues:

1. The old tests were outdated. They assumed a naked T3 `_buy_tranche()` call
   would allocate vault capital by itself.
2. The implementation also needed a safety hardening: validation checked total
   cash, not standard cash net of the protected vault reserve. That could allow
   normal T1/T2 standard entries to accidentally consume the logical vault
   reserve when standard cash was insufficient.

## Fix Summary

- Tests now seed valid existing T1/T2 positions before T3 rescue tests.
- Tests call `_validate_buy()` before `_buy_tranche()` when exercising normal
  validated execution.
- `_buy_tranche()` now has redundant safety guards so private-helper misuse
  cannot bypass vault policy.
- Standard cash availability is now checked as:

```text
standard_cash = cash - vault_balance
```

- Vault balance is parsed safely and malformed/missing values fail closed.

## Safe Verification

Run focused tests only:

```bash
python test_vault_logic.py -v
```

Or, if pytest is available:

```bash
pytest test_vault_logic.py -vv
```

Do not run `pool_b_scanner.py` for this verification. The unit test disables
router/notifier/history side effects and mutates only an in-memory mock
portfolio.

## Safety Confirmation

This vault test repair does not enable live trading, place orders, call broker
APIs, mutate production JSON state, or modify `approved_universe.json`.
