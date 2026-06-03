# Daily Paper Bot CI Report

- Generated: `2026-06-03T14:23:34+00:00`
- Overall status: `WARN`
- Exit code: `0`
- Trading mode: `paper`
- Live trading enabled: `false`
- Execution router: `disabled by CI wrapper monkey patch`

## Stages

| Stage | Status | Critical | Duration | Message |
| --- | --- | --- | ---: | --- |
| Environment and safety gates | `WARN` | False | 0.00s | safety env configured; optional secret(s) missing: TELEGRAM_CHAT_ID |
| Sentiment engine | `PASS` | False | 164.86s | sentiment engine completed |
| State validation | `PASS` | True | 0.01s | state validation passed |
| Pool B scanner | `PASS` | True | 68.86s | Pool B scanner completed |
| Pool A daily scanner | `PASS` | True | 5.31s | Pool A scanner completed |
| Pre-execution stale-signal validator | `WARN` | True | 2.22s | pre-execution validator blocked one or more scanner candidates |

## Tracebacks

No Python tracebacks captured.

## Pool A Shadow Monitor

| Field | Value |
| --- | --- |
| Allowed action | `SHADOW_ONLY` |
| Shadow basket return | `nan` |
| Top 5 hit rate | `nan` |
| HMM posture | `nan` |
| Recovery status | `nan` |
| Reason codes | `NO_DAY_3_OR_DAY_5_EVIDENCE|SHADOW_BASKET_NOT_POSITIVE|TOP5_HIT_COUNT_LT_3` |

- Decision JSON: `reports/pool_a_activation/pool_a_shadow_daily_monitor_decision.json`
