# Arena Dashboard Registry Panel

## Verdict

`dashboard_v2.py` now contains a dedicated `Strategy Arena Registry` tab. The
panel is read-only and displays the completed Arena Candidate Registry Expansion
without changing any strategy, account, scanner, router, executor, or runtime
state.

## Data sources

The panel reads these generated research reports:

- `arena_candidate_registry_expanded.csv`
- `arena_candidate_family_taxonomy.csv`
- `arena_candidate_readiness_matrix.csv`
- `arena_candidate_adapter_backlog.csv`
- `arena_candidate_governance_blockers.csv`
- `arena_candidate_priority_queue.csv`
- `arena_candidate_registry_readiness.csv`

All sources remain under
`reports/strategy_arena/candidate_registry_expansion/`.

## Panel contents

The panel displays:

- registry totals, family count, readiness/WATCH/blocked counts, P0/P1 counts,
  final registry label, and recommended next task;
- top priority queue;
- rank-ready shadow candidates;
- WATCH alternates;
- governance/PIT blocked candidates;
- adapter backlog;
- the full filterable candidate registry.

Available filters cover priority, family, status, Arena rank eligibility,
promotion eligibility, and blocker category. Displayed tables can be expanded
and downloaded from their already-loaded in-memory data.

## Safety posture

Promotion, tiny paper, production, and live-router permissions are shown as
`BLOCKED`. The panel adds no trade, approval, routing, execution, scanner, or
paper-trading controls. Its refresh action only reruns the Streamlit view and
re-reads existing reports.

If the registry reports are absent or incomplete, the panel fails gracefully
and directs the user to run:

`python research/arena_candidate_registry_expansion.py`

## Exact next task

`BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE`

The dashboard-level registry visibility task is complete. The next
strategy-governance priority is the current PA52 primary's OOS deep dive, while
Router C continues accumulating genuinely post-freeze prospective evidence.

## Hard warning

This dashboard is research-only and does not authorize live trading, broker
execution, tiny paper, or production routing.
