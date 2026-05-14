# Corporate Action & Data Integrity Guard Design

## 1. Purpose
The Corporate Action & Data Integrity Guard is a critical safety and data-quality layer designed to prevent false trading signals across the algorithmic trading system. Its primary goal is to protect Pool B (Mean Reversion) and breakout momentum systems from executing anomalous trades triggered by unadjusted historical data, corporate actions (e.g., stock splits, demergers), or transient bad data (e.g., erroneous OHLC candles). This layer acts as a contextual filter, not an execution engine.

## 2. Affected Strategy Components
Bad or unadjusted data can severely distort technical indicators and strategy logic. The following components are particularly vulnerable:
- **SMA200 & SMA50**: Unadjusted splits cause massive artificial "crashes" below the moving average.
- **RSI**: Artificial price gaps create extreme oversold/overbought readings.
- **ATR**: Unadjusted data spikes the True Range, inflating stop-loss distances and volatility metrics.
- **Drawdown calculations**: Falsely indicates a severe stock crash.
- **52-week high/low & Breakout levels**: Contaminates historical reference points, triggering fake breakouts or breakdowns.
- **Stop-loss levels**: Bad ticks can prematurely trigger stop-losses in backtests or live tracking.
- **Pool B Tranche Logic**: A split-driven price drop can falsely trigger T1, T2, and T3 entries simultaneously.
- **Backtest Equity Curves**: Ruins historical simulation integrity.
- **Dashboard MTM (Mark-to-Market)**: Causes wild swings in portfolio valuation if current price and entry price are on different adjustment bases.
- **Sector Breadth Diagnostics**: Skews aggregate sector health metrics.

## 3. Corporate Actions to Detect
The guard must monitor and detect the following corporate actions:
- Stock Split
- Bonus Issue
- Rights Issue
- Demerger
- Symbol Change / Name Change
- Special Dividend (where magnitude significantly affects price)
- Merger / Delisting / Relisting (where relevant to universe constituents)

## 4. Data Integrity Checks
Beyond corporate actions, the guard must perform strict data sanity checks:
- `close = 0` (Invalid price)
- `volume = 0` for an active, liquid stock
- `high < low` (Impossible candle structure)
- Missing OHLC data for recent trading days
- Duplicate dates in the price series
- Missing SMA data (insufficient history)
- Extreme one-day price gap (e.g., > 25% or outside exchange circuit limits, requiring verification)
- Huge unexplained candle (massive wick or body without market justification)
- Adjusted vs. Raw close mismatch (indicating an unapplied adjustment)
- Sudden price collapse without matching broader market or sector weakness
- Insufficient price history after a symbol change or demerger

## 5. Detection Sources
To safely identify these anomalies, the guard will rely on the following sources:
- **yfinance metadata**: `actions`, `splits`, `dividends` data structures.
- **NSE/BSE corporate action data**: (Future enhancement) Direct exchange feeds or standardized CSVs.
- **Exchange announcements**: (Future enhancement) Parsed news/announcements.
- **Price-series anomaly detection**: Statistical checks on standard deviation and gap magnitude.
- **Symbol metadata checks**: Validating ticker stability in the universe list.
- **Manual review list**: A curated override list for known bad data points or ongoing corporate actions.

## 6. Guard States
Each symbol evaluated by the guard will be assigned one of the following states:
- `DATA_OK`: Clean history, no recent corporate actions.
- `DATA_WARNING`: Minor anomalies detected, proceed with caution.
- `CORPORATE_ACTION_RECENT`: A split, bonus, etc., occurred recently; adjustments may still be propagating.
- `ADJUSTMENT_UNVERIFIED`: Large gap detected, unsure if it's a corporate action or a real crash.
- `BAD_OHLC`: Critical data error (e.g., high < low, close = 0).
- `MANUAL_REVIEW_REQUIRED`: Anomaly is too complex for automated resolution; human intervention needed.
- `BLOCK_NEW_ENTRIES`: Hard block on initiating new positions due to severe data contamination.

## 7. Strategy Behavior
When an issue is detected (states other than `DATA_OK` or minor `DATA_WARNING`), the system must default to a safe posture:
- **Do not delete the symbol**: Keep it in the tracking universe to preserve historical context.
- **Do not auto-buy**: Hard block on order generation.
- **Pause new Pool B entries**: Prevent tranche scaling into a fake crash.
- **Allow existing position monitoring**: Continue tracking open positions, but flag the MTM calculation for review.
- **Allow manual review**: Escalate the symbol to the review queue.
- **Log reason clearly**: Ensure the exact trigger for the block is documented.

## 8. Logging Reasons
Clear, standardized logging is required for transparency and debugging:
- `skipped_due_to_corporate_action`
- `skipped_due_to_bad_data`
- `skipped_due_to_unverified_adjusted_price`
- `manual_review_required`
- `blocked_due_to_symbol_change`
- `blocked_due_to_insufficient_post_action_history`

## 9. Output Artifacts
The guard will be implemented as a research script: `research/corporate_action_data_guard.py`.

**Output Folder:** `reports/data_integrity/`

**Generated Files:**
- `corporate_action_data_guard_report.md`: High-level summary of findings.
- `corporate_action_data_guard_snapshot.csv`: Full universe data integrity status.
- `symbol_manual_review_queue.csv`: Symbols requiring human intervention.
- `skipped_symbols.csv`: Symbols excluded from the scan.

**CSV Columns (`corporate_action_data_guard_snapshot.csv`):**
- `ticker`
- `company_name`
- `issue_type`
- `guard_state`
- `latest_close`
- `prev_close`
- `one_day_gap_pct`
- `volume`
- `corporate_action_detected`
- `action_date`
- `adjusted_data_verified`
- `strategy_impact`
- `recommended_action`
- `manual_review_required`
- `notes`

## 10. Integration Plan
The integration follows a phased approach to ensure safety:

| Phase | Description | Status |
|-------|-------------|--------|
| **Phase 1** | Build `research/corporate_action_data_guard.py` — research-only audit script | ✅ **COMPLETE** |
| **Phase 2** | Integrate into `data_quality_agent.py` — schema validation, state sanity checks, BAD_OHLC/BLOCK detection | ✅ **COMPLETE** |
| **Phase 3** | Add read-only dashboard visibility in `dashboard_v2.py` Research Lab tab | ✅ **COMPLETE** |
| **Phase 4** | Add guard as Step 1 of `run_breakout_research_daily.py` pre-flight chain | ✅ **COMPLETE** |
| **Phase 5** | Merge `guard_state` into `breakout_review_agent.py` candidate journal notes | ✅ **COMPLETE** |
| **Phase 6** | Shadow blocking: inject guard states as block reason into `scanner.py` simulations | 🔲 **PLANNED** |
| **Phase 7** | Production gate: after extensive observation, integrate into execution router | 🔲 **FUTURE** |

> [!NOTE]
> Phases 1–5 are fully operational as of 2026-05-14.
> The guard currently runs as Step 1 of the daily research pre-flight chain.
> It does NOT yet affect production Pool A or Pool B execution logic.

## 11. Pool B Specific Rules
To protect the Mean Reversion strategy:
- Block new T1/T2/T3 entries if a corporate action is recent and the price adjustment is unverified.
- Never treat a split-driven or bonus-driven price drop as a valid structural dip.
- Require a minimum number of clean, post-action trading days before re-enabling the symbol for dip buying.
- The Emergency Vault must **not** be deployed on symbols currently under a data guard warning.

## 12. Breakout Specific Rules
To protect the Momentum strategy:
- Do not treat an adjusted 52-week high/low distortion (caused by unadjusted historical data) as a valid breakout.
- Block the symbol if the 52-week high/low calculation is contaminated by a symbol change or corporate action.
- Require clean, continuous price history to validate the integrity of the breakout structure.

## 13. Universe Expansion Dependency
This Data Integrity Guard is a critical prerequisite before any aggressive universe expansion (e.g., moving from NIFTY 200 to NIFTY 500). Newer listings, recently demerged entities, and smaller-cap stocks are statistically more prone to data gaps, symbol changes, and unadjusted corporate actions. The guard must be fully operational to handle this increased noise.

## 14. What Not To Do
Strict boundaries must be maintained to prevent unintended consequences:
- **Do not blindly auto-correct prices**: Data vendors must handle complex historical adjustments; naive multipliers cause secondary errors.
- **Do not assume every gap is bad data**: Genuine market crashes or earnings reactions must be distinguished from splits.
- **Do not permanently exclude good stocks**: Anomalies are often temporary; symbols should graduate back to `DATA_OK` once verified.
- **Do not change live trading behavior without review**: The guard is a reporting and blocking tool first, not an autonomous portfolio modifier.

## 15. Current Status (as of 2026-05-14)
The guard is **fully integrated into the daily research/pre-flight chain**.

**Daily Runner Chain (Step 1 of 9):**
```
research/corporate_action_data_guard.py --max-symbols 200   ← NEW STEP 1
research/breakout_shadow_tracker.py
research/breakout_trade_plan_generator.py
research/fundamental_scorecard_v2.py --max-symbols 200
research/valuation_reverse_dcf_mvp.py --max-symbols 200
research/breakout_shadow_position_tracker.py
research/breakout_review_agent.py
research/market_regime_critic_agent.py
research/data_quality_agent.py                              ← Last (validates all prior output)
```

**Guard State in Review Journal:** Each candidate in `breakout_candidate_journal.csv` now includes `guard_state` and `guard_recommended_action` columns, and the `review_note` field appends a guard annotation.

**Dashboard Visibility:** The Research Lab tab displays guard state counts, the manual review queue, and an ⛔ error banner if any `BLOCK_NEW_ENTRIES` exist.

**Next Planned Action:** Phase 6 — shadow blocking in `scanner.py` (after sufficient observation of guard output).

