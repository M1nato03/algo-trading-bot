from __future__ import annotations

from research.data_integrity_promotion_checklist import (
    FAIL,
    PASS,
    PROMOTION_BLOCKED_DATA_INTEGRITY,
    RESEARCH_ONLY_NOT_PROMOTABLE,
    SPLIT_RISK,
    SURVIVORSHIP_BIAS_RISK,
    UNKNOWN,
    WARN,
    dashboard_integrity_label,
    evaluate_integrity_schema,
    pool_b_fake_split_like_dip_check,
)


def all_pass_checks() -> dict[str, str]:
    return {
        "freshness": PASS,
        "split_adjustment": PASS,
        "dividend_handling": PASS,
        "symbol_change_handling": PASS,
        "delisted_symbol_handling": PASS,
        "survivorship_bias": PASS,
        "point_in_time_safe": PASS,
        "close_execution_realism": PASS,
        "cost_slippage_model": PASS,
        "universe_reconstruction": PASS,
    }


def test_split_risk_blocks_promotion():
    checks = all_pass_checks()
    checks["split_adjustment"] = FAIL

    result = evaluate_integrity_schema(checks)

    assert result["integrity_status"] == FAIL
    assert result["promotable"] is False
    assert SPLIT_RISK in result["reason_codes"]
    assert PROMOTION_BLOCKED_DATA_INTEGRITY in result["reason_codes"]


def test_point_in_time_unsafe_blocks_promotion():
    checks = all_pass_checks()
    checks["point_in_time_safe"] = FAIL

    result = evaluate_integrity_schema(checks)

    assert result["integrity_status"] == FAIL
    assert result["promotable"] is False
    assert "POINT_IN_TIME_UNSAFE" in result["reason_codes"]


def test_survivorship_unknown_blocks_promotion():
    checks = all_pass_checks()
    checks["survivorship_bias"] = UNKNOWN

    result = evaluate_integrity_schema(checks)

    assert result["integrity_status"] == UNKNOWN
    assert result["promotable"] is False
    assert SURVIVORSHIP_BIAS_RISK in result["reason_codes"]
    assert "CORPORATE_ACTION_UNKNOWN" in result["reason_codes"]


def test_stale_freshness_plus_integrity_fail_blocks_promotion():
    checks = all_pass_checks()
    checks["freshness"] = FAIL
    checks["split_adjustment"] = WARN

    result = evaluate_integrity_schema(checks)

    assert result["integrity_status"] == FAIL
    assert result["promotable"] is False
    assert PROMOTION_BLOCKED_DATA_INTEGRITY in result["reason_codes"]
    assert RESEARCH_ONLY_NOT_PROMOTABLE in result["reason_codes"]


def test_research_report_can_exist_without_promotion():
    checks = all_pass_checks()
    checks["dividend_handling"] = WARN

    result = evaluate_integrity_schema(checks)

    assert result["integrity_status"] == WARN
    assert result["promotable"] is False
    assert RESEARCH_ONLY_NOT_PROMOTABLE in result["reason_codes"]


def test_pool_b_fake_split_like_dip_is_marked_unsafe():
    status, reasons, evidence = pool_b_fake_split_like_dip_check(
        {
            "corporate_action_verdict": "MANUAL_REVIEW_REQUIRED",
            "symbols_requiring_manual_corporate_action_review": 11,
            "universe_source_verdict": "CURRENT_UNIVERSE_DERIVED",
        }
    )

    assert status == FAIL
    assert SPLIT_RISK in reasons
    assert "manual_review_symbols=11" in evidence


def test_dashboard_label_does_not_hide_integrity_failure():
    label = dashboard_integrity_label({"integrity_status": FAIL, "promotable": False})

    assert "DATA_INTEGRITY_FAIL" in label
    assert RESEARCH_ONLY_NOT_PROMOTABLE in label
