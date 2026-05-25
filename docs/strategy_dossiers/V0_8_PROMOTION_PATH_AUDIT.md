# v0.8 Promotion Path Audit

Documentation/audit only. This dossier separates the growth-oriented research baseline from the cleaner paper-shadow promotion candidate.

## Current Decision

- Current research baseline: `V0_8_CORE_PLUS_LOWVOL_5`.
- Cleaner promotion-path candidate: `V0_8_SIMPLE_CORE`.
- No variant is approved for paper-shadow promotion yet.

## Why the Research Baseline Differs from the Promotion Candidate

`V0_8_CORE_PLUS_LOWVOL_5` has the best v0.8 research result, but Low-Vol Sector Rotation currently fails the Corporate Action/Data Guard checklist because point-in-time sector membership and data-bias evidence are unresolved.

`V0_8_SIMPLE_CORE` keeps the Old Pool A Champion, HMM train-expanding scaler, and Defensive Sleeve while excluding Low-Vol and Pool B. It is therefore the cleaner candidate to harden first, although it remains blocked by global freshness, corporate-action, dividend, survivorship, and point-in-time universe warnings.

## Promotion Rule

- Research baseline can tolerate documented WARN/FAIL satellite evidence if clearly disclosed.
- Paper-shadow promotion cannot include a FAIL component.
- Low-Vol stays research-only or WATCH until PIT sector evidence is certified.
- Pool B stays outside the v0.8 core promotion path until its research-grade replay and freshness blockers clear.

## Required Fixes Before Paper-Shadow

- Refresh stale full-system/Pool B/benchmark input chains.
- Rerun Data Freshness Guard.
- Verify adjusted OHLCV around corporate-action events and clear manual review queue.
- Document or implement dividend cashflow handling.
- Add point-in-time universe evidence.
- Certify Low-Vol point-in-time sector membership before it returns to the promotion path.

## Generated Evidence

Run:

```powershell
python research/v0_8_promotion_path_audit.py
```

Outputs:

- `reports/full_system_replay/full_system_v0_8_promotion_path_summary.csv`
- `reports/full_system_replay/full_system_v0_8_promotion_blockers.csv`
- `reports/full_system_replay/full_system_v0_8_clean_candidate_comparison.csv`
- `reports/full_system_replay/full_system_v0_8_promotion_path_report.md`

No live trading, broker calls, production JSON mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
