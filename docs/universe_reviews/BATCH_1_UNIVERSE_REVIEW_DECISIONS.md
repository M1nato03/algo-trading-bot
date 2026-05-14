# Batch 1 Universe Review Decisions

## 1. Purpose
This document provides a versioned, Git-tracked summary of the Batch 1 universe review decisions. 
**Important Note:** This document does NOT modify `approved_universe.json` or any production universe eligibility. It serves as a historical record of the manual review process.

## 2. Inputs Used
The following local reports and tools were utilized to generate these decisions:
- `universe_coverage_audit.py`
- `universe_shortlist_builder.py`
- `universe_promotion_review_sheet.py`
- `manual_chart_review_builder.py`
- `reports/universe_audit/manual_review_batch_1_final_decisions.csv`

## 3. Final Proposed Decisions

| Symbol | Proposed Decision | Rationale |
| :--- | :--- | :--- |
| **HAL** | `PAPER_ELIGIBLE_CANDIDATE` | Defence leader, above SMA200, near 52W high, valuation caution, paper first. |
| **NMDC** | `PAPER_ELIGIBLE_CANDIDATE` | Liquid PSU/commodity candidate, valuation support, cyclical risk, paper first. |
| **ZYDUSLIFE** | `APPROVED_CANDIDATE_AFTER_CHART_REVIEW` | Healthcare, Grade B, fairly priced, above SMA200 and near highs, only after final manual chart check. |
| **OFSS** | `PAPER_ELIGIBLE_CANDIDATE` | Strong business, above SMA200, valuation high, paper first. |
| **IGL** | `POOL_B_RESEARCH_CANDIDATE` | Below SMA200 / drawdown structure, not breakout, useful for Pool B mean-reversion research. |
| **IEX** | `RESEARCH_ONLY` | Platform/exchange-style business, special valuation and regulatory risk. |
| **MRF** | `RESEARCH_ONLY` | Fairly priced but high ticket price and account sizing practicality issue. |
| **CONCOR** | `WATCH_ONLY` | Railway/logistics theme, above SMA200 but fundamental/valuation concerns. |

**Note:** These Batch 1 candidates have been copied into `config/research_universe_candidates.csv` for research/paper-only observation as per the [Research Universe Candidate Policy](docs/universe_reviews/RESEARCH_UNIVERSE_CANDIDATE_POLICY.md).

## 4. Decision Buckets

- **Momentum / Paper Candidates**: HAL, NMDC, OFSS
- **Approved Candidate After Chart Review**: ZYDUSLIFE
- **Pool B Research Candidate**: IGL
- **Research Only**: IEX, MRF
- **Watch Only**: CONCOR

## 5. Explicit Safety Note
> [!IMPORTANT]
> - `approved_universe.json` was **not** modified.
> - No production universe eligibility has been changed.
> - These are **proposed decisions only**.
> - Human confirmation is required before any promotion.
> - Any future `approved_universe` changes must be done in a separate commit.

## 6. Next Steps
1. Human chart review for ZYDUSLIFE before any approval.
2. Paper-only observation for HAL, NMDC, OFSS.
3. Pool B research observation for IGL.
4. Keep IEX/MRF research-only.
5. Keep CONCOR watch-only.
