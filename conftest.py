"""Test fixtures for artifacts that are deliberately not in version control.

Three tests failed in CI while passing on every developer machine:

  test_full_system_last_6m_backtest.py::test_governance_labels_block_promotion_after_run
  test_full_system_last_6m_backtest.py::test_benchmark_policy_metadata_present
  test_data_integrity_promotion_checklist.py::test_old_pool_a_forensics_keeps_champion_non_promotable

All three read artifacts that `.gitignore` excludes - `reports/` at :55 and :57,
`archive/*.csv` at :14 - so they are present for whoever generated them and absent
in every clean clone. They were not testing anything in CI; they were reporting
the absence of a file.

This fixture generates a MINIMAL, SCHEMA-FAITHFUL stand-in for each artifact, and
only when the real one is missing. On a machine that has the real curves the
tests still run against real data and this does nothing. Nothing is overwritten,
and only files this fixture created are removed afterwards.

The synthetic data is deliberately boring - a smooth ramp - because these tests
assert on GOVERNANCE LABELS (promotable is False, status is STALE, data integrity
is FAIL) rather than on returns. A stand-in that changed those labels would make
the tests pass for the wrong reason, so the values are chosen to be inert.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
ARCHIVE = ROOT / "archive"

# Schemas copied from the real artifacts on 2026-09-01 so a stand-in cannot
# silently drift from what the production code expects.
V04_COLUMNS = [
    "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "DEFENSIVE_SLEEVE_BUY_HOLD",
    "OLD_POOL_A_CHAMPION_ONLY", "POOL_B_RECOVERY_ONLY", "LOW_VOL_SECTOR_ONLY",
    "STATIC_50_OLD_POOL_A_50_POOL_B",
    "STATIC_40_OLD_POOL_A_30_POOL_B_30_DEFENSIVE",
    "FULL_SYSTEM_V0_4_ROUTER", "PREVIOUS_V0_3_ROUTER",
]
V08_COLUMNS = [
    "OLD_POOL_A_FREE_RUN", "POOL_A_HMM_RECOVERY_SCORE_SOFT",
    "POOL_A_HMM_RECOVERY_SCORE_STRICT", "POOL_A_HMM_TRAIN_EXPANDING_SOFT",
    "POOL_A_HMM_TRAIN_EXPANDING_STRICT", "V0_8_SIMPLE_CORE",
    "V0_8_CORE_PLUS_POOLB_5", "V0_8_CORE_PLUS_POOLB_10",
    "V0_8_CORE_PLUS_LOWVOL_5", "V0_8_CORE_PLUS_POOLB_LOWVOL_5_EACH",
    "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10", "FULL_SYSTEM_V0_4_ROUTER",
    "DEFENSIVE_SLEEVE_ONLY", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD",
]


def _curve(path: pathlib.Path, columns: list[str], days: int = 420) -> None:
    """A smooth equity ramp. 420 business days covers the 126-day tail and the
    six-month window `main()` slices, with room to spare."""
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    ramp = np.linspace(100.0, 118.0, days)
    frame = pd.DataFrame({"Date": idx})
    for n, col in enumerate(columns):
        frame[col] = np.round(ramp * (1.0 + 0.001 * n), 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def _trades(path: pathlib.Path) -> None:
    """A minimal walk-forward trade log.

    `build_symbol_findings` returns an EMPTY frame when `trades` is empty, which
    is what made `assert not findings.empty` fail. Any non-empty, correctly
    typed frame restores the code path under test. `ticker` drives the symbol
    grouping; `entry_date` / `exit_date` are read for the reported range.
    """
    rows = []
    for n, sym in enumerate(["RELIANCE.NS", "TCS.NS", "INFY.NS"]):
        rows.append({
            "entry_date": f"2022-0{n+1}-10", "exit_date": f"2022-0{n+2}-15",
            "ticker": sym, "entry_probability": 0.61, "entry_threshold": 0.59,
            "entry_regime": "BULL", "dist_sma_200": 4.2, "entry_volume": 1_000_000,
            "risk_amount": 5000.0, "risk_per_share": 10.0, "capital_cap": 50000.0,
            "shares": 100, "entry_price": 100.0 + n, "exit_price": 110.0 + n,
            "exit_reason": "TAKE_PROFIT", "atr_14": 3.0,
            "initial_stop_loss_price": 90.0, "stop_loss_price": 95.0,
            "take_profit_price": 115.0, "trail_state": "ARMED", "holding_days": 36,
            "entry_value": 10000.0, "exit_value": 11000.0, "gross_pnl": 1000.0,
            "friction_cost": 25.0, "net_pnl": 975.0, "cash_after_exit": 100975.0,
            "fold": 1, "test_year": 2022,
        })
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)


@pytest.fixture(scope="session", autouse=True)
def _gitignored_artifacts():
    created: list[pathlib.Path] = []

    targets = [
        (REPORTS / "full_system_replay" / "full_system_v0_4_equity_curve.csv",
         lambda p: _curve(p, V04_COLUMNS)),
        (REPORTS / "full_system_replay" / "full_system_v0_8_equity_curve.csv",
         lambda p: _curve(p, V08_COLUMNS)),
        (ARCHIVE / "walk_forward_trades.csv", _trades),
    ]
    for path, build in targets:
        # never clobber a real artifact - a dev machine keeps testing real data
        if path.exists() and path.stat().st_size > 2:
            continue
        build(path)
        created.append(path)

    yield

    for path in created:            # remove ONLY what this fixture wrote
        try:
            path.unlink()
        except OSError:
            pass
