# Low-Vol Sector Rotation Certification Audit

Documentation-only dossier. This does not enable live trading, place orders, call broker or execution code, mutate production JSON state, modify Pool A or Pool B execution, or modify `approved_universe.json`.

## Current Decision

`LOW_VOL_SECTOR_ROTATION` should remain out of normal router allocation for now, but the evidence is strong enough to move it from a passive research idea to a formal **WATCH candidate after a daily-curve upgrade**.

Recommended certification status:

`WATCH_CANDIDATE_NEEDS_DAILY_CURVE`

This is deliberately not an automatic Strategy Health Monitor update. The current health snapshot should remain unchanged until the daily-quality curve exists and is reviewed.

## Evidence Summary

Available Low-Vol Sector Rotation evidence comes from:

- `reports/sector_rotation/sector_rotation_equity_curve.csv`
- `reports/sector_rotation/sector_rotation_monthly_returns.csv`
- `reports/sector_rotation/sector_rotation_yearly_returns.csv`
- `reports/sector_rotation/sector_rotation_curve_summary.csv`
- `reports/sector_rotation/sector_rotation_trades.csv`
- `reports/full_system_replay/full_system_v0_5_failure_analysis.csv`

Current standalone Low-Vol metrics:

- Total return: `151.04%`
- CAGR: `18.87%`
- Max drawdown: `-22.59%`
- Return / drawdown score: `6.687`
- Rows: `65`
- Frequency quality: `MONTHLY_TRUE`
- Trade rows: `576`
- Estimated rebalances: `64`
- Monthly win rate: `56.25%`

Yearly Low-Vol returns:

- 2021: `50.26%`
- 2022: `-0.29%`
- 2023: `43.11%`
- 2024: `11.80%`
- 2025: `12.88%`
- 2026: `-7.21%`

## Why It Matters

Full System v0.5 excluded Low-Vol Sector Rotation because Strategy Health classified it as `RESEARCH_ONLY`. That was governance-correct, but it also removed a sleeve that had contributed meaningfully during sector-leadership years.

The v0.5 failure analysis showed:

- 2021 Low-Vol contribution delta: about `-7.45%`
- 2023 Low-Vol contribution delta: about `-7.49%`

This supports the idea that Low-Vol Sector Rotation is not just noise. It appears to help in constructive sector-rotation regimes, especially 2021 and 2023.

## Why It Is Not Active Yet

The current curve is monthly true, not daily true.

That means:

- It is not aggregate-only or fake.
- It is valid for research comparison.
- It is not yet suitable for daily router governance.
- It may understate intramonth drawdown and execution stress.

Other blockers:

- Point-in-time sector constituents are not certified.
- Current-universe and survivorship bias remain possible.
- Corporate-action and data-quality handling are partial.
- Monthly close-to-close execution may differ from real daily behavior.

## Certification Checklist

Current evidence:

- Equity curve exists: PASS
- Monthly returns exist: PASS
- Trade/rebalance log exists: PASS
- No aggregate-only fake curve: PASS
- No-lookahead monthly selection documented: PASS
- Costs documented: PASS, 30 bps per monthly holding
- Daily mark-to-market available: FAIL
- Point-in-time sector constituents documented: FAIL
- Survivorship bias documented: PASS
- Corporate-action/data quality documented: PARTIAL
- Common-period full-system contribution measured: PASS

## Daily-Curve Upgrade Plan

Create:

`research/low_vol_sector_rotation_daily_curve_builder.py`

Target output folder:

`reports/sector_rotation_daily/`

Required outputs:

- `low_vol_sector_daily_equity_curve.csv`
- `low_vol_sector_daily_positions.csv`
- `low_vol_sector_daily_rebalance_log.csv`
- `low_vol_sector_daily_drawdown.csv`
- `low_vol_sector_daily_summary.csv`
- `low_vol_sector_daily_report.md`

Implementation requirements:

- Use existing monthly selected sectors and selected stocks from `sector_rotation_trades.csv`.
- Apply transaction costs only at rebalance/turnover events.
- Mark open holdings to market daily using available OHLCV.
- Preserve monthly selection timing: no use of future sector scores.
- Record selected sectors, selected symbols, daily exposure, cash, daily equity, and drawdown.
- Compare daily compounded monthly end values against the existing monthly curve.
- Add warnings for missing OHLCV, stale data, corporate-action risk, and incomplete sector metadata.

## Health Status Recommendation

Recommended current treatment:

- Keep actual Strategy Health status as `RESEARCH_ONLY` until daily curve exists.
- Mark dossier verdict as `WATCH_CANDIDATE_NEEDS_DAILY_CURVE`.
- After daily curve validation, reconsider upgrade to `WATCH`.

Do not promote to `ACTIVE` from the current evidence set.

## Relationship To Router

The router should not allocate normal capital to a monthly-only sleeve as if it were daily-quality.

A future v0.7/v0.8 research router can test:

- Low-Vol capped at `5%`
- Low-Vol capped at `10%`
- Low-Vol active only in sector-rotation or constructive trend regimes
- Low-Vol disabled during high-vol drawdown states

Those tests should use the daily upgraded curve, not the current monthly curve.

## Next Task

Build `research/low_vol_sector_rotation_daily_curve_builder.py`, then rerun the Strategy Health Monitor with Low-Vol evaluated as a daily research sleeve.

The goal is not to force promotion. The goal is to remove the current frequency-quality blocker and let the evidence decide.
