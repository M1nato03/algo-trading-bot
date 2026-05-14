# Breakout Strategy Research Pipeline (Config 466)
**Last Updated:** 2026-05-13

## Purpose
This pipeline automates a purely research-driven, shadow-tracking workflow for the horizontal price action breakout strategy discovered via robustness testing. It operates completely decoupled from the production trading engine.

**Safety Notes:**
- strictly research-only
- no broker API calls or actual order placement
- no Telegram trade alerts dispatched
- no production JSON state mutation (`paper_trades.json`, `dip_buyer_trades.json`, etc.)

## Strategy Logic: Config 466
- **Breakout Level:** 252-day high (or 52-week high)
- **Volume Expansion:** `Volume > 1.5x 20D Average`
- **Trend Filter:** `Close > SMA50` AND `SMA50 > SMA200`
- **RSI Filter:** None
- **Global Hard Stop:** `Entry Price - 2x ATR(14)`
- **Trailing Stop:** `3x ATR(14)`

## Script Map
All components reside in the `research/` directory:

1. `breakout_robustness_experiment.py`
   - Initial grid-search script (540 configurations) that validated Config 466.
2. `breakout_shadow_tracker.py`
   - Scans the NIFTY 200 universe daily for stocks approaching or breaking out of the 252D high.
3. `breakout_trade_plan_generator.py`
   - Classifies candidates (e.g., `CLEAN_BREAKOUT`, `FAILED_INTRADAY_BREAKOUT`) and assigns actionable trade plans.
4. `fundamental_scorecard_v2.py`
   - Evaluates the fundamental strength of candidates based on current snapshot data (Valuation, Profitability, Growth, Balance Sheet). Generates a blended score using **Sector-Relative (60%)** and Universe-Relative (40%) ranking.
5. `breakout_shadow_position_tracker.py`
   - Acts as the hypothetical ledger. Opens shadow positions strictly gated by both technical trigger confirmation and v2 fundamental recommendation. Fallback to v1 if v2 is missing.
6. `breakout_review_agent.py`
   - Generates qualitative, technical + fundamental analysis for tracking and journaling candidates.
7. `market_regime_critic_agent.py`
   - Independent, diagnostic tool evaluating market breadth, NIFTY trends, and P1 path-dependent volatility diagnostics to provide an objective "critic label" of the current market regime.
   - Emits `volatility_diagnostics.csv` plus summary fields such as `volatility_state`, realized-volatility ratios, ATR percentile, and clustering score.
8. `data_quality_agent.py`
   - Runs final integrity checks and anomaly detection on the newly generated datasets to guarantee workflow health.
9. `run_breakout_research_daily.py`
   - The master daily orchestrator. Runs scripts 2-8 sequentially and compiles a summary report.

## Output Artifacts
Located in `reports/breakout_shadow_tracking/` and `reports/fundamental_scorecard/`:
- `breakout_shadow_today.csv`
- `breakout_trade_plans.csv`
- `fundamental_scorecard_v2_breakout_candidates.csv`
- `sector_metric_summary.csv`
- `breakout_shadow_positions.csv` (Open hypothetical positions)
- `breakout_shadow_position_history.csv` (Closed hypothetical positions)
- `breakout_review_summary.csv` (in reports/breakout_reviews)
- `market_regime_critic_summary.csv` (in reports/market_regime)
- `volatility_diagnostics.csv` (in reports/market_regime)
- `data_quality_summary.csv` (in reports/data_quality)
- `breakout_daily_run_report.md` (Daily compiled summary)

## Market Regime Critic Volatility Diagnostics

The research pipeline now includes P1 path-dependent volatility diagnostics from the Market Regime Critic. The daily run report surfaces:

- `volatility_state`
- `vol20_vol60_ratio`
- `vol_acceleration`
- `atr_percentile_252d`
- `clustering_score`

These diagnostics are research-only context. They do not change production Pool A, Pool B, or regime execution behavior.

## Example: MCX
- **Technical Status:** `FAILED_INTRADAY_BREAKOUT`
- **Action:** `WATCH`
- **Fundamental Score (v2 Blended):** 70.9
- **Fundamental Grade:** B
- **Sector-Relative Score:** 67.7
- **Current Position:** No shadow position opened (awaiting technical trigger confirmation).

## Daily Automation Command
Run this manually or via a cron job strictly after market close:
```bash
python research/run_breakout_research_daily.py
```

## Next Steps
- Forward test shadow trades over 2-4 weeks to validate out-of-sample edge.
- Later: Expose read-only shadow metrics to the Streamlit Dashboard.
- Later: Integrate an AI review/journal agent for automated trade-by-trade qualitative assessment.
