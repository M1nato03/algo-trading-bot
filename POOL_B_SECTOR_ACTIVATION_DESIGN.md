# Pool B Sector-Level Activation Design

## 1. Problem
Currently, the Pool B (Mean Reversion / Dip Buyer) strategy is heavily dependent on the whole-market regime (e.g., `BEAR` state). This whole-market dependency creates two primary issues:
- **Missed Opportunities:** It can miss deep, sector-specific drawdowns (e.g., a localized crash in IT or Pharma) if the broader market (NIFTY 50) remains healthy or neutral.
- **Over-exposure Risk:** When the whole market goes into a bearish state, it can indiscriminately activate buying across all weak sectors, potentially catching falling knives if a specific sector is fundamentally deteriorating.

## 2. Desired Behavior
We want to enhance Pool B so that it can activate on a *per-sector* basis.
Pool B should be allowed to activate for a specific sector when:
- The broad market regime is `BULL` or `NEUTRAL`, but the specific sector is deeply oversold.
- Sector breadth is significantly weak.
- The sector index/proxy (or a broad majority of its constituent stocks) is trading below its SMA200.
- The sector's path-dependent volatility state is acceptable (not an unstable crash).
- The selected stocks within the sector pass the `Fundamental Scorecard v2` quality gates.

## 3. Sector Activation States
We define the following specific states for sector-level analysis:
- `SECTOR_NORMAL`: Breadth and price action are typical. No Pool B activation.
- `SECTOR_WATCH`: Weakening breadth. Monitor for potential entry setups.
- `SECTOR_DIP_ACTIVE`: Deeply oversold, volatility is cooling or normal. Pool B T1 (Tranche 1) entries allowed for fundamentally sound stocks.
- `SECTOR_CRASH_BLOCKED`: Severe breakdown with high volatility clustering. Block all new entries to prevent catching falling knives.
- `SECTOR_RECOVERY`: Reclaiming key moving averages after a dip. Monitor for T2/T3 or standard breakout setups.

## 4. Sector Metrics
To determine the activation state, the following metrics must be computed per sector:
- **% below SMA50:** Percentage of sector stocks trading below their 50-day SMA.
- **% below SMA200:** Percentage of sector stocks trading below their 200-day SMA.
- **Median Distance from SMA200:** The sector median % distance from the 200-day SMA.
- **Median RSI:** The sector median 14-day RSI.
- **Median 20D Return:** Short-term momentum proxy for the sector.
- **Volatility State:** Derived from Zumbach path-dependent diagnostics applied to the sector proxy.
- **Drawdown from 52W High:** Sector-level drawdown.
- **Fundamental Quality Count:** Number of `FUNDAMENTALLY_OK` candidates available in the sector.

## 5. Volatility / Risk Filter
Applying the P1 (Zumbach) path-dependent volatility diagnostics at the sector level dictates execution aggression:
- **CALM_PULLBACK:** Allow standard T1 accumulation.
- **NORMAL_WEAKNESS:** Allow selective T1 accumulation with strict fundamental gating.
- **VOLATILE_SELL_OFF:** Watch-only mode, or reduce T1 sizing significantly.
- **UNSTABLE_CRASH:** Block all new T1 entries. Allow review only when transitioning to a recovery phase.
- **VOLATILITY_COOLDOWN:** Possible staged activation as panic subsides.

## 6. Fundamental Gate
Sector weakness often stems from fundamental degradation. Integration with `Fundamental Scorecard v2` is mandatory:
- `FUNDAMENTALLY_OK`: Fully allowed for Pool B T1 activation.
- `WATCH_WITH_CAUTION`: Lower priority; requires deeper discount or smaller sizing.
- `AVOID_FUNDAMENTAL_RISK`: Strictly blocked from Pool B entries.
- `DATA_INSUFFICIENT`: Blocked or flagged for manual review only.

## 7. Pool B Rules Integration
Sector activation must interact safely with existing Pool B mechanics:
- **T1/T2/T3 Tranches:** Sector activation primarily unlocks T1. T2 and T3 remain dependent on individual stock price drops relative to T1 entry.
- **Emergency Vault:** Sector activation does *not* automatically unlock the Emergency Vault. Vault usage remains strictly tied to whole-market crash dynamics.
- **Max Slots:** Sector-activated trades compete for the same global Pool B slot limit (e.g., max 5 open Pool B trades).
- **Minimum Trade Value:** Standard liquidity and turnover rules apply.
- **Ranking Logic:** If multiple sectors activate, rank candidates globally based on the deepest discount to SMA200 combined with the highest fundamental score.

## 8. Safety Limits
To prevent system runaway during rolling sector corrections:
- **Max Sector Exposure:** Cap the number of open Pool B trades belonging to a single sector (e.g., max 2 stocks per sector).
- **Max New Entries Per Day:** Limit daily new sector-driven entries.
- **No Blanket Buying:** Do not buy every weak sector. The sector must show capitulation metrics without crossing into `UNSTABLE_CRASH`.
- **Minimum Sector Size:** Require a minimum number of tracked stocks in a sector to calculate reliable breadth (e.g., skip sectors with < 5 tracked peers).
- **No Vault for T1:** Emergency Vault funds cannot be used for the first T1 entry in a sector activation.
- **Cooldown Period:** Implement a cooldown period if a sector activation results in immediate stop-outs.

## 9. Research Implementation Plan
We will introduce this iteratively through research environments before touching production code.

- **Phase 1: Standalone Research Script**
  Create `research/sector_dip_activation_experiment.py` to calculate metrics and backtest sector-specific drawdowns.
- **Phase 2: Daily Sector Breadth Report**
  Generate `reports/sector_activation/sector_breadth_report.md` as part of the daily pipeline to observe real-world states.
- **Phase 3: Shadow Activation Flags**
  Implement logic in a shadow capacity. Log when a sector *would* have activated Pool B, and track the hypothetical outcomes.
- **Phase 4: Pool B Integration**
  Only after gathering sufficient empirical evidence of edge, formally integrate into `pool_b_scanner.py`.

## 10. Output Examples

### Example 1: IT Sector (Favorable Dip)
- **State:** `SECTOR_DIP_ACTIVE`
- **Metrics:** 72% below SMA200, median RSI 32.
- **Volatility:** `NORMAL_WEAKNESS`
- **Fundamentals:** 5 `FUNDAMENTALLY_OK` candidates.
- **Action:** Allow shadow T1 candidate generation for top-ranked IT stocks.

### Example 2: Metals (Toxic Crash)
- **State:** `SECTOR_CRASH_BLOCKED`
- **Metrics:** High volatility clustering, accelerating downside.
- **Fundamentals:** Many debt-heavy names flagged as `AVOID_FUNDAMENTAL_RISK`.
- **Action:** Blocked. No new Pool B sector entries allowed.

## 11. What NOT to Do
- Do NOT buy every weak sector just because it drops.
- Do NOT override whole-market crash risk (if NIFTY is crashing, do not blindly buy sectors).
- Do NOT use the Emergency Vault casually for sector dips.
- Do NOT implement production changes without verified research evidence from the shadow pipeline.

## 12. Prerequisite: Universe Expansion

> [!IMPORTANT]
> Pool B sector-level activation **cannot be safely enabled** until the universe expansion review is complete.

Sector activation requires a minimum of **5 Tier A or Tier B symbols** mapped to each target sector. The current universe (`approved_universe.json`, 78 symbols) has critical gaps:

| Sector Theme | Current Coverage | Required for Activation |
|-------------|-----------------|------------------------|
| Defence | BEL only | HAL, BDL, MTAR, GRSE, COCHINSHIP |
| Railways | IRCTC only | IRFC, RVNL, RAILTEL, CONCOR |
| EMS / Electronics | DIXON only | KAYNES, AMBER, SYRMA, others |
| Renewable Energy | SUZLON, WAAREEENER, NTPC (partial) | SJVN, JSWENERGY, CESC |
| Capital Goods | LT only | SIEMENS, ABB, THERMAX, BHEL, CUMMINSIND |

**Action required before enabling sector activation:**
1. Complete `UNIVERSE_EXPANSION_REVIEW_DESIGN.md` (✅ done)
2. Build `research/universe_coverage_audit.py` (🔲 next)
3. Complete manual review of Tier B/C candidates (🔲 planned)
4. Assign sector/theme tags to approved Tier A/B symbols (🔲 planned)
5. Only then enable shadow sector breadth monitoring per sector (🔲 planned)

See `UNIVERSE_EXPANSION_REVIEW_DESIGN.md` for the full tier system, inclusion checks, and phased rollout plan.

## 13. Next Coding Task

**Two tasks — in order:**

1. **First:** `research/universe_coverage_audit.py` — builds the Tier A/B/C/D classification for an expanded candidate list and generates sector/theme coverage maps. This is the prerequisite for sector activation.

2. **Second:** `research/sector_breadth_diagnostics.py` — parses the universe by sector, calculates breadth and price metrics (% below SMA200, median RSI) to determine current sector state. Can only run reliably after step 1 provides ≥ 5 symbols per sector.
