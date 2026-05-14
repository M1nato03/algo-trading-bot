# Daily Review Checklist: Research Pipeline

This checklist provides a structured process for reviewing the output of the daily research pipeline (Breakout Shadow Tracking, Regime Critic, Fundamental Scorecard).

## 1. When to Review
- **After Scheduled Run:** 4:00 PM IST (post-market).
- **Manual Trigger:** Run `python research/run_breakout_research_daily.py`.

## 2. Files to Open
- `reports/data_integrity/corporate_action_data_guard_report.md`
- `reports/data_integrity/symbol_manual_review_queue.csv`
- `reports/breakout_shadow_tracking/breakout_daily_run_report.md`
- `reports/breakout_reviews/breakout_review_today.md`
- `reports/data_quality/data_quality_report.md`
- `reports/market_regime/market_regime_critic_report.md`
- `reports/fundamental_scorecard/fundamental_scorecard_v2_breakout_candidates.csv`
- Dashboard: `Research Lab` tab in `dashboard_v2.py`.

---

## 3. First Check: Corporate Action & Data Integrity Guard
- [ ] **BLOCK_NEW_ENTRIES Count:** Must be 0 for a clean pre-flight. If > 0, note affected symbols.
- [ ] **CORPORATE_ACTION_RECENT:** Review WATCH symbols; verify charts manually.
- [ ] **ADJUSTMENT_UNVERIFIED:** Flag for manual chart review before trusting signals.
- [ ] **BAD_OHLC Count:** Must be 0. If > 0, treat today's output as unreliable.
- [ ] **Manual Review Queue:** Empty is ideal. Act on any populated symbols.
- **Verdict:** If `BAD_OHLC > 0` or `BLOCK_NEW_ENTRIES > 0`, do NOT use those symbols for Pool B entries or breakout plans today.

> [!NOTE]
> The guard is research-only. It does not auto-block Pool A or Pool B execution.
> It informs your manual review only.

---

## 4. Second Check: Data Quality
- [ ] **FAIL Count:** Must be 0.
- [ ] **High Severity Issues:** Must be None.
- [ ] **Skipped Symbols:** Check for sudden spikes.
- [ ] **Stale Files:** Ensure timestamps are current.
- **Verdict:** If `FAIL > 0`, do NOT trust today's output. Investigate source data first.

## 5. Third Check: Market Regime
- [ ] **Alignment:** Compare `stored_regime` vs `critic_regime`.
- [ ] **Agreement:** Note if Full, Partial, or Disagreement.
- [ ] **Confidence:** High, Medium, or Low.
- [ ] **NIFTY vs SMA200:** Check distance %.
- [ ] **Breadth:** % of stocks above SMA50 and SMA200.

## 6. Fourth Check: Volatility State (P1 Zumbach)
- [ ] **volatility_state:** Identify current classification.
- [ ] **vol20_vol60_ratio:** Is short-term vol expanding or contracting?
- [ ] **vol_acceleration:** Is the pace of vol increasing?
- [ ] **ATR Percentile:** Is the range extension extreme?
- [ ] **Clustering Score:** Are moves clumped (High) or random (Low)?

**Interpretation:**
- `NORMAL_WEAKNESS`: Selective watch mode.
- `CALM_PULLBACK`: Normal opportunity review.
- `VOLATILE_SELL_OFF`: Reduce trust in breakouts; high failure risk.
- `UNSTABLE_CRASH`: Avoid entries; protect capital.
- `VOLATILITY_COOLDOWN`: Watch for recovery setups as vol de-escalates.

---

## 7. Fifth Check: Breakout Candidates
- [ ] **Candidate Count:** Total identified.
- [ ] **WATCH:** Names near levels.
- [ ] **READY_IF_TRIGGERED:** Names at trigger points.
- [ ] **Failed Intraday:** Breakouts that moved above but closed below.
- [ ] **Clean Breakouts:** Successful price/volume confirmation.

## 8. Sixth Check: Fundamental Gate
- [ ] **Scorecard Label:** `FUNDAMENTALLY_OK` vs `AVOID_FUNDAMENTAL_RISK`.
- [ ] **Blocked Candidates:** Check if strong technical setups are blocked by fundamental risk.
- [ ] **Data Insufficient:** Flag symbols missing key ratios.

## 9. Seventh Check: Shadow Positions
- [ ] **New Positions:** Check `breakout_shadow_trades.json` for new entries.
- [ ] **Open Count:** Number of active shadow trades.
- [ ] **Closed Today:** Trades that hit Stop Loss, Trailing Stop, or Time Exit.
- [ ] **Duplicates:** Ensure no ticker is double-represented.

---

## 10. Eighth Check: Manual Chart Review
*Limit deep inspection to the highest quality intersections:*
- [ ] `FUNDAMENTALLY_OK` + `WATCH` names.
- [ ] `FUNDAMENTALLY_OK` + `READY_IF_TRIGGERED` names.
- [ ] Names with failed intraday breakouts that may reclaim the level tomorrow.

## 10. Action Rules
- **No Auto-Buy:** Research output is a signal for review, not an order.
- **Fundamental Veto:** Do not override a fundamental block without extreme justification.
- **Data Guard:** No data quality = No trade idea.
- **Manual Paper:** The `run_main_paper_daily.bat` remains manual execution only.

---

## 11. Current Reference Examples
- **MCX:** Failed intraday breakout -> `WATCH`, Fundamentally `OK`.
- **NMDC:** Near breakout -> `WATCH`, Fundamentally `OK`.
- **SAIL/TATASTEEL:** Technically ready but `FUNDAMENTALLY_BLOCKED`.
- **IDEA:** Avoid.

---

## 12. End-of-Day Note Template
```markdown
Date: 
Data Integrity Guard: [CLEAN / WATCH: symbols / BLOCK: symbols]
Data Quality: [PASS/FAIL]
Regime: [REGIME] (Confidence: [CONF])
Volatility State: [STATE]
Top Watch Candidates: 
Blocked Candidates: 
Shadow Positions: 
Manual Notes: 
Next Day Watch: 
```
