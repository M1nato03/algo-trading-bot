"""The orchestrator's halt path, exercised.

`run_stage` turns any uncaught exception in a CRITICAL stage into FAIL
(`scripts/run_daily_paper_bot_ci.py:122-125`), and `main` breaks out of the stage
loop and returns exit 1 on the first critical FAIL (:359-367).

That path has never fired. `run-bot` concluded `success` on all fifteen recorded
scheduled runs, including every run from 2026-08-25 onward when the test job was
red - so nothing in production has ever demonstrated that a critical failure
actually stops the day.

It also matters more than it looks. `pool_b_scanner.run_scan` deliberately raises
`RuntimeError` when the universe comes back empty, with a comment recording that
it used to `return` instead and the CRITICAL Pool B stage then recorded PASS on a
day when nothing was scanned. That raise is the codebase's chosen idiom for
"mechanical defect, do not report success" - and it depends entirely on the halt
path being real.

Untested code on the critical path is the supertrend lesson applied to the
orchestrator: the supertrend arm fired zero signals for a whole phase because
nothing asserted that it could fire at all.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import run_daily_paper_bot_ci as ci  # noqa: E402


def _boom():
    raise RuntimeError("forced defect for the halt-path test")


def test_exception_in_critical_stage_is_FAIL():
    result = ci.run_stage("forced critical defect", _boom, critical=True)
    assert result.status == ci.FAIL
    assert result.critical is True
    assert "RuntimeError" in result.message
    assert result.traceback


def test_exception_in_non_critical_stage_is_only_WARN():
    """The same defect in a non-critical stage must NOT halt the day."""
    result = ci.run_stage("forced non-critical defect", _boom, critical=False)
    assert result.status == ci.WARN
    assert result.critical is False


def test_run_halts_on_first_critical_failure_and_exits_nonzero(monkeypatch, tmp_path):
    """The whole point: a critical failure stops the remaining stages.

    `stage_state_validation` is the FIRST critical stage in the table, so making
    it raise must prevent Pool B, Pool A and the validator from running at all -
    the difference between "a bad day was detected" and "a bad day was detected
    and we kept trading anyway".
    """
    ran: list[str] = []

    def ok_factory(name):
        def _ok():
            ran.append(name)
            return ci.PASS, f"{name} ok", {}
        return _ok

    # non-critical stages before the failure point: allowed to run
    monkeypatch.setattr(ci, "stage_environment", ok_factory("environment"))
    monkeypatch.setattr(ci, "stage_sentiment", ok_factory("sentiment"))
    # first critical stage raises
    monkeypatch.setattr(ci, "stage_state_validation", _boom)
    # everything after it must NOT run
    monkeypatch.setattr(ci, "stage_pool_b", ok_factory("pool_b"))
    monkeypatch.setattr(ci, "stage_jambvant_j1", ok_factory("j1"))   # J1 money moves: never live in tests
    monkeypatch.setattr(ci, "stage_pool_a", ok_factory("pool_a"))
    monkeypatch.setattr(ci, "stage_pre_execution_validator", ok_factory("validator"))
    # keep the reports out of the repo root
    monkeypatch.setattr(ci, "REPORT_JSON", tmp_path / "report.json")
    monkeypatch.setattr(ci, "REPORT_MD", tmp_path / "report.md")

    exit_code = ci.main()

    assert exit_code == 1, "a critical stage failure must produce a non-zero exit"
    assert "pool_b" not in ran, "Pool B ran after a critical stage failed"
    assert "j1" not in ran, "J1 money moves ran after a critical stage failed"
    assert "pool_a" not in ran, "Pool A ran after a critical stage failed"
    assert "validator" not in ran, "the validator ran after a critical stage failed"


def test_non_critical_failure_does_not_halt(monkeypatch, tmp_path):
    """A sentiment-engine defect must not stop the trading stages.

    This is the other half of the contract and the reason the sentiment engine is
    registered non-critical: a Reddit outage is not a reason to skip the day.
    """
    ran: list[str] = []

    def ok_factory(name):
        def _ok():
            ran.append(name)
            return ci.PASS, f"{name} ok", {}
        return _ok

    monkeypatch.setattr(ci, "stage_environment", ok_factory("environment"))
    monkeypatch.setattr(ci, "stage_sentiment", _boom)          # non-critical
    monkeypatch.setattr(ci, "stage_state_validation", ok_factory("state"))
    monkeypatch.setattr(ci, "stage_pool_b", ok_factory("pool_b"))
    monkeypatch.setattr(ci, "stage_jambvant_j1", ok_factory("j1"))   # J1 money moves: never live in tests
    monkeypatch.setattr(ci, "stage_pool_a", ok_factory("pool_a"))
    monkeypatch.setattr(ci, "stage_pre_execution_validator", ok_factory("validator"))
    monkeypatch.setattr(ci, "REPORT_JSON", tmp_path / "report.json")
    monkeypatch.setattr(ci, "REPORT_MD", tmp_path / "report.md")

    exit_code = ci.main()

    assert exit_code == 0, "a non-critical failure must not fail the run"
    for stage in ("state", "pool_b", "j1", "pool_a", "validator"):
        assert stage in ran, f"{stage} was skipped after a NON-critical failure"


def test_pool_b_empty_universe_raises_rather_than_reporting_success():
    """`run_scan` must expose the empty-universe defect as an exception.

    The stage wrapper returns PASS unconditionally and never inspects a return
    value, so a raise is the ONLY channel by which a mechanical defect inside
    Pool B can reach the halt path. If this idiom is ever softened back to a
    `return`, a day on which nothing could be scanned once again looks identical
    to a day on which nothing qualified.
    """
    src = (Path(__file__).resolve().parent / "pool_b_scanner.py").read_text(
        encoding="utf-8", errors="replace")
    assert "raise RuntimeError(" in src, "the empty-universe guard must raise"
    assert "Pool B universe is empty" in src, (
        "the empty-universe guard has been removed or reworded; it is the only "
        "path by which a Pool B mechanical defect can halt the run"
    )


# ---------------------------------------------------------------------------
# Phase 4E: each new FAIL condition, forced. A guard that has never fired is
# unverified - which is how the supertrend arm shipped zero signals for a phase.
# ---------------------------------------------------------------------------

def _stub_portfolio():
    return {"cash": 450000.0, "vault_balance": 50000.0, "positions": {},
            "trade_history": [], "last_scan": None, "scan_count": 0}


@pytest.fixture
def isolated_pool_b(monkeypatch, tmp_path):
    """Point Pool B's log at a temp file.

    `run_scan` writes a run header to LOG_FILE before it does anything else, so
    without this every test run appends to the tracked `dip_buyer_log.txt` and
    the repository is dirty afterwards. A test suite that mutates tracked state
    is its own kind of silent side effect.
    """
    import pool_b_scanner as pb
    monkeypatch.setattr(pb, "LOG_FILE", str(tmp_path / "dip_buyer_log.txt"))
    return pb


def test_pool_b_raises_when_regime_is_unreadable(monkeypatch, isolated_pool_b):
    """A NIFTY fetch failure used to default to BULL and idle the whole day,
    reported as an ordinary quiet session."""
    pb = isolated_pool_b
    monkeypatch.setattr(pb, "load_portfolio", _stub_portfolio)
    monkeypatch.setattr(pb, "get_nifty_regime", lambda: (False, 0.0, 0.0, 0.0))
    with pytest.raises(RuntimeError, match="regime unavailable"):
        pb.run_scan()


def test_pool_b_raises_when_universe_is_empty(monkeypatch, isolated_pool_b):
    """Exits and marks are still saved, but the run must not report success."""
    pb = isolated_pool_b
    monkeypatch.setattr(pb, "load_portfolio", _stub_portfolio)
    monkeypatch.setattr(pb, "get_nifty_regime", lambda: (True, 100.0, 120.0, -16.7))
    monkeypatch.setattr(pb, "load_universe", lambda: [])
    monkeypatch.setattr(pb, "process_exits", lambda *a, **k: 0)
    monkeypatch.setattr(pb, "sync_open_position_prices", lambda *a, **k: (0, None))
    monkeypatch.setattr(pb, "save_portfolio", lambda *a, **k: None)
    monkeypatch.setattr(pb, "export_status", lambda *a, **k: None)
    with pytest.raises(RuntimeError, match="universe is empty"):
        pb.run_scan()


def test_pool_b_raise_reaches_FAIL_and_halts_the_day(monkeypatch, tmp_path):
    """The end-to-end contract: a Pool B mechanical defect stops the day."""
    def boom_scan():
        raise RuntimeError("Pool B universe is empty — no entry scan ran.")

    ran = []

    def ok_factory(name):
        def _ok():
            ran.append(name)
            return ci.PASS, f"{name} ok", {}
        return _ok

    monkeypatch.setattr(ci, "stage_environment", ok_factory("environment"))
    monkeypatch.setattr(ci, "stage_sentiment", ok_factory("sentiment"))
    monkeypatch.setattr(ci, "stage_state_validation", ok_factory("state"))
    monkeypatch.setattr(ci, "stage_pool_b", boom_scan)
    monkeypatch.setattr(ci, "stage_jambvant_j1", ok_factory("j1"))   # J1 money moves: never live in tests
    monkeypatch.setattr(ci, "stage_pool_a", ok_factory("pool_a"))
    monkeypatch.setattr(ci, "stage_pre_execution_validator", ok_factory("validator"))
    monkeypatch.setattr(ci, "REPORT_JSON", tmp_path / "r.json")
    monkeypatch.setattr(ci, "REPORT_MD", tmp_path / "r.md")

    assert ci.main() == 1
    assert "j1" not in ran, "J1 money moves ran after Pool B raised"
    assert "pool_a" not in ran, "Pool A ran after Pool B raised"
    assert "validator" not in ran, "the validator ran after Pool B raised"


def test_validator_fails_when_it_could_not_evaluate_anything(monkeypatch):
    """Every candidate data_missing is the check NOT RUNNING, not a judgement."""
    monkeypatch.setattr(ci, "run_validation", None, raising=False)
    import research.pre_execution_stale_signal_validator as v
    monkeypatch.setattr(v, "run_validation", lambda **kw: {
        "summary": {"candidate_count": 5, "data_missing_count": 5,
                    "non_promotable_due_to_freshness_count": 5,
                    "block_count": 5, "watch_count": 0},
        "outputs": {}}, raising=False)
    status, message, _ = ci.stage_pre_execution_validator()
    assert status == ci.FAIL
    assert "could not evaluate" in message


def test_validator_does_not_halt_when_it_declined_every_candidate(monkeypatch):
    """The regression of 2026-09-13, pinned.

    On a non-trading day EVERY candidate is legitimately blocked
    (WEEKEND_OR_HOLIDAY_AMBIGUOUS) while `data_missing` is FALSE for all of them -
    the validator read a real bar and refused to promote it. That is the stage
    WORKING. Keying the critical FAIL on the freshness counter turned a correct
    judgement into a halt and stopped every remaining stage."""
    import research.pre_execution_stale_signal_validator as v
    monkeypatch.setattr(v, "run_validation", lambda **kw: {
        "summary": {"candidate_count": 12, "data_missing_count": 0,
                    "non_promotable_due_to_freshness_count": 12,
                    "block_count": 12, "watch_count": 0},
        "outputs": {}}, raising=False)
    status, _, _ = ci.stage_pre_execution_validator()
    assert status == ci.WARN


def test_validator_warns_when_it_cannot_tell_declined_from_failed(monkeypatch):
    """An older validator reporting no data_missing_count must not be read as
    zero. Absence of the counter is reported, never silently treated as 'fine' -
    that is how a critical flag goes inert."""
    import research.pre_execution_stale_signal_validator as v
    monkeypatch.setattr(v, "run_validation", lambda **kw: {
        "summary": {"candidate_count": 5,
                    "non_promotable_due_to_freshness_count": 5,
                    "block_count": 5, "watch_count": 0},
        "outputs": {}}, raising=False)
    status, message, _ = ci.stage_pre_execution_validator()
    assert status == ci.WARN
    assert "data_missing_count" in message


def test_validator_still_only_WARNS_when_it_blocked_some(monkeypatch):
    """Blocked promotion is the validator WORKING and must not halt the day."""
    import research.pre_execution_stale_signal_validator as v
    monkeypatch.setattr(v, "run_validation", lambda **kw: {
        "summary": {"candidate_count": 5, "non_promotable_due_to_freshness_count": 2,
                    "block_count": 2, "watch_count": 0},
        "outputs": {}}, raising=False)
    status, _, _ = ci.stage_pre_execution_validator()
    assert status == ci.WARN


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
