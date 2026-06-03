from __future__ import annotations

from research.hmm_regime_detector_validation import (
    ADVISOR_SCALER_CANDIDATE,
    HARD_GATE_BLOCKED,
    LEAKAGE_BLOCKING,
    LEAKAGE_CLEARED,
    LEAKAGE_WARN,
    RESEARCH_ONLY,
    SHADOW_ONLY,
    decide_hmm_role,
)


def test_stale_hmm_cannot_become_advisor_scaler():
    decision = decide_hmm_role(
        freshness_promotable=False,
        integrity_promotable=True,
        leakage_status=LEAKAGE_CLEARED,
        stability_status="STABILITY_ACCEPTABLE",
    )

    assert decision["final_role_decision"] == SHADOW_ONLY
    assert decision["hard_gate_status"] == HARD_GATE_BLOCKED
    assert decision["hard_gate_allowed"] is False


def test_leakage_warning_blocks_hard_gate_promotion():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=True,
        leakage_status=LEAKAGE_WARN,
        stability_status="STABILITY_ACCEPTABLE",
    )

    assert decision["final_role_decision"] == SHADOW_ONLY
    assert decision["hard_gate_status"] == HARD_GATE_BLOCKED


def test_leakage_blocking_keeps_hmm_research_only():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=True,
        leakage_status=LEAKAGE_BLOCKING,
        stability_status="STABILITY_ACCEPTABLE",
    )

    assert decision["final_role_decision"] == RESEARCH_ONLY


def test_hmm_cannot_override_central_data_integrity_fail():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=False,
        leakage_status=LEAKAGE_CLEARED,
        stability_status="STABILITY_ACCEPTABLE",
    )

    assert decision["final_role_decision"] == SHADOW_ONLY
    assert decision["hard_gate_allowed"] is False


def test_incomplete_evidence_keeps_hmm_research_only():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=True,
        leakage_status=LEAKAGE_CLEARED,
        stability_status="STABILITY_ACCEPTABLE",
        evidence_complete=False,
    )

    assert decision["final_role_decision"] == RESEARCH_ONLY


def test_advisor_scaler_candidate_requires_clean_freshness_integrity_leakage_and_stability():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=True,
        leakage_status=LEAKAGE_CLEARED,
        stability_status="STABILITY_ACCEPTABLE",
    )

    assert decision["final_role_decision"] == ADVISOR_SCALER_CANDIDATE
    assert decision["hard_gate_status"] == HARD_GATE_BLOCKED
    assert decision["hard_gate_allowed"] is False


def test_whipsaw_stability_warning_blocks_advisor_scaler():
    decision = decide_hmm_role(
        freshness_promotable=True,
        integrity_promotable=True,
        leakage_status=LEAKAGE_CLEARED,
        stability_status="STABILITY_WARN",
    )

    assert decision["final_role_decision"] == SHADOW_ONLY
