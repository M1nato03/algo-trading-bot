from pool_a_trade_sheet_safety import (
    diagnostic_block_reason,
    is_diagnostic_trade_sheet,
    trade_sheet_allows_shadow,
)


def test_warn_external_data_sheet_is_non_tradable_for_shadow():
    sheet = {
        "status": "WARN_EXTERNAL_DATA",
        "trade_sheet_type": "DIAGNOSTIC_ONLY",
        "diagnostic_only": True,
        "trade_allowed": False,
        "shadow_allowed": False,
        "buy_orders_for_tomorrow": [{"ticker": "TEST", "action": "BUY", "shares": 10}],
        "diagnostic_reason": "no live feature matrix",
    }

    assert is_diagnostic_trade_sheet(sheet)
    assert not trade_sheet_allows_shadow(sheet)
    assert diagnostic_block_reason(sheet) == "no live feature matrix"


def test_normal_scanner_sheet_can_be_shadowed_but_not_assumed_executable():
    sheet = {
        "status": "PASS",
        "trade_sheet_type": "SCANNER_CANDIDATES_ONLY",
        "diagnostic_only": False,
        "trade_allowed": False,
        "paper_execution_allowed": False,
        "shadow_allowed": True,
        "buy_orders_for_tomorrow": [{"ticker": "TEST", "action": "BUY", "shares": 10}],
    }

    assert not is_diagnostic_trade_sheet(sheet)
    assert trade_sheet_allows_shadow(sheet)
    assert diagnostic_block_reason(sheet) == ""
