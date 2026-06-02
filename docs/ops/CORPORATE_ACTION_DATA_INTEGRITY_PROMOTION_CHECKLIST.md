# Corporate Action Data Integrity Promotion Checklist

This checklist prevents strategy promotion from misleading adjusted OHLCV, split-distorted prices, stale symbols, survivorship-biased universes, and non-point-in-time data.

## Standard Schema

Each module receives `integrity_status`, `promotable`, a `checks` map, and `reason_codes`.

Required check keys: `freshness`, `split_adjustment`, `dividend_handling`, `symbol_change_handling`, `delisted_symbol_handling`, `survivorship_bias`, `point_in_time_safe`, `close_execution_realism`, `cost_slippage_model`, and `universe_reconstruction`.

Required reason codes include `DATA_INTEGRITY_PASS`, `CORPORATE_ACTION_UNKNOWN`, `SPLIT_RISK`, `DIVIDEND_NOT_REPLAYED`, `SYMBOL_CHANGE_RISK`, `DELISTED_SYMBOL_RISK`, `SURVIVORSHIP_BIAS_RISK`, `POINT_IN_TIME_UNSAFE`, `ADJUSTED_OHLCV_ASSUMPTION`, `CLOSE_EXECUTION_NOT_PROVEN`, `COST_MODEL_INCOMPLETE`, `PROMOTION_BLOCKED_DATA_INTEGRITY`, and `RESEARCH_ONLY_NOT_PROMOTABLE`.

## Promotion Blocking Rules

Any WARN, FAIL, or UNKNOWN in a blocking data-integrity check makes the module research-only. Do not convert WARN into PASS without evidence. Do not treat adjusted OHLCV as proof that dividends, splits, symbol changes, and delistings were handled correctly.

## Current Module Statuses
| module | integrity_status | promotable | module_status_label |
| --- | --- | --- | --- |
| Old Pool A Champion | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| C466 Challenger | UNKNOWN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Pool B Recovery | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Defensive Sleeve | UNKNOWN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Low-Vol Sector Rotation | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| HMM Regime Detector | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Full System v0.7 | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Full System v0.8 | FAIL | False | DATA_INTEGRITY_FAIL \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Strategy Health Monitor | WARN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Pre-execution Validator | WARN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Breakout Research Labs | UNKNOWN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Valuation Research Labs | UNKNOWN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |
| Abnormal-Volume/Pattern Research Labs | UNKNOWN | False | DATA_INTEGRITY_WARN \| RESEARCH_ONLY_NOT_PROMOTABLE |

## Native Guard Coverage Gaps
| script | coverage | note |
| --- | --- | --- |
| research/corporate_action_data_guard.py | GUARDED | Research-only corporate-action detector exists. |
| research/data_freshness_guard.py | GUARDED | Reusable freshness schema exists. |
| research/pre_execution_stale_signal_validator.py | GUARDED | Blocks stale/diagnostic scanner candidates; corporate action feed not native. |
| pool_b_scanner.py | CENTRAL_ONLY | Uses yfinance auto_adjust and symbol validation, but no native corporate-action guard before candidates. |
| archive/pool_a_daily_scanner_api.py | CENTRAL_ONLY | Diagnostic fallback and stale-signal validator exist; no native corporate-action promotion guard. |
| research/full_system_historical_replay_v0.py | CENTRAL_ONLY | Large replay reports caveats; consumes external guard outputs rather than native enforcement. |
| research/v0_8_promotion_path_audit.py | CENTRAL_ONLY | Reads freshness/corporate reports; not a detector. |
| research/hmm_current_posture_refresh.py | CENTRAL_ONLY | Regime refresh uses freshness context; not corporate-action aware. |
| research/low_vol_sector_rotation_daily_curve_builder.py | CENTRAL_ONLY | Daily MTM exists but PIT sector/corporate guard remains external. |
| research/breakout_shadow_tracker.py | UNGUARDED | Breakout highs can be corporate-action contaminated without native guard. |
| research/breakout_trade_plan_generator.py | UNGUARDED | Trade plans should block promotion when 52-week highs are integrity-unsafe. |
| research/valuation_reverse_dcf_mvp.py | UNGUARDED | Fundamental valuation lacks point-in-time fundamentals guard. |
| research/price_action_breakout_experiment.py | UNGUARDED | Pattern lab lacks native split/symbol-change guard. |
| advanced_tax_backtest.py | ARCHIVE_ONLY | Legacy root script; do not use for promotion without guard rewrite. |
| bear_dip_buyer.py / bear_dip_buyer_v3.py | ARCHIVE_ONLY | Legacy Pool B experiments; current scanner/replay supersedes them. |

## Known Limitations

- Existing corporate-action guard relies on yfinance metadata/adjusted prices and does not yet cross-check direct NSE/BSE feeds.
- Old Pool A has archived OOS signal evidence, but delisted/symbol-change representation is still not proven.
- Pool B is current-universe-derived and vulnerable to fake split-like dips unless the guard is wired before candidate approval.
- Older breakout, valuation, abnormal-volume, and pattern labs remain central-only or unguarded.

## Safe Verification

```powershell
python -m py_compile research/data_integrity_promotion_checklist.py
python research/data_integrity_promotion_checklist.py
pytest test_data_integrity_promotion_checklist.py -q
git diff --check
```

No live trading, broker calls, production JSON mutation, or `approved_universe.json` edits are permitted.
