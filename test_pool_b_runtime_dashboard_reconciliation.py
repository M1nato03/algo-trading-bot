from research.pool_b_runtime_dashboard_reconciliation import (
    DERIVED_CACHE_RESET_REASON,
    MTM_UNAVAILABLE,
    POSITION_DATA_INCOMPLETE,
    SOURCE_LABEL,
    load_pool_b_runtime_view,
    reconcile_pool_b_dashboard_status,
    slot_grid_audit,
)


def sample_ledger(with_mtm=True):
    current_price = 110.0 if with_mtm else None
    return {
        "current_equity": 511000.0 if with_mtm else None,
        "cash": 400000.0,
        "vault_balance": 47000.0,
        "positions": {
            "BRITANNIA.NS": {
                "name": "BRITANNIA",
                "ticker": "BRITANNIA.NS",
                "total_shares": 10,
                "avg_entry": 100.0,
                "current_price": current_price,
                "market_value": 1100.0 if with_mtm else None,
                "total_cost": 1000.0,
                "unrealized_pnl": 100.0 if with_mtm else None,
                "entry_date": "2026-05-11",
            },
            "CIPLA.NS": {
                "name": "CIPLA",
                "ticker": "CIPLA.NS",
                "total_shares": 5,
                "avg_entry": 200.0,
                "current_price": current_price,
                "market_value": 550.0 if with_mtm else None,
                "total_cost": 1000.0,
                "entry_date": "2026-05-11",
            },
        },
        "trade_history": [
            {"action": "BUY", "ticker": "BRITANNIA.NS", "shares": 10, "date": "2026-05-11"},
            {"action": "SELL", "ticker": "OLD.NS", "shares": 1, "pnl": 100.0, "date": "2026-05-12"},
        ],
    }


def test_missing_derived_cache_reconstructs_open_positions():
    status, summary = reconcile_pool_b_dashboard_status(sample_ledger(), {})
    assert summary["used_fallback"] is True
    assert summary["reason_code"] == DERIVED_CACHE_RESET_REASON
    assert status["dashboard_source"] == SOURCE_LABEL
    assert status["open_positions"] == 2
    assert status["current_equity"] == 511000.0


def test_slot_grid_uses_unified_runtime_view():
    view = load_pool_b_runtime_view(sample_ledger(), {})
    assert view["status"]["open_positions"] == 2
    assert len([slot for slot in view["slots"] if slot.get("Status") == "OPEN"]) == 2
    assert view["slots"][0]["Source"] == SOURCE_LABEL
    assert view["source"] == SOURCE_LABEL


def test_slot_grid_has_real_values_not_zero_defaults():
    view = load_pool_b_runtime_view(sample_ledger(), {})
    open_slots = [slot for slot in view["slots"] if slot.get("Status") == "OPEN"]
    assert open_slots
    for slot in open_slots:
        assert slot["Entry INR"] not in (None, 0)
        assert slot["Current INR"] not in (None, 0)
        assert slot["Invested INR"] not in (None, 0)
        assert slot["Current Value INR"] not in (None, 0)
        assert not (slot["Entry INR"] == 0 and slot["Current INR"] == 0)


def test_default_derived_cache_emits_reset_warning():
    default_status = {"current_equity": 500000, "open_positions": 0, "positions": []}
    status, summary = reconcile_pool_b_dashboard_status(sample_ledger(), default_status)
    assert summary["used_fallback"] is True
    assert DERIVED_CACHE_RESET_REASON in status["reason_codes"]
    assert status["open_positions"] == 2


def test_mtm_unavailable_is_not_fake_zero_return():
    ledger = sample_ledger(with_mtm=False)
    ledger["current_equity"] = None
    status, summary = reconcile_pool_b_dashboard_status(ledger, {})
    assert summary["used_fallback"] is True
    assert status["mtm_status"] == MTM_UNAVAILABLE
    assert status["total_return_pct"] is None
    assert MTM_UNAVAILABLE in status["reason_codes"]
    view = load_pool_b_runtime_view(ledger, {})
    open_slots = [slot for slot in view["slots"] if slot.get("Status") == "OPEN"]
    assert all(slot["MTM Status"] == MTM_UNAVAILABLE for slot in open_slots)


def test_good_status_not_replaced():
    good_status = {"current_equity": 512000, "open_positions": 2, "positions": [{"ticker": "BRITANNIA.NS"}]}
    status, summary = reconcile_pool_b_dashboard_status(sample_ledger(), good_status)
    assert summary["used_fallback"] is False
    assert status["current_equity"] == 512000
    assert status["dashboard_source"] == "DIP_BUYER_STATUS_JSON"


def test_missing_entry_data_marks_position_incomplete():
    ledger = sample_ledger()
    ledger["positions"]["BROKEN.NS"] = {
        "name": "BROKEN",
        "ticker": "BROKEN.NS",
        "total_shares": 3,
        "current_price": 100.0,
    }
    view = load_pool_b_runtime_view(ledger, {})
    broken = [slot for slot in view["slots"] if slot.get("Ticker") == "BROKEN.NS"][0]
    assert broken["Data Status"] == POSITION_DATA_INCOMPLETE


def test_realized_pnl_excludes_unrealized_gains():
    status, _ = reconcile_pool_b_dashboard_status(sample_ledger(), {})
    assert status["realized_pnl"] == 100.0
    assert status["unrealized_pnl"] != status["realized_pnl"]
    assert status["unrealized_pnl"] == -350.0


def test_slot_grid_audit_reports_same_source_and_counts():
    view = load_pool_b_runtime_view(sample_ledger(), {})
    audit = slot_grid_audit(view["status"])
    assert audit["slot_source"] == SOURCE_LABEL
    assert audit["open_slot_count"] == 2
    assert audit["fake_zero_suppression_count"] == 0


def test_empty_ledger_does_not_fake_positions():
    status, summary = reconcile_pool_b_dashboard_status({"positions": {}, "trade_history": []}, {})
    assert summary["used_fallback"] is False
    assert status.get("open_positions", 0) == 0
    assert "positions" not in status
