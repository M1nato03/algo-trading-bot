# Full System Last 6-Month Research Backtest

Research-only report. No live trading, order placement, broker/execution calls, production JSON mutation, `paper_trades.json`, `dip_buyer_trades.json`, `master_regime.json`, or `approved_universe.json` mutation was performed.

## Executive Answer
The governed router did not reduce drawdown versus raw Old Pool A and did not reduce drawdown versus NIFTY in this six-month window. It did behave sensibly from a governance perspective because it stayed research-only, kept Pool B as WATCH, and kept HMM as annotation/shadow only.

## Window
- Start date: `2025-10-30`
- End date/latest common full-system date: `2026-04-30`
- Freshness status: `STALE`
- Data-integrity status: `FAIL`
- Promotable: `False`

## Summary
| variant | total_return_pct | max_drawdown_pct | number_of_trades | turnover | avg_old_pool_a_weight_pct | avg_pool_b_weight_pct | avg_defensive_sleeve_weight_pct | promotable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NIFTY_ONLY | -7.27 | -15.18 | 0 |  | 0.0 |  |  | False |
| OLD_POOL_A_RAW_REFERENCE | -0.23 | -7.13 | 40 | 19.7367 | 100.0 |  |  | False |
| FULL_SYSTEM_CURRENT_GOVERNED | 4.37 | -20.92 | 58 | 7.9768 | 33.5 | 6.67 | 48.7 | False |
| FULL_SYSTEM_DEFENSIVE_ONLY | 19.07 | -20.8 | 0 |  |  |  | 100.0 | False |
| FULL_SYSTEM_POOL_B_ONLY_WATCH_REFERENCE | 5.59 | -4.56 | 18 | 0.4106 |  | 100.0 |  | False |
| FULL_SYSTEM_LOW_VOL_ONLY_REFERENCE | -4.68 | -18.84 | 0 |  |  |  |  | False |
| OLD_POOL_A_20PCT_HAIRCUT | -0.16 | -5.74 | 40 | 19.7367 | 100.0 |  |  | False |
| OLD_POOL_A_25PCT_HAIRCUT | -0.14 | -5.39 | 40 | 19.7367 | 100.0 |  |  | False |
| FULL_SYSTEM_V0_8_SIMPLE_CORE_HMM_SHADOW_REFERENCE | 7.36 | -20.82 | 0 |  |  |  |  | False |
| FULL_SYSTEM_V0_8_CORE_PLUS_LOWVOL_HMM_SHADOW_REFERENCE | 7.74 | -20.82 | 0 |  |  |  |  | False |

## Direct Comparison
- Full system return: `4.37%`
- NIFTY return: `-7.27%`
- Raw Old Pool A return: `-0.23%`
- Full system max DD: `-20.92%`
- NIFTY max DD: `-15.18%`
- Raw Old Pool A max DD: `-7.13%`

## Component Contribution
| variant | component | average_weight_pct | standalone_return_pct | cumulative_contribution_pct | positive_contribution_days | negative_contribution_days | data_quality |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FULL_SYSTEM_CURRENT_GOVERNED | OLD_POOL_A | 33.5 | -0.23 | 0.32 | 30 | 31 | APPROX_WEIGHTED_COMPONENT_DAILY_RETURN |
| FULL_SYSTEM_CURRENT_GOVERNED | POOL_B | 6.67 | 5.59 | -0.0 | 21 | 18 | APPROX_WEIGHTED_COMPONENT_DAILY_RETURN |
| FULL_SYSTEM_CURRENT_GOVERNED | LOW_VOL | 11.14 | -4.68 | 1.38 | 3 | 3 | APPROX_WEIGHTED_COMPONENT_DAILY_RETURN |
| FULL_SYSTEM_CURRENT_GOVERNED | DEFENSIVE_SLEEVE | 48.7 | 19.07 | -0.27 | 69 | 52 | APPROX_WEIGHTED_COMPONENT_DAILY_RETURN |

## Governance Notes
- Benchmark policy: `BENCHMARK_GOVERNANCE_2026_06_03`
- Old Pool A: `PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`
- Pool B: `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`
- HMM: `SHADOW_ONLY / HARD_GATE_BLOCKED`
- HMM role used for current governed variant: annotation only; hard gate disabled.
- Pool B role: WATCH/capped inside v0.4 router reference, not ACTIVE.

## Interpretation
The governed router did **not** behave better on drawdown in this recent window. It behaved sensibly on governance: Pool B stayed WATCH, HMM stayed shadow/annotation only, and stale/integrity failures blocked promotion. Return improved versus NIFTY and raw Old Pool A, but the defensive-heavy state mix still carried a larger drawdown than both references. Since freshness and data-integrity labels are not clean, this is a research diagnostic, not a promotion result.

Generated: 2026-08-16T16:12:37
