# Research Universe Candidate Policy

## 1. Purpose
The purpose of this policy is to define the management and usage of the `config/research_universe_candidates.csv` file. This file serves as a staging area for assets that are being researched, observed in paper trading, or held on a watchlist, ensuring they remain isolated from production trading systems.

## 2. Distinction from Production Universe
- **`approved_universe.json`**: This is the authoritative source for live and production-ready assets. Any symbol in this file is eligible for automated trade execution (subject to strategy filters).
- **`research_universe_candidates.csv`**: This is a non-production repository for observation. Assets in this file **CANNOT** be traded by production bots.

## 3. Safety Rules
- **Live Trading Prohibition**: This file must **NEVER** be used as an input for live broker routing or order placement.
- **No Implicit Approval**: Presence in this file does **NOT** imply production approval. It only implies eligibility for research observation.
- **Flag Integrity**: The `approved_for_live` and `approved_for_production` flags for all rows in this file **MUST** remain `NO`.

## 4. Allowed Use Cases
- **Research Scripts**: Backtesting new strategies on emerging themes.
- **Paper-Only Observation**: Monitoring how candidates perform in real-time "shadow" sessions.
- **Dashboard Display**: Visualizing the pipeline of potential candidates in the `dashboard_v2.py`.
- **Manual Review**: Providing a structured list for periodic committee review.

## 5. Forbidden Use Cases
- **Live Broker Routing**: Passing these symbols to `execution_router.py` for live orders.
- **Pool B Production Buy Logic**: Inclusion in the automated Mean Reversion buy scanner.
- **Automatic Modification**: Scripts must not automatically move assets from this file to `approved_universe.json`.

## 6. Promotion Path
To maintain institutional-grade safety, assets must follow this lifecycle:
1. **Research Candidate**: Identified by `universe_shortlist_builder.py`.
2. **Paper Observation**: Logged in `research_universe_candidates.csv` with `PAPER_OBSERVATION` status.
3. **Final Review**: Manual chart and fundamental check as per the Promotion Review Template.
4. **Production Approval**: Manual update to `approved_universe.json` performed in a separate, dedicated commit.
