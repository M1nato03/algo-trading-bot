from __future__ import annotations

import json
from pathlib import Path

from research import full_system_last_6_month_backtest as bt


def test_outputs_are_report_local() -> None:
    assert bt.OUT_DIR.parts[-2:] == ("reports", "full_system_last_6m")
    for path in [
        bt.SUMMARY_CSV,
        bt.SUMMARY_JSON,
        bt.EQUITY_CSV,
        bt.DD_CSV,
        bt.TRADE_SUMMARY_CSV,
        bt.COMPONENT_CSV,
        bt.LABELS_JSON,
    ]:
        assert bt.OUT_DIR in path.parents


def test_no_forbidden_execution_imports() -> None:
    source = Path(bt.__file__).read_text(encoding="utf-8")
    forbidden = ["execution_router", "kiteconnect", "place_order(", "broker.place", "order_place"]
    assert not any(token in source for token in forbidden)


def test_governance_labels_block_promotion_after_run() -> None:
    bt.main()
    labels = json.loads(bt.LABELS_JSON.read_text(encoding="utf-8"))
    assert labels["hmm_hard_gate_enabled"] is False
    assert labels["hmm_advisor_scaler_enabled_for_current_governed"] is False
    assert labels["pool_b_status"] == "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
    assert "ACTIVE" not in labels["pool_b_status"]
    assert labels["promotable"] is False
    assert labels["freshness_status"] == "STALE"
    assert labels["data_integrity_status"] == "FAIL"
    assert labels["paper_trades_mutated"] is False
    assert labels["dip_buyer_trades_mutated"] is False
    assert labels["master_regime_mutated"] is False
    assert labels["approved_universe_modified"] is False


def test_benchmark_policy_metadata_present() -> None:
    bt.main()
    labels = json.loads(bt.LABELS_JSON.read_text(encoding="utf-8"))
    assert labels["benchmark_policy_version"] == "BENCHMARK_GOVERNANCE_2026_06_03"
    assert labels["old_pool_a_status"] == "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS"
    assert labels["hmm_status"] == "SHADOW_ONLY / HARD_GATE_BLOCKED"


if __name__ == "__main__":
    test_outputs_are_report_local()
    test_no_forbidden_execution_imports()
    test_governance_labels_block_promotion_after_run()
    test_benchmark_policy_metadata_present()
    print("test_full_system_last_6m_backtest direct fallback passed")
