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
    pool_b_stress_evidence,
)
from research.old_pool_a_survivorship_symbol_audit import (
    POINT_IN_TIME_UNSAFE,
    SURVIVORSHIP_RISK,
    build_audit,
    classify_pit_universe,
    classify_survivorship,
    source_contains_static_universe_filter,
)
from research.pool_b_survivorship_pit_stress_audit import pool_b_stress_promotion_status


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


def test_pool_b_missing_pit_evidence_cannot_become_cleared():
    result = pool_b_stress_promotion_status(
        pit_evidence_verdict="PARTIAL_EVIDENCE_FOUND",
        survivorship_blocker_status="WATCH_BLOCKER",
        stress_resilient=True,
        current_universe_derived=True,
        corporate_action_clean=True,
        freshness_clean=True,
        close_execution_realism_addressed=True,
        recovery_trend_default_resolved=True,
    )

    assert result["promotable"] is False
    assert result["pool_b_status"] == "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
    assert "missing_pit_universe_evidence" in result["blockers"]


def test_pool_b_stress_resilience_alone_cannot_make_active():
    result = pool_b_stress_promotion_status(
        pit_evidence_verdict="NO_PIT_EVIDENCE_FOUND",
        survivorship_blocker_status="WATCH_BLOCKER",
        stress_resilient=True,
    )

    assert result["promotable"] is False
    assert result["research_only_not_promotable"] is True
    assert result["pool_b_status"] == "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"


def test_pool_b_current_universe_derived_replay_remains_blocker():
    result = pool_b_stress_promotion_status(
        pit_evidence_verdict="PIT_EVIDENCE_FOUND",
        survivorship_blocker_status="CLEARED",
        stress_resilient=True,
        current_universe_derived=True,
        corporate_action_clean=True,
        freshness_clean=True,
        close_execution_realism_addressed=True,
        recovery_trend_default_resolved=True,
    )

    assert result["promotable"] is False
    assert "current_universe_derived_replay" in result["blockers"]


def test_pool_b_stays_watch_unless_promotion_evidence_complete():
    result = pool_b_stress_promotion_status(
        pit_evidence_verdict="PIT_EVIDENCE_FOUND",
        survivorship_blocker_status="CLEARED",
        stress_resilient=True,
        current_universe_derived=False,
        corporate_action_clean=True,
        freshness_clean=True,
        close_execution_realism_addressed=True,
        recovery_trend_default_resolved=True,
    )

    assert result["promotable"] is True
    assert result["pool_b_status"] == "CLEARED_FOR_SEPARATE_PROMOTION_REVIEW"


def test_pool_b_stress_evidence_blocks_checklist_when_watch_status():
    status, reasons, evidence = pool_b_stress_evidence(
        {
            "updated_pool_b_health_recommendation": "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS",
            "pit_evidence_verdict": "PARTIAL_EVIDENCE_FOUND",
            "pool_b_promoted_to_active": False,
            "data_integrity_remaining_blockers": "missing_pit_universe_evidence|current_universe_derived_replay",
        }
    )

    assert status == FAIL
    assert SURVIVORSHIP_BIAS_RISK in reasons
    assert "PARTIAL_EVIDENCE_FOUND" in evidence


def test_dashboard_label_does_not_hide_integrity_failure():
    label = dashboard_integrity_label({"integrity_status": FAIL, "promotable": False})

    assert "DATA_INTEGRITY_FAIL" in label
    assert RESEARCH_ONLY_NOT_PROMOTABLE in label


def test_old_pool_a_static_universe_filter_is_detected():
    assert source_contains_static_universe_filter() is True


def test_old_pool_a_survivorship_and_pit_risk_block_promotion():
    survivorship_status, survivorship_reasons = classify_survivorship()
    pit_status, pit_reasons = classify_pit_universe()

    assert survivorship_status == SURVIVORSHIP_RISK
    assert pit_status == POINT_IN_TIME_UNSAFE
    assert survivorship_reasons
    assert pit_reasons


def test_old_pool_a_forensics_keeps_champion_non_promotable():
    audit, findings = build_audit()

    assert audit["survivorship_status"] == SURVIVORSHIP_RISK
    assert audit["pit_universe_status"] == POINT_IN_TIME_UNSAFE
    assert audit["recommended_data_integrity_status"] == FAIL
    assert audit["recommended_promotion_status"] == RESEARCH_ONLY_NOT_PROMOTABLE
    assert not findings.empty


def test_partial_evidence_can_warn_but_not_pass_until_all_blockers_resolved():
    checks = all_pass_checks()
    checks["symbol_change_handling"] = WARN

    partial = evaluate_integrity_schema(checks)
    complete = evaluate_integrity_schema(all_pass_checks())

    assert partial["integrity_status"] == WARN
    assert partial["promotable"] is False
    assert RESEARCH_ONLY_NOT_PROMOTABLE in partial["reason_codes"]
    assert complete["integrity_status"] == PASS
    assert complete["promotable"] is True
