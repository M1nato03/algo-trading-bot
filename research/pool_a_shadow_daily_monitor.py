"""Research-only Pool A shadow daily monitor runner.

Runs the Pool A shadow refresh, shadow tracker, and current HMM posture refresh,
then writes a combined daily monitor summary. This script does not import or
call broker/execution modules and does not write production JSON state.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
OUT_DIR = ROOT / "reports" / "pool_a_activation"
HMM_DIR = ROOT / "reports" / "hmm_regime"

DATA_REFRESH_SCRIPT = RESEARCH / "pool_a_shadow_data_refresh.py"
TRACKER_SCRIPT = RESEARCH / "pool_a_shadow_daily_tracker.py"
HMM_REFRESH_SCRIPT = RESEARCH / "hmm_current_posture_refresh.py"

CANDIDATE_PERF = OUT_DIR / "pool_a_shadow_candidate_performance.csv"
VS_DEFENSIVE = OUT_DIR / "pool_a_shadow_vs_defensive_daily.csv"
MONITOR_SUMMARY = OUT_DIR / "pool_a_shadow_daily_monitor_summary.csv"
MONITOR_REPORT = OUT_DIR / "pool_a_shadow_daily_monitor_report.md"
MONITOR_DECISION = OUT_DIR / "pool_a_shadow_daily_monitor_decision.json"

HMM_READINESS = HMM_DIR / "hmm_recovery_state_readiness.csv"
HMM_CURRENT = HMM_DIR / "hmm_current_posture.csv"
MASTER_REGIME = ROOT / "master_regime.json"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def to_float(value: Any, default: float | None = None) -> float | None:
    try:
        out = float(value)
    except Exception:
        return default
    if pd.isna(out):
        return default
    return out


def to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def fmt_pct(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "UNKNOWN"
    return f"{value:.2f}%"


def import_check(python_exe: Path | str, module: str) -> bool:
    try:
        result = subprocess.run(
            [str(python_exe), "-c", f"import {module}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return result.returncode == 0
    except Exception:
        return False


def choose_child_python() -> tuple[str, str]:
    current = Path(sys.executable)
    if import_check(current, "yfinance"):
        return str(current), "CURRENT_PYTHON_HAS_YFINANCE"

    venv_python = ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_python.exists() and import_check(venv_python, "yfinance"):
        return str(venv_python), "PROJECT_VENV_HAS_YFINANCE"

    return str(current), "NO_YFINANCE_PYTHON_FOUND_USING_CURRENT"


def run_research_script(python_exe: str, script: Path) -> dict[str, Any]:
    started = datetime.now().isoformat(timespec="seconds")
    try:
        result = subprocess.run(
            [python_exe, str(script)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        return {
            "script": str(script.relative_to(ROOT)),
            "started_at": started,
            "returncode": result.returncode,
            "status": "PASS" if result.returncode == 0 else "FAIL",
            "stdout_tail": (result.stdout or "")[-1000:],
            "stderr_tail": (result.stderr or "")[-1000:],
        }
    except Exception as exc:
        return {
            "script": str(script.relative_to(ROOT)),
            "started_at": started,
            "returncode": -1,
            "status": "EXCEPTION",
            "stdout_tail": "",
            "stderr_tail": f"{type(exc).__name__}: {exc}",
        }


def latest_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {}
    if "date" in df.columns:
        tmp = df.copy()
        tmp["_date"] = pd.to_datetime(tmp["date"], errors="coerce")
        tmp = tmp.sort_values("_date")
        return tmp.iloc[-1].to_dict()
    return df.iloc[-1].to_dict()


def hit_stats(candidates: pd.DataFrame, n: int) -> tuple[int | None, float | None]:
    if candidates.empty:
        return None, None
    view = candidates.copy()
    if "scanner_rank" in view.columns:
        view["scanner_rank"] = pd.to_numeric(view["scanner_rank"], errors="coerce")
        view = view.sort_values(["scanner_rank", "symbol"])
    view = view.head(n)
    if view.empty or "hit_miss" not in view.columns:
        return None, None
    hits = int(view["hit_miss"].astype(str).str.upper().eq("HIT").sum())
    return hits, hits / len(view) * 100.0


def post_entry_rows(candidates: pd.DataFrame) -> int:
    if candidates.empty or "latest_after_entry_available" not in candidates.columns:
        return 0
    return int(candidates["latest_after_entry_available"].map(to_bool).sum())


def day3_evidence_available(candidates: pd.DataFrame) -> bool:
    if candidates.empty or "day_3_return_pct" not in candidates.columns:
        return False
    return pd.to_numeric(candidates["day_3_return_pct"], errors="coerce").notna().any()


def derive_allowed_action(summary: dict[str, Any], day3_available: bool) -> tuple[str, list[str]]:
    reasons: list[str] = []
    hmm_posture = str(summary.get("hmm_posture") or "").upper()
    shadow_return = to_float(summary.get("shadow_basket_return_pct"))
    top5_hits = summary.get("top5_positive_count")
    excess_nifty = to_float(summary.get("shadow_excess_vs_nifty_pct"))
    excess_defensive = to_float(summary.get("shadow_excess_vs_defensive_pct"))

    if hmm_posture == "RISK_OFF":
        reasons.append("HMM_RISK_OFF")
    if not day3_available:
        reasons.append("NO_DAY_3_OR_DAY_5_EVIDENCE")
    if shadow_return is None or shadow_return <= 0:
        reasons.append("SHADOW_BASKET_NOT_POSITIVE")
    if top5_hits is None or int(top5_hits) < 3:
        reasons.append("TOP5_HIT_COUNT_LT_3")

    all_tiny_paper = (
        hmm_posture != "RISK_OFF"
        and shadow_return is not None
        and shadow_return > 0
        and top5_hits is not None
        and int(top5_hits) >= 3
        and excess_nifty is not None
        and excess_nifty > 0
        and excess_defensive is not None
        and excess_defensive > 0
        and day3_available
    )
    if all_tiny_paper:
        return "TINY_PAPER_ALLOWED", ["ALL_TINY_PAPER_EVIDENCE_THRESHOLDS_MET"]

    watch_candidate = (
        hmm_posture != "RISK_OFF"
        and shadow_return is not None
        and shadow_return > 0
        and top5_hits is not None
        and int(top5_hits) >= 3
    )
    if watch_candidate:
        return "RECOVERY_WATCH", reasons or ["HMM_NOT_RISK_OFF_AND_SHADOW_EVIDENCE_IMPROVING"]

    return "SHADOW_ONLY", reasons


def build_summary(script_results: list[dict[str, Any]]) -> tuple[pd.DataFrame, dict[str, Any]]:
    candidates = read_csv(CANDIDATE_PERF)
    daily = read_csv(VS_DEFENSIVE)
    hmm_current = read_csv(HMM_CURRENT)
    hmm_ready = read_csv(HMM_READINESS)
    master = read_json(MASTER_REGIME)

    daily_latest = latest_row(daily)
    hmm_current_latest = latest_row(hmm_current)
    hmm_ready_latest = latest_row(hmm_ready)

    shadow_entry_date = ""
    if not candidates.empty and "entry_date" in candidates.columns:
        shadow_entry_date = str(pd.to_datetime(candidates["entry_date"], errors="coerce").min().date())

    latest_price_date = ""
    if not candidates.empty and "latest_price_date" in candidates.columns:
        latest_price_date = str(pd.to_datetime(candidates["latest_price_date"], errors="coerce").max().date())

    top5_count, top5_rate = hit_stats(candidates, 5)
    top10_count, top10_rate = hit_stats(candidates, 10)
    day3_available = day3_evidence_available(candidates)

    summary = {
        "run_timestamp": datetime.now().isoformat(timespec="seconds"),
        "latest_price_date": latest_price_date,
        "shadow_entry_date": shadow_entry_date,
        "post_entry_rows": post_entry_rows(candidates),
        "shadow_basket_return_pct": to_float(daily_latest.get("shadow_target_weight_return_pct")),
        "nifty_return_pct": to_float(daily_latest.get("nifty_return_pct")),
        "defensive_sleeve_return_pct": to_float(daily_latest.get("defensive_sleeve_return_pct")),
        "shadow_excess_vs_nifty_pct": to_float(daily_latest.get("shadow_vs_nifty_pct")),
        "shadow_excess_vs_defensive_pct": to_float(daily_latest.get("shadow_vs_defensive_pct")),
        "top5_positive_count": top5_count,
        "top10_positive_count": top10_count,
        "top5_hit_rate": top5_rate,
        "top10_hit_rate": top10_rate,
        "hmm_date": hmm_current_latest.get("date") or hmm_ready_latest.get("date"),
        "hmm_posture": hmm_current_latest.get("posture") or hmm_ready_latest.get("hmm_posture"),
        "hmm_semantic_label": hmm_current_latest.get("semantic_label") or hmm_ready_latest.get("semantic_label"),
        "recovery_score": hmm_current_latest.get("recovery_score") or hmm_ready_latest.get("recovery_score"),
        "recovery_strength": hmm_current_latest.get("recovery_strength"),
        "master_regime": hmm_ready_latest.get("master_regime") or master.get("regime"),
        "recommended_status": hmm_ready_latest.get("recommended_status"),
        "recovery_probation_supported": to_bool(hmm_ready_latest.get("recovery_probation_supported", False)),
    }
    allowed_action, reasons = derive_allowed_action(summary, day3_available)
    summary["allowed_action"] = allowed_action
    summary["decision_reasons"] = "|".join(reasons)
    summary["day3_evidence_available"] = day3_available
    summary["script_status"] = "|".join(f"{item['script']}={item['status']}" for item in script_results)

    return pd.DataFrame([summary]), {
        "summary": summary,
        "script_results": script_results,
        "candidate_rows": candidates,
    }


def build_report(summary: dict[str, Any], candidates: pd.DataFrame, script_results: list[dict[str, Any]]) -> str:
    allowed = summary.get("allowed_action", "UNKNOWN")
    top5 = candidates.copy()
    if not top5.empty and "scanner_rank" in top5.columns:
        top5["scanner_rank"] = pd.to_numeric(top5["scanner_rank"], errors="coerce")
        top5 = top5.sort_values(["scanner_rank", "symbol"]).head(5)
    top10_hits = summary.get("top10_positive_count")
    verdict = (
        "Pool A remains SHADOW_ONLY."
        if allowed == "SHADOW_ONLY"
        else f"Pool A shadow monitor moved to {allowed}."
    )

    top5_lines = []
    if not top5.empty:
        for _, row in top5.iterrows():
            top5_lines.append(
                f"- {row.get('symbol')}: {fmt_pct(to_float(row.get('current_return_pct')))} {row.get('hit_miss', 'UNKNOWN')}"
            )
    else:
        top5_lines.append("- No candidate performance rows found.")

    script_lines = [
        f"- {item['script']}: {item['status']} (returncode={item['returncode']})"
        for item in script_results
    ]

    lines = [
        "# Pool A Shadow Daily Monitor Report",
        "",
        "## Executive verdict",
        verdict,
        f"- Allowed action: `{allowed}`",
        f"- Decision reasons: `{summary.get('decision_reasons', '')}`",
        "",
        "## Latest shadow performance",
        f"- Latest price date: `{summary.get('latest_price_date')}`",
        f"- Shadow basket return: `{fmt_pct(summary.get('shadow_basket_return_pct'))}`",
        f"- NIFTY return: `{fmt_pct(summary.get('nifty_return_pct'))}`",
        f"- Defensive sleeve return: `{fmt_pct(summary.get('defensive_sleeve_return_pct'))}`",
        f"- Excess vs NIFTY: `{fmt_pct(summary.get('shadow_excess_vs_nifty_pct'))}`",
        f"- Excess vs defensive: `{fmt_pct(summary.get('shadow_excess_vs_defensive_pct'))}`",
        "",
        "## Top 5 performance",
        *top5_lines,
        "",
        "## Top 10 performance",
        f"- Top 10 positive count: `{top10_hits}`",
        f"- Top 10 hit rate: `{fmt_pct(summary.get('top10_hit_rate'))}`",
        "",
        "## Latest HMM posture",
        f"- HMM date: `{summary.get('hmm_date')}`",
        f"- HMM posture: `{summary.get('hmm_posture')}`",
        f"- HMM semantic label: `{summary.get('hmm_semantic_label')}`",
        f"- Recovery score: `{summary.get('recovery_score')} / {summary.get('recovery_strength')}`",
        f"- Recommended status: `{summary.get('recommended_status')}`",
        f"- Recovery probation supported: `{summary.get('recovery_probation_supported')}`",
        "",
        "## Recovery decision",
        (
            "Pool A remains SHADOW_ONLY because one or more required gates failed: HMM must move away from "
            "RISK_OFF, shadow basket must be positive, top 5 hit count must be at least 3, shadow must beat "
            "NIFTY and defensive sleeve, and day-3 evidence must exist."
            if allowed == "SHADOW_ONLY"
            else "Recovery evidence is improving, but this monitor still does not mutate paper state."
        ),
        "",
        "## Evidence still needed",
        "- Day-3 and day-5 evidence from post-entry trading rows.",
        "- HMM posture not RISK_OFF.",
        "- Shadow basket positive and beating both NIFTY and defensive sleeve.",
        "- Top 5 hit count >= 3.",
        "- Explicit approval before any paper executor mutation.",
        "",
        "## Script run status",
        *script_lines,
        "",
        "## Research-only disclaimer",
        "No live trading, order placement, broker/execution-router calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    child_python, python_reason = choose_child_python()
    script_results = [
        {"script": "python_selector", "started_at": datetime.now().isoformat(timespec="seconds"), "returncode": 0, "status": python_reason, "stdout_tail": child_python, "stderr_tail": ""},
        run_research_script(child_python, DATA_REFRESH_SCRIPT),
        run_research_script(child_python, TRACKER_SCRIPT),
        run_research_script(child_python, HMM_REFRESH_SCRIPT),
    ]

    summary_df, context = build_summary(script_results)
    summary = context["summary"]
    summary_df.to_csv(MONITOR_SUMMARY, index=False)

    decision = {
        "run_timestamp": summary.get("run_timestamp"),
        "allowed_action": summary.get("allowed_action"),
        "recommended_status": summary.get("recommended_status"),
        "decision_reasons": str(summary.get("decision_reasons", "")).split("|") if summary.get("decision_reasons") else [],
        "recovery_probation_supported": summary.get("recovery_probation_supported"),
        "shadow_basket_return_pct": summary.get("shadow_basket_return_pct"),
        "top5_positive_count": summary.get("top5_positive_count"),
        "hmm_posture": summary.get("hmm_posture"),
        "production_mutation": "NONE",
    }
    MONITOR_DECISION.write_text(json.dumps(decision, indent=2), encoding="utf-8")
    MONITOR_REPORT.write_text(build_report(summary, context["candidate_rows"], script_results), encoding="utf-8")

    print(f"Wrote Pool A shadow daily monitor outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
