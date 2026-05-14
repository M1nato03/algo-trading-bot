# Universe Expansion & Sector Coverage Review Design

**Created:** 2026-05-14
**Status:** Phase 1 — Design Only
**Author:** Jenil (IITRAM) — Quant Sniper Algo Trading

> [!WARNING]
> This is a design document only. No production trading logic, Pool A/B execution, or JSON state is modified by this document.

---

## 1. Purpose

The goal of this review is to **improve opportunity coverage while preserving data quality and capital safety**.

The current universe was designed during an earlier phase of the system when the primary focus was NIFTY 100 / NIFTY 200 large-cap names with positive 12-month momentum. That design was correct for the MVP stage. However, the Indian market has structurally shifted — new sectors (defence, railways, EMS, data centres, EV supply chain) have become investable at institutional quality, and important demerged or renamed companies have entered the mid/large cap space.

The problem is **not that the current universe is wrong — it's that it may be systematically blind** to valid, liquid, fundamentally sound names due to outdated hardcoded assumptions.

**This document defines:**
- What is wrong with the current universe approach
- A 4-tier classification system for safe expansion
- The checks each symbol must pass
- Sector/theme tags to support Pool B sector-level activation
- Output artifacts for the audit script
- A phased rollout plan with safety guardrails

---

## 2. Current Universe Risks

### 2.1 What We Currently Have

| Component | Current State |
|-----------|--------------|
| `approved_universe.json` | 78 symbols, manually curated list, mixed `.NS`/`.BO` suffixes |
| `universe.py` | 43 bare symbols, generated 2026-03-19 by momentum filter |
| `dynamic_universe.py` | NIFTY 100 base list, 3-filter pipeline (liquidity → traded value → 12M momentum) |
| `universe_sync.py` | Syncs between approved list and dynamic output |
| `fundamental_scorecard_v2.py` | Uses `approved_universe.json` as primary input |
| `corporate_action_data_guard.py` | Uses `fundamental_scorecard_v2.csv` which depends on above |

### 2.2 Identified Risks

**R1 — Hardcoded NIFTY 100 Base (`dynamic_universe.py`)**
The `NIFTY_100_BASE` list is hardcoded and was last reviewed in early 2026. It does not include post-2024 listings, demergers, or newly large-cap names from emerging sectors. Symbols like `JIOFIN`, `HYUNDAI`, `LODHA`, `WAAREEENER`, `PREMIERENE` appear in `approved_universe.json` but are absent from `NIFTY_100_BASE`.

**R2 — Momentum Filter Excludes Structural Dip Opportunities**
`dynamic_universe.py` Filter 3 requires a positive 12-month return. This means a fundamentally sound stock in a cyclical or sector dip (e.g., IT in 2022, Pharma in 2021) is automatically excluded from the dynamic universe even though it is exactly the kind of name Pool B should buy.

**R3 — Manual Exclusion List is Stale**
`MANUAL_EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR']` — some of these have stabilised businesses and may warrant re-evaluation. More importantly, the exclusion logic has no expiry or review mechanism.

**R4 — Missing Thematic Sectors**
The current universe has no coverage for:
- Defence (HAL is present but MTAR, GRSE, CDSL, BDL, COCHINSHIP are absent)
- Railways (RVNL, IRFC, RAILTEL absent or not systematically tracked)
- EMS / Electronics Manufacturing (KAYNES, SYRMA, AVALON, PG ELECTROPLAST missing)
- Semiconductor-adjacent (MOSCHIP, RASHI absent)
- Renewable Energy (GREENKO private; SJVN, CESC, TORNTPOWER missing)
- Data Centre / Infra (NXTDIGITAL, STL absent)
- EV Supply Chain (OLECTRA, MINDA INDUSTRIES, SONA BLW absent)
- Capital Goods / Industrial expansion (BHEL partially present; THERMAX, SIEMENS, ABB missing from scorecard)

**R5 — Symbol Changes & Demergers Not Tracked**
No automated mechanism detects when a universe symbol changes its NSE ticker (e.g., demerger creates new listings, reverse mergers change the name). The Corporate Action Guard addresses this partially but only for currently tracked symbols — it cannot add new demerged tickers it doesn't know about.

**R6 — Liquidity Threshold is Fixed at ₹5 Cr/day**
The ₹5 Cr average daily traded value threshold (`avg_daily_value > 50000000`) was set for general safety. For Tier B/C thematic names, this may need to be tunable per tier. Conversely, for Pool B, even ₹5 Cr may be too low for safe execution.

**R7 — No Data History Constraint**
The universe has no minimum history requirement. A company listed 6 months ago can theoretically enter if it passes liquidity and momentum filters — but 6 months of data is insufficient for reliable SMA200 calculation, Pool B dip detection, or backtesting.

**R8 — No Sector/Theme Tags**
`approved_universe.json` is a flat list of symbols with no sector, theme, or industry metadata. This prevents sector-level activation in Pool B and makes it impossible to audit sector concentration risk.

---

## 3. Files / Components to Audit

| File / Component | Audit Focus |
|-----------------|-------------|
| `approved_universe.json` | Symbol count, missing thematic names, symbol stability, exchange suffix consistency |
| `universe.py` | Stale momentum snapshot, missing Tier B/C candidates |
| `dynamic_universe.py` | NIFTY_100_BASE completeness, filter logic (momentum filter bias), exclusion list staleness |
| `universe_sync.py` | How approved and dynamic lists are reconciled; any override logic |
| `filtered_universe.json` | What filters produced this; when last generated |
| `pending_universe.json` | What is waiting for approval; review process |
| `fundamental_scorecard_v2.py` | Universe input assumptions; does it accept Tier B/C symbols |
| `pool_b_scanner.py` | Hardcoded universe references; any sector filter gaps |
| `research/corporate_action_data_guard.py` | Does it correctly handle newly added symbols with short history |
| Market-cap filters | Where are market-cap thresholds defined; are they tunable per tier |
| Liquidity filters | ₹5 Cr threshold location and tier-awareness |
| Sector/theme tags | Currently absent — need to add |
| NIFTY 200 assumptions | Any hardcoded "NIFTY 200 only" assumptions across research scripts |

---

## 4. Universe Tier System

All symbols in the expanded universe are classified into one of four tiers. Tier determines which research pipelines, paper-trading pools, and production strategies a symbol is eligible for.

### Tier A — Core Universe (Full Eligibility)
- Large-cap, highly liquid NSE-listed stocks
- Minimum 3 years of clean price history
- Average daily traded value > ₹50 Cr
- Corporate Action Guard: `DATA_OK`
- Fundamental Scorecard: Grade A, B, or C
- Eligible for: Pool A, Pool B, Breakout, Research, Paper, Production

### Tier B — Emerging / Mid-Cap (Conditional Eligibility)
- Mid-cap or structurally growing names (e.g., defence PSUs, EMS leaders, strong NBFCs)
- Minimum 2 years of clean price history
- Average daily traded value > ₹15 Cr
- Corporate Action Guard: `DATA_OK` or `CORPORATE_ACTION_RECENT` (resolved)
- Fundamental Scorecard: Grade A, B, C, or D with explicit justification
- Eligible for: Breakout Research, Pool B Research, Shadow Tracking, Paper Trading (not yet Production)

### Tier C — Thematic Watchlist (Research Only)
- Recently listed (< 2 years), demerged, or thematically important names
- Average daily traded value > ₹5 Cr
- History may be short (< 2 years) — explicitly flagged
- Corporate Action Guard: any state, must be documented
- Fundamental Scorecard: optional at this stage
- Eligible for: Research shadow tracking, data collection, manual chart review only
- NOT eligible for: Pool A, Pool B, Paper Execution

### Tier D — Excluded / Unsafe
- Failed data integrity checks (BAD_OHLC, BLOCK_NEW_ENTRIES)
- Unresolved corporate actions that distort price history
- Very low liquidity (< ₹5 Cr average traded value)
- Less than 6 months of history
- Delisted, suspended, or under regulatory action
- NOT eligible for any execution or research signal generation

> [!IMPORTANT]
> Tier assignment is **not permanent**. A Tier C symbol that accumulates 2 years of clean history and passes liquidity checks automatically becomes a candidate for Tier B promotion. A Tier A symbol that fails the Corporate Action Guard drops to Tier B/D until resolved.

---

## 5. Inclusion Checks

Every candidate symbol must be evaluated against the following checklist before being assigned a tier:

| Check | Tier A Threshold | Tier B Threshold | Tier C Threshold |
|-------|-----------------|-----------------|-----------------|
| Market Cap | > ₹20,000 Cr | > ₹5,000 Cr | > ₹1,000 Cr |
| Avg Daily Volume (shares) | > 5,00,000 | > 50,000 | > 10,000 |
| Avg Daily Traded Value | > ₹50 Cr | > ₹15 Cr | > ₹5 Cr |
| Price History Length | ≥ 3 years | ≥ 2 years | ≥ 6 months |
| OHLC Quality | Zero bad candles | < 5 bad days / year | Documented |
| Corporate Action Guard | DATA_OK | DATA_OK or resolved | Any, documented |
| Symbol Stability | No changes (3Y) | Stable (2Y) | Documented |
| Sector Mapped | Required | Required | Preferred |
| Theme Tag | Optional | Optional | Optional |
| Listing Age | > 3 years | > 2 years | > 6 months |
| Liquidity Risk | LOW | MEDIUM | HIGH (watch only) |
| Fundamental Grade | A/B/C | A/B/C/D | Not required |

---

## 6. Exclusion Reasons

When a symbol is rejected or downgraded, the reason must be logged using one of these standardised codes:

| Code | Description |
|------|-------------|
| `market_cap_too_low` | Below tier threshold for market capitalisation |
| `liquidity_too_low` | Average daily traded value below tier threshold |
| `insufficient_history` | Less than minimum required trading history |
| `missing_data` | yfinance returns empty or near-empty OHLC data |
| `bad_ohlc` | High < Low, Close = 0, or duplicate dates detected |
| `unresolved_corporate_action` | Split/bonus/demerger with unverified price adjustment |
| `symbol_changed` | Ticker changed and historical data is discontinuous |
| `newly_listed_watch_only` | < 6 months listing history; Tier C only |
| `sector_unmapped` | Cannot reliably assign sector/industry tag |
| `duplicate_symbol` | Same company listed under multiple tickers in universe |
| `manual_review_required` | Complex situation requiring human judgment |
| `negative_momentum_only` | Passed other checks but failed systematic momentum screen (note: not used for Pool B dip candidates) |
| `low_free_float` | High promoter holding reduces effective liquidity |

---

## 7. Sector / Theme Mapping

Every Tier A and Tier B symbol must carry at least one sector tag and optionally one or more theme tags. This enables Pool B sector-level activation and concentration risk monitoring.

### Primary Sectors (NSE/BSE aligned)
- `banking` — Private banks, PSU banks
- `nbfc` — Non-banking financial companies
- `insurance` — Life, general, health insurers
- `it_services` — IT services, BPO, digital
- `pharma` — Domestic and export pharma
- `auto` — OEMs, 2W, 4W, CVs
- `auto_ancillary` — Auto components, tyres, brakes
- `fmcg` — Consumer staples
- `consumer_discretionary` — Retail, D2C, hospitality
- `cement` — Cement and building materials
- `metals` — Steel, aluminium, copper, non-ferrous
- `oil_gas` — Upstream, downstream, pipelines
- `chemicals` — Speciality, agrochemicals, dyes
- `telecom` — Mobile, enterprise, tower infra
- `real_estate` — Residential, commercial developers
- `healthcare_services` — Hospitals, diagnostics

### Thematic Tags (Indian Market 2024–2030 Growth Themes)
- `defence` — HAL, BEL, BHEL defence, BDL, MTAR, GRSE, COCHINSHIP
- `psu` — Government-majority owned enterprises
- `railways` — IRCTC, IRFC, RVNL, RAILTEL, CONCOR
- `renewable_energy` — Solar, wind, hydro power generation
- `power_infra` — Transmission, distribution, smart grid
- `ems` — Electronics manufacturing services (DIXON, KAYNES, SYRMA)
- `data_centre` — Data hosting, colocation, edge infra
- `ev_supply_chain` — EV OEMs, chargers, battery, motors
- `semiconductors` — Chip design, packaging, testing
- `capital_goods` — Heavy engineering, industrial machinery
- `industrial_expansion` — PLI beneficiaries, factory automation
- `exchange_platform` — NSE, BSE, MCX, CDSL, CAMS
- `consumer_premium` — Luxury goods, premium retail
- `commodities_cyclicals` — Metals, energy, mining plays

---

## 8. Connection to Pool B Sector-Level Activation

The Universe Tier System is a prerequisite for reliable Pool B sector-level activation (as designed in `POOL_B_SECTOR_ACTIVATION_DESIGN.md`). Sector activation cannot function correctly if the universe has insufficient coverage per sector.

**Minimum viable sector activation requires:**
- At least 5 Tier A or Tier B symbols mapped to the sector
- Each symbol must pass all 5 gates simultaneously:

```
Gate 1: Corporate Action Guard state = DATA_OK or verified CORPORATE_ACTION_RECENT
Gate 2: Liquidity Guard = avg traded value above Tier A/B threshold
Gate 3: Fundamental Scorecard v2 = Grade A/B/C (not D or DATA_INSUFFICIENT)
Gate 4: Valuation Context = not GROWTH_EXPECTATION_EXTREME
Gate 5: Sector Breadth/Regime Check = SECTOR_DIP_ACTIVE or SECTOR_WATCH state
Gate 6: Volatility State = not UNSTABLE_CRASH
```

**Current gaps that block sector activation:**
- Defence sector: only `BEL` and partial `HAL` tracked — need minimum 5 symbols
- Railways sector: only `IRCTC` tracked — need `IRFC`, `RVNL`, `RAILTEL`, `CONCOR`
- EMS sector: only `DIXON` tracked — need `KAYNES`, `AMBER`, etc.
- Renewable Energy: `SUZLON`, `WAAREEENER`, `NTPC` partially tracked — incomplete
- Capital Goods: `LT` tracked but `SIEMENS`, `ABB`, `THERMAX`, `BHEL` absent from scorecard

Until these gaps are filled with Tier A/B symbols passing the guard checks, Pool B sector activation for these themes **cannot be safely enabled**.

---

## 9. Output Artifacts

### Future Research Script
**`research/universe_coverage_audit.py`**

Command support:
```
python research/universe_coverage_audit.py --max-symbols 300
python research/universe_coverage_audit.py --tier-filter B
python research/universe_coverage_audit.py --theme defence
```

**Output folder:** `reports/universe_audit/`

| File | Description |
|------|-------------|
| `universe_coverage_report.md` | Summary: tier counts, missing themes, sector gaps, top candidates |
| `universe_coverage_snapshot.csv` | All evaluated symbols with full check results |
| `universe_candidates_to_review.csv` | New symbols that passed basic checks and are proposed for Tier B/C |
| `excluded_symbols.csv` | Symbols evaluated but excluded with standardised reason codes |
| `sector_theme_coverage.csv` | Sector/theme → symbol count and tier breakdown |

### `universe_coverage_snapshot.csv` Required Columns

| Column | Description |
|--------|-------------|
| `symbol` | Bare symbol (no exchange suffix) |
| `ticker` | Full yfinance ticker (e.g., DIXON.NS) |
| `company_name` | Full company name from yfinance |
| `sector` | Primary sector tag |
| `industry` | Industry sub-tag |
| `theme` | Comma-separated thematic tags |
| `market_cap` | Latest market cap in ₹ Crore |
| `avg_volume` | 1-year average daily volume (shares) |
| `avg_traded_value_cr` | 1-year average daily traded value (₹ Crore) |
| `data_history_years` | Years of available clean OHLC history |
| `listing_age_years` | Years since NSE listing date |
| `corporate_action_guard_state` | From `corporate_action_data_guard_snapshot.csv` |
| `ohlc_quality` | PASS / WARN / FAIL |
| `fundamental_grade` | From `fundamental_scorecard_v2.csv` if available |
| `valuation_classification` | From `valuation_reverse_dcf_snapshot.csv` if available |
| `suggested_tier` | A / B / C / D |
| `exclusion_reason` | Standardised code if excluded |
| `manual_review_status` | PENDING / REVIEWED / APPROVED / REJECTED |
| `notes` | Free-text notes for manual review |

---

## 10. Safety Rules

> [!CAUTION]
> These rules are non-negotiable. No exception without a documented rationale in SYSTEM_AUDIT.md.

1. **No automatic full eligibility.** Symbols cannot self-promote from Tier C to Tier A without manual review and documented approval.
2. **New/demerged/renamed stocks start as Tier C** regardless of market cap, until 2 years of clean post-action history is verified.
3. **Low liquidity cannot enter Pool B.** A symbol with < ₹15 Cr average daily traded value cannot be used for Pool B execution, even in paper mode.
4. **Unresolved corporate action = block new entries.** The Corporate Action Guard state must be `DATA_OK` before any Pool B or Breakout execution, even in research mode.
5. **Thematic excitement cannot override data quality.** A trending sector name with bad OHLC, short history, or unresolved data issues stays in Tier D regardless of narrative.
6. **No live trading change without explicit approval.** Universe changes must be documented in SYSTEM_AUDIT.md before any production trading change.
7. **Sector activation requires minimum 5 symbols.** Pool B sector-level activation cannot fire for any sector with fewer than 5 Tier A/B symbols mapped and verified.
8. **yfinance symbols must be verified.** New symbols added to the universe must be manually verified against NSE's official symbol list before being trusted for backtesting or live research.

---

## 11. Phased Rollout

| Phase | Task | Status |
|-------|------|--------|
| **Phase 1** | Design document (`UNIVERSE_EXPANSION_REVIEW_DESIGN.md`) | ✅ **COMPLETE** |
| **Phase 2** | Implement `research/universe_coverage_audit.py` — scan proposed expanded universe against all inclusion checks | 🔲 **NEXT** |
| **Phase 3** | Manual review of `universe_candidates_to_review.csv` — human approval of Tier B/C candidates | 🔲 **PLANNED** |
| **Phase 4** | Integrate approved Tier B/C symbols into `fundamental_scorecard_v2.py` and `corporate_action_data_guard.py` as research-only universe | 🔲 **PLANNED** |
| **Phase 5** | Shadow paper-only testing of Tier B/C signals — observe without execution | 🔲 **PLANNED** |
| **Phase 6** | Promote validated Tier B symbols to full paper trading eligibility | 🔲 **FUTURE** |
| **Phase 7** | After sustained evidence, consider Tier B → Tier A promotion for production | 🔲 **FUTURE** |

---

## 12. What NOT To Do

- ❌ Do not blindly add every trending sector name from news headlines
- ❌ Do not remove the ₹5 Cr liquidity filter without a tier-specific replacement
- ❌ Do not bypass the Corporate Action Guard for any new symbol
- ❌ Do not allow newly identified symbols into live/paper trading directly — Tier C is research-only first
- ❌ Do not assume yfinance symbols are always correct or consistent (e.g., `FSNCRECA` vs `NYKAA`, BSE-only symbols)
- ❌ Do not use the momentum filter (positive 12M return) as a reason to exclude Pool B dip candidates — this is an inverse bias
- ❌ Do not add symbols that have had symbol changes in the last 12 months without verifying data continuity
- ❌ Do not modify `approved_universe.json` directly without updating `SYSTEM_AUDIT.md`

---

## 13. Next Coding Task

**Recommended:** Create `research/universe_coverage_audit.py`

This script should:
1. Load a proposed expanded candidate list (from NIFTY 500 or a curated theme list)
2. For each candidate: download 3 years of data, compute all inclusion checks
3. Cross-reference with `corporate_action_data_guard_snapshot.csv`
4. Cross-reference with `fundamental_scorecard_v2.csv` if available
5. Assign a `suggested_tier` based on the tier eligibility rules
6. Generate all 5 output artifacts in `reports/universe_audit/`
7. Support `--max-symbols`, `--tier-filter`, and `--theme` CLI arguments
8. Be strictly non-mutating — does not write to `approved_universe.json`

**Also update these documents after Phase 2:**
- `FEATURE_ROADMAP.md` — add Universe Expansion as a tracked feature
- `SYSTEM_AUDIT.md` — note that universe review is in progress
- `MULTI_MODEL_ARCHITECTURE.md` — update universe dependency section
- `POOL_B_SECTOR_ACTIVATION_DESIGN.md` — link to this document as the prerequisite for sector activation

---

## 14. Known Candidates for Tier B/C Review

The following names are explicitly absent from the current universe but may qualify for Tier B or C pending audit:

### Defence Theme
`HAL`, `GRSE`, `COCHINSHIP`, `MTAR`, `BDL`, `ASTRAZEN` (defence electronics)

### Railways Theme
`IRFC`, `RVNL`, `RAILTEL`, `CONCOR`, `TITAGARH`

### EMS / Electronics Manufacturing
`KAYNES`, `SYRMA`, `AMBER`, `PG ELECTROPLAST`, `AVALON`

### Renewable Energy / Power
`SJVN`, `CESC`, `TORNTPOWER`, `JSWENERGY`, `GREENPANEL`

### Capital Goods / Industrial
`SIEMENS`, `ABB`, `THERMAX`, `CUMMINSIND`, `BHEL`

### EV Supply Chain
`OLECTRA`, `SONACOMS`, `MINDAIND`, `SUPRAJIT`

### Data Centre / Platform
`NXTDIGITAL`, `CDSL`, `CAMS`

### Exchange / Financial Platform
`BSE` (already present), `CDSL` (missing), `MCX` (present), `CAMS` (missing)

> [!NOTE]
> This list is for audit purposes only. None of these symbols are approved for trading. All must pass the full inclusion check pipeline before receiving a tier assignment.
