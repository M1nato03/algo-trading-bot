from __future__ import annotations

import pandas as pd

from research.benchmark_governance import (
    OLD_POOL_A_STATUS,
    POOL_B_STATUS,
    actionable_dashboard_orders_from_trade_sheet,
    benchmark_policy_metadata,
    central_checklist_promotable,
    dashboard_governance_snapshot,
)


def sample_checklist() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "module": "Old Pool A Champion",
                "integrity_status": "FAIL",
                "promotable": False,
                "module_status_label": "DATA_INTEGRITY_FAIL | RESEARCH_ONLY_NOT_PROMOTABLE",
            },
            {
                "module": "Pool B Recovery",
                "integrity_status": "FAIL",
                "promotable": False,
                "module_status_label": "DATA_INTEGRITY_FAIL | RESEARCH_ONLY_NOT_PROMOTABLE",
            },
        ]
    )


def test_old_pool_a_provisional_benchmark_label_appears():
    stress = pd.DataFrame(
        [{"updated_old_pool_a_benchmark_recommendation": OLD_POOL_A_STATUS}]
    )
    snapshot = dashboard_governance_snapshot(sample_checklist(), stress, pd.DataFrame())

    assert OLD_POOL_A_STATUS in snapshot["old_pool_a_dashboard_label"]
    assert "RESEARCH_ONLY_NOT_PROMOTABLE" in snapshot["old_pool_a_dashboard_label"]


def test_dashboard_cannot_label_old_pool_a_production_ready_when_checklist_fails():
    assert central_checklist_promotable(sample_checklist(), "Old Pool A Champion") is False


def test_pool_b_watch_status_does_not_display_as_active():
    pool_b_stress = pd.DataFrame(
        [{"updated_pool_b_health_recommendation": POOL_B_STATUS}]
    )
    snapshot = dashboard_governance_snapshot(sample_checklist(), pd.DataFrame(), pool_b_stress)

    assert POOL_B_STATUS in snapshot["pool_b_dashboard_label"]
    assert "ACTIVE" not in snapshot["pool_b_dashboard_label"]
    assert snapshot["pool_b_promotable"] is False


def test_diagnostic_only_sheet_suppresses_actionable_buy_orders():
    payload = {
        "trade_sheet_type": "DIAGNOSTIC_ONLY",
        "diagnostic_only": True,
        "trade_allowed": False,
        "paper_execution_allowed": False,
        "buy_orders_for_tomorrow": [{"ticker": "ITC", "action": "BUY", "target_shares": 10}],
    }

    assert actionable_dashboard_orders_from_trade_sheet(payload) == []


def test_normal_trade_sheet_can_show_dashboard_buy_orders():
    payload = {
        "trade_sheet_type": "NORMAL",
        "buy_orders_for_tomorrow": [{"ticker": "ITC", "action": "BUY", "target_shares": 10}],
    }

    assert len(actionable_dashboard_orders_from_trade_sheet(payload)) == 1


def test_benchmark_policy_requires_nifty_raw_and_haircut_old_pool_a():
    metadata = benchmark_policy_metadata(sample_checklist(), pd.DataFrame())

    assert metadata["benchmark_policy_version"] == "BENCHMARK_GOVERNANCE_2026_06_03"
    assert metadata["nifty_reference"] == "REQUIRED"
    assert "HISTORICAL_REFERENCE" in metadata["raw_old_pool_a_reference"]
    assert "20-25%" in metadata["old_pool_a_haircut_reference"]
    assert metadata["data_integrity_promotable"] is False
