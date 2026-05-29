# Daily Paper Bot CI Report

- Generated: `2026-05-29T12:41:05+00:00`
- Overall status: `WARN`
- Exit code: `0`
- Trading mode: `paper`
- Live trading enabled: `false`
- Execution router: `disabled by CI wrapper monkey patch`

## Stages

| Stage | Status | Critical | Duration | Message |
| --- | --- | --- | ---: | --- |
| Environment and safety gates | `WARN` | False | 0.00s | safety env configured; optional secret(s) missing: TELEGRAM_CHAT_ID |
| Sentiment engine | `PASS` | False | 43.79s | sentiment engine completed |
| State validation | `PASS` | True | 0.01s | state validation passed |
| Pool B scanner | `PASS` | True | 69.93s | Pool B scanner completed |
| Pool A daily scanner | `PASS` | True | 7.74s | Pool A scanner completed |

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

## V0.8 Simple Core Shadow Baseline

| Field | Value |
| --- | --- |
| Allowed action | `SHADOW_ONLY` |
| HMM posture | `UNKNOWN` |
| Old Pool A allocation | `0.0` |
| Defensive allocation | `1.0` |
| Actual paper comparison | `MATCHES_ACTUAL_DEFENSIVE` |
| Reason codes | `SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS|ALLOWED_ACTION_SHADOW_ONLY|NO_PAPER_TRADES_MUTATION|NO_MASTER_REGIME_MUTATION|NO_EXECUTOR_CALL|HMM_POSTURE_UNKNOWN|GOLD_CACHE_ORIGINAL_GOLD_CACHE|DEFENSIVE_BENCHMARK_PRICE_UNKNOWN|POOL_A_MONITOR_SHADOW_ONLY` |

- Decision JSON: `reports/v0_8_simple_core_shadow/v0_8_simple_core_shadow_decision.json`
