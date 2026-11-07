"""CI wrapper for the Daily Paper Trading Bot workflow.

This script keeps the GitHub Actions job debuggable:
- every stage gets a PASS/WARN/FAIL/SKIPPED record,
- tracebacks are persisted into JSON and Markdown reports,
- sentiment failures are warnings,
- accounting/state validation and scanner failures remain blocking,
- live trading is explicitly disabled before importing scanner modules.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_JSON = BASE_DIR / "daily_bot_ci_report.json"
REPORT_MD = BASE_DIR / "daily_bot_ci_report.md"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
SKIPPED = "SKIPPED"


@dataclass
class StageResult:
    name: str
    status: str
    critical: bool
    started_at: str
    finished_at: str
    duration_sec: float
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    traceback: str | None = None


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def section(title: str) -> None:
    line = "=" * 78
    print(f"\n{line}\n{title}\n{line}", flush=True)


def safe_print_text(text: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    safe = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
    print(safe, flush=True)


def configure_safety_env() -> None:
    # Load .env FIRST, before anything reads os.environ.
    #
    # This stage reported "optional secret(s) missing: GEMINI_API_KEY,
    # TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID" on every single run, local and
    # scheduled, while .env sat in the repo root containing all three. Nothing in
    # this wrapper ever loaded it - a dozen individual modules call load_dotenv()
    # for themselves, but the stage whose whole job is to report on the
    # environment did not, so it reported on an environment nobody had populated.
    #
    # override=False is deliberate and load-bearing: on the GitHub runner the
    # secrets are already injected as real environment variables, and a stray
    # .env must never win against them. Locally there are no injected vars, so
    # .env fills them in. Both cases end up with the same precedence rule.
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env", override=False)
    except Exception:
        # python-dotenv is in requirements.txt and requirements-ci.txt, but a
        # missing .env or a broken parse must not take down the whole run - the
        # stage will simply report the secrets as missing, which is the truth.
        pass

    os.environ["TRADING_MODE"] = "paper"
    os.environ["LIVE_TRADING_ENABLED"] = "false"
    os.environ.setdefault("POOL_B_DRY_RUN", "false")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")


def run_stage(
    name: str,
    func: Callable[[], tuple[str, str, dict[str, Any] | None] | None],
    *,
    critical: bool,
) -> StageResult:
    section(name)
    started_at = now_iso()
    start = time.monotonic()
    try:
        result = func()
        if result is None:
            status, message, details = PASS, "completed", {}
        else:
            status, message, details = result
        if details is None:
            details = {}
        print(f"[{status}] {name}: {message}", flush=True)
        return StageResult(
            name=name,
            status=status,
            critical=critical,
            started_at=started_at,
            finished_at=now_iso(),
            duration_sec=round(time.monotonic() - start, 2),
            message=message,
            details=details,
        )
    except Exception as exc:  # noqa: BLE001 - CI wrapper must capture all diagnostics.
        tb = traceback.format_exc()
        status = FAIL if critical else WARN
        message = f"{type(exc).__name__}: {exc}"
        print(f"[{status}] {name}: {message}", flush=True)
        print(tb, flush=True)
        return StageResult(
            name=name,
            status=status,
            critical=critical,
            started_at=started_at,
            finished_at=now_iso(),
            duration_sec=round(time.monotonic() - start, 2),
            message=message,
            traceback=tb,
        )


def run_subprocess(command: list[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=BASE_DIR,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
    )


def stage_environment() -> tuple[str, str, dict[str, Any]]:
    configure_safety_env()
    details = {
        "python": sys.version,
        "executable": sys.executable,
        "trading_mode": os.environ.get("TRADING_MODE"),
        "live_trading_enabled": os.environ.get("LIVE_TRADING_ENABLED"),
        "gemini_key_present": bool(os.environ.get("GEMINI_API_KEY")),
        "telegram_token_present": bool(os.environ.get("TELEGRAM_BOT_TOKEN")),
        "telegram_chat_present": bool(os.environ.get("TELEGRAM_CHAT_ID")),
    }
    missing = []
    if not details["gemini_key_present"]:
        missing.append("GEMINI_API_KEY")
    if not details["telegram_token_present"]:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not details["telegram_chat_present"]:
        missing.append("TELEGRAM_CHAT_ID")
    message = "safety env configured"
    if missing:
        message += f"; optional secret(s) missing: {', '.join(missing)}"
    return (WARN if missing else PASS), message, details


def stage_sentiment() -> tuple[str, str, dict[str, Any]]:
    completed = run_subprocess(
        [sys.executable, "sentiment_engine.py", "--run"],
        timeout=25 * 60,
    )
    details = {
        "returncode": completed.returncode,
        "output_tail": (completed.stdout or "")[-6000:],
    }
    safe_print_text(completed.stdout or "")
    if completed.returncode != 0:
        return WARN, f"sentiment engine exited {completed.returncode}", details
    return PASS, "sentiment engine completed", details


def stage_state_validation() -> tuple[str, str, dict[str, Any]]:
    from state_validator import validate_state_before_trading

    ok = validate_state_before_trading(str(BASE_DIR))
    if not ok:
        return FAIL, "critical state validation failed", {}
    return PASS, "state validation passed", {}


def _disable_execution_router(module: Any) -> None:
    def _no_order(symbol: str, action: str, quantity: int, *args: Any, **kwargs: Any) -> dict[str, Any]:
        print(
            f"CI safety: suppressed execution_router call "
            f"{action} {quantity} {symbol}",
            flush=True,
        )
        return {
            "status": "SKIPPED",
            "reason": "CI wrapper disables execution router calls",
            "symbol": symbol,
            "action": action,
            "quantity": quantity,
        }

    module.route_dummy_order = _no_order
    if hasattr(module, "_ROUTER_OK"):
        module._ROUTER_OK = False


def stage_pool_b() -> tuple[str, str, dict[str, Any]]:
    """Pool B, the only engine trading live.

    `run_scan` now RAISES on a mechanical defect - regime unreadable, universe
    empty, capital inconsistent - and those reach FAIL through run_stage's
    handler, which halts the day. Everything that returns is a real outcome, so
    this reports PASS with the reason and the counters rather than the bare
    "completed" it used to, which could not tell a quiet market from a dead scan.
    """
    configure_safety_env()
    pool_b = importlib.import_module("pool_b_scanner")
    _disable_execution_router(pool_b)
    summary = pool_b.run_scan()

    if not isinstance(summary, dict):
        # older scanner, or a path that still returns None: say so rather than
        # inventing a PASS that claims more than is known.
        return WARN, "Pool B scanner returned no summary — counters unavailable", {}

    if summary.get("regime") == "BULL":
        return PASS, ("Pool B idle: BULL regime, no entry scan by design "
                      f"({summary['exits']} exit(s) checked)"), summary

    blocked = summary.get("entries_blocked_reason")
    if blocked:
        return PASS, f"Pool B scanned {summary['universe_size']} stocks; entries blocked — {blocked}", summary
    if summary.get("entries", 0) == 0:
        return PASS, (f"Pool B scanned {summary['universe_size']} stocks; "
                      f"no candidates qualified today"), summary
    return PASS, (f"Pool B scanned {summary['universe_size']} stocks; "
                  f"{summary['entries']} tranche(s) entered "
                  f"(T1={summary['new_t1']} T2={summary['new_t2']} T3={summary['new_t3']})"), summary


def stage_jambvant_j1() -> tuple[str, str, dict[str, Any]]:
    """JAMBVANT J1 (Jenil 2026-11-07): Pool B BULL sweep / BEAR unwind, then the Pool A
    main-book executor (the only code allowed to trade Pool A). Runs AFTER the Pool B
    scan, so the money moves happen at the close after Pool B's own trades, as in the
    P100-A102 test. Both state files are written only after every step succeeded."""
    configure_safety_env()
    import jambvant_j1

    out = jambvant_j1.run(str(BASE_DIR))
    if out.get("status") == "SKIPPED":
        return WARN, out.get("reason", "J1 skipped"), out
    parts = [f"regime {out['regime']}"]
    if out.get("sweep"):
        parts.append(f"swept Rs {out['sweep']['to_pool_a']:,.0f} to Pool A + Rs {out['sweep']['etf_spent']:,.0f} into sweep ETFs")
    if out.get("unwind"):
        parts.append(f"sold sweep ETFs for Rs {out['unwind']['proceeds']:,.0f}")
    if out.get("pool_a"):
        parts.append(f"Pool A {out['pool_a']['mode']} ({out['pool_a']['trades']} trades)")
    else:
        parts.append(f"Pool A holds (targets {out['targets_signal_date']} already applied)")
    unpriced = (out.get("pool_a") or {}).get("unpriced_targets") or []
    status = WARN if unpriced else PASS
    if unpriced:
        parts.append(f"{len(unpriced)} target(s) without a close today, held as cash")
    return status, "; ".join(parts), out


def stage_pool_a() -> tuple[str, str, dict[str, Any]]:
    model_file = BASE_DIR / "archive" / "xgboost_meta_classifier.json"
    if not model_file.exists() or model_file.stat().st_size == 0:
        return FAIL, f"Pool A model missing: {model_file}", {"model_file": str(model_file)}

    from archive.pool_a_daily_scanner_api import run_daily_scanner

    payload = run_daily_scanner()
    status = str(payload.get("status", "PASS")).upper()
    warnings = payload.get("warnings", [])
    details = {
        "as_of_date": payload.get("as_of_date"),
        "buy_orders": len(payload.get("buy_orders_for_tomorrow", [])),
        "exit_orders": len(payload.get("exit_orders_for_tomorrow", [])),
        "warnings": warnings,
        "status": status,
        "trade_sheet_type": payload.get("trade_sheet_type"),
        "diagnostic_only": payload.get("diagnostic_only", False),
        "trade_allowed": payload.get("trade_allowed"),
        "paper_execution_allowed": payload.get("paper_execution_allowed"),
        "shadow_allowed": payload.get("shadow_allowed"),
    }
    if status.startswith("FAIL") or status.startswith("ERROR"):
        return FAIL, "Pool A scanner failed", details
    if warnings or status.startswith("WARN"):
        return WARN, "Pool A scanner completed with warnings", details
    return PASS, "Pool A scanner completed", details


def stage_pre_execution_validator() -> tuple[str, str, dict[str, Any]]:
    from research.pre_execution_stale_signal_validator import run_validation

    master_regime = {}
    regime_path = BASE_DIR / "master_regime.json"
    if regime_path.exists():
        try:
            master_regime = json.loads(regime_path.read_text(encoding="utf-8"))
        except Exception:
            master_regime = {}
    broad_regime = str(master_regime.get("regime") or master_regime.get("state") or "UNKNOWN")
    result = run_validation(broad_regime=broad_regime)
    summary = result["summary"]
    details = {
        "candidate_count": summary.get("candidate_count"),
        "allow_count": summary.get("allow_count"),
        "watch_count": summary.get("watch_count"),
        "block_count": summary.get("block_count"),
        "sheet_date": summary.get("sheet_date"),
        "sheet_status": summary.get("sheet_status"),
        "trade_sheet_type": summary.get("trade_sheet_type"),
        "non_promotable_count": summary.get("non_promotable_count"),
        "non_promotable_due_to_freshness_count": summary.get("non_promotable_due_to_freshness_count"),
        "data_missing_count": summary.get("data_missing_count"),
        "outputs": result.get("outputs", {}),
    }
    # A blocked promotion is the validator WORKING and stays a WARN: it is the
    # designed outcome for a stale candidate, it is unselective (one stale symbol
    # would otherwise halt the whole day including exits, which are deliberately
    # never gated), and Pool A's sheet is advisory anyway.
    #
    # What was NOT expressible before is the validator failing to evaluate at
    # all. "Every candidate came back data_missing" is not a judgement about the
    # candidates, it is the check not running - the same declined-versus-failed
    # distinction as Pool B, and the only reading under which this stage's
    # critical=True flag means anything.
    # 2026-09-13. This counted `non_promotable_due_to_freshness_count`, which is
    # a JUDGEMENT the validator makes after successfully reading the bar - the
    # exact thing the comment above says must NOT trigger the critical FAIL. On
    # Sunday 2026-09-13 all 12 candidates came back with `data_missing: false`,
    # a real close of 708.25 and a WEEKEND_OR_HOLIDAY_AMBIGUOUS verdict; the
    # validator worked perfectly and the wrapper halted the day anyway, claiming
    # "every one returned missing data". Blocking every candidate on a non-
    # trading day is the DESIGNED outcome, not a failure to evaluate.
    #
    # The FAIL now keys on the validator's own data_missing count, so the stage
    # still halts when the check genuinely cannot run, and no longer halts when
    # it runs and says no.
    candidates = summary.get("candidate_count") or 0
    unevaluated = summary.get("data_missing_count")
    if unevaluated is None:
        # An older validator that does not report the count. Say so rather than
        # silently treating absence as zero, which would make this stage inert.
        return WARN, ("pre-execution validator did not report data_missing_count; "
                      "cannot distinguish 'declined' from 'could not run'"), details
    if candidates and unevaluated >= candidates:
        return FAIL, (f"pre-execution validator could not evaluate any of "
                      f"{candidates} candidate(s) — every one returned missing "
                      f"data; the check did not run"), details
    if summary.get("block_count", 0):
        return WARN, "pre-execution validator blocked one or more scanner candidates", details
    if summary.get("watch_count", 0):
        return WARN, "pre-execution validator placed one or more scanner candidates on WATCH", details
    return PASS, "pre-execution validator completed", details


def write_reports(results: list[StageResult]) -> None:
    failed = [stage for stage in results if stage.status == FAIL and stage.critical]
    warned = [stage for stage in results if stage.status == WARN]
    payload = {
        "generated_at": now_iso(),
        "exit_code": 1 if failed else 0,
        "overall_status": "FAIL" if failed else ("WARN" if warned else "PASS"),
        "safety": {
            "trading_mode": os.environ.get("TRADING_MODE"),
            "live_trading_enabled": os.environ.get("LIVE_TRADING_ENABLED"),
            "broker_execution_router_calls": "disabled by CI wrapper monkey patch",
        },
        "stages": [stage.__dict__ for stage in results],
    }
    REPORT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Daily Paper Bot CI Report",
        "",
        f"- Generated: `{payload['generated_at']}`",
        f"- Overall status: `{payload['overall_status']}`",
        f"- Exit code: `{payload['exit_code']}`",
        f"- Trading mode: `{payload['safety']['trading_mode']}`",
        f"- Live trading enabled: `{payload['safety']['live_trading_enabled']}`",
        f"- Execution router: `{payload['safety']['broker_execution_router_calls']}`",
        "",
        "## Stages",
        "",
        "| Stage | Status | Critical | Duration | Message |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for stage in results:
        message = stage.message.replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| {stage.name} | `{stage.status}` | {stage.critical} | "
            f"{stage.duration_sec:.2f}s | {message} |"
        )

    lines.extend(["", "## Tracebacks", ""])
    any_traceback = False
    for stage in results:
        if stage.traceback:
            any_traceback = True
            lines.extend([f"### {stage.name}", "", "```text", stage.traceback.rstrip(), "```", ""])
    if not any_traceback:
        lines.append("No Python tracebacks captured.")

    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    os.chdir(BASE_DIR)
    configure_safety_env()
    stages = [
        ("Environment and safety gates", stage_environment, False),
        ("Sentiment engine", stage_sentiment, False),
        ("State validation", stage_state_validation, True),
        ("Pool B scanner", stage_pool_b, True),
        ("JAMBVANT J1 Pool A main book + Pool B sweep", stage_jambvant_j1, True),
        ("Pool A daily scanner", stage_pool_a, True),
        ("Pre-execution stale-signal validator", stage_pre_execution_validator, True),
    ]

    results: list[StageResult] = []
    for name, func, critical in stages:
        result = run_stage(name, func, critical=critical)
        results.append(result)
        write_reports(results)
        if result.status == FAIL and critical:
            print(f"Critical stage failed: {name}. Stopping remaining stages.", flush=True)
            break

    write_reports(results)
    critical_failed = any(stage.status == FAIL and stage.critical for stage in results)
    section("CI wrapper complete")
    print(f"Report: {REPORT_JSON}", flush=True)
    print(f"Report: {REPORT_MD}", flush=True)
    return 1 if critical_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
