# HMM Snapshot Retrain Wrapper

Research-only HMM retrain/refresh wrapper. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- HMM snapshot features built: `True`
- HMM snapshot retrain ran: `True`
- Fresh posture emitted: `True`
- Latest snapshot data date: `2026-06-12`
- Latest HMM posture date: `2026-06-12`
- Latest HMM posture: `RISK_OFF`
- Latest semantic state: `HIGH_VOL_STRESS`
- Old vs new posture agreement: `100.0`%
- Stability status: `WATCH`
- Recommended HMM label: `SHADOW_ADVISOR_ONLY_STABILITY_WATCH`
- HMM blocker status: `HMM_REQUIRES_RETRAIN_WRAPPER_REDUCED_TO_SHADOW_RECERTIFICATION`
- Hard gate allowed: `False`
- Soft scaler allowed: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `RECERTIFY_V0_8_WITH_HMM_SNAPSHOT_RETRAIN`

## Retrain Actions
| action | status | detail |
| --- | --- | --- |
| load_snapshot_nifty | PASS | latest_snapshot_data_date=2026-06-12 |
| build_snapshot_hmm_features | PASS | feature_rows=4396; nan_rows_removed=199 |
| run_hmm_3_train_expanding_retrain | PASS | HMM_RETRAIN_RAN |
| write_research_only_posture | PASS | Outputs restricted to reports/hmm_snapshot_retrain/. |

## Comparison Vs Existing Persisted Posture
- Dates compared: `1305`
- Agreement rate: `100.0`%
- Latest old persisted posture: `RISK_OFF` on `2026-05-15`
- Latest current posture file: `RISK_OFF` on `2026-06-05`
- Latest snapshot retrain posture: `RISK_OFF` on `2026-06-12`

## Stability Audit
| check | status | value | reason |
| --- | --- | --- | --- |
| latest_snapshot_data_date | PASS | 2026-06-12 |  |
| feature_rows | PASS | 4396 | Minimum train window is 756 rows. |
| posture_switch_count | PASS | 202 |  |
| average_regime_duration_days | WATCH | 6.5222 | Short average duration can indicate whipsaw. |
| short_runs_lt5d | WATCH | 134 | Many short runs may indicate regime flipping. |
| max_posture_concentration_pct | PASS | 32.4018 | High concentration may indicate stale or degenerate state mapping. |
| overall_stability_status | WATCH | WATCH | Average posture duration is under 10 trading days. |

## HMM Blocker Interpretation
The wrapper reduces the `HMM_REQUIRES_RETRAIN_WRAPPER` blocker only for shadow research if retrain completed and posture was emitted. It does not promote HMM to a hard gate, does not grant scaler authority, and does not authorize tiny paper or production routing.

## V0.8 Governance Recertification
The follow-up V0.8 governance recertification is recorded in `docs/strategy_dossiers/V0_8_HMM_SNAPSHOT_RETRAIN_RECERTIFICATION.md`.

Final HMM governance label after recertification: `SHADOW_ADVISOR_ONLY_STABILITY_WATCH`. HMM hard gate and soft-scaler authority remain blocked, and V0.8 remains `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`.

## Retrain Error
`None`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T02:58:12
