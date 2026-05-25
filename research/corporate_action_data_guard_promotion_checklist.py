"""Corporate Action and Data Guard promotion checklist.

Documentation/audit/reporting only. This script reads existing research reports
and writes promotion-readiness artifacts under reports/data_integrity/. It does
not enable live trading, place orders, call broker/execution modules, mutate
production JSON state, modify Pool A/Pool B execution, or edit
approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"

CORP_SNAPSHOT = OUT_DIR / "corporate_action_data_guard_snapshot.csv"
CORP_REPORT = OUT_DIR / "corporate_action_data_guard_report.md"
FRESHNESS_GATE = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
FRESHNESS_ISSUES = REPORTS / "data_freshness" / "research_data_freshness_issues.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
V08_SANITY = REPORTS / "full_system_replay" / "full_system_v0_8_sanity_checks.csv"
V08_COST = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
LOWVOL_CERT = REPORTS / "sector_rotation_certification" / "low_vol_sector_certification_report.md"
LOWVOL_DAILY = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_summary.csv"
POOLB_CERT = REPORTS / "pool_b_certification" / "pool_b_certification_summary.csv"

ENGINES = [
    "OLD_POOL_A_CHAMPION",
    "HMM_REGIME_DETECTOR",
    "LOW_VOL_SECTOR_ROTATION",
    "POOL_B_RECOVERY",
    "DEFENSIVE_SLEEVE",
    "FULL_SYSTEM_V0_8",
    "NIFTY_BENCHMARK",
    "GOLD_BENCHMARK",
    "BHARAT_BOND_BENCHMARK",
]

CHECK_AREAS = [
    "split_handling",
    "dividend_handling",
    "survivorship_current_universe_bias",
    "point_in_time_data_discipline",
    "ohlcv_quality",
    "benchmark_integrity",
    "freshness_gate",
    "engine_level_certification",
]

STATUS_RANK = {"PASS": 0, "WARN": 1, "UNKNOWN": 2, "FAIL": 3}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def read_text(path: Path) -> str:
    if not path.exists() or path.stat().st_size == 0:
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def status_max(statuses: list[str]) -> str:
    if not statuses:
        return "UNKNOWN"
    return max(statuses, key=lambda item: STATUS_RANK.get(str(item), 2))


def issue_priority(status: str) -> int:
    return {"FAIL": 1, "UNKNOWN": 2, "WARN": 3, "PASS": 9}.get(status, 4)


def corp_snapshot_stats() -> dict[str, Any]:
    df = read_csv(CORP_SNAPSHOT)
    if df.empty:
        return {
            "available": False,
            "rows": 0,
            "data_ok": 0,
            "warnings": 0,
            "manual_review": 0,
            "corp_actions": 0,
            "adjusted_verified": 0,
            "extreme_jumps": 0,
            "processing_errors": 0,
        }
    guard_state = df.get("guard_state", pd.Series(dtype=str)).astype(str)
    recommended = df.get("recommended_action", pd.Series(dtype=str)).astype(str)
    one_day = pd.to_numeric(df.get("one_day_return_pct", pd.Series(dtype=float)), errors="coerce")
    gap = pd.to_numeric(df.get("open_gap_pct", pd.Series(dtype=float)), errors="coerce")
    adjusted = df.get("adjusted_data_verified", pd.Series(dtype=bool)).astype(str).str.lower().isin(["true", "1", "yes"])
    corp_action = df.get("corporate_action_detected", pd.Series(dtype=bool)).astype(str).str.lower().isin(["true", "1", "yes"])
    notes = df.get("notes", pd.Series(dtype=str)).astype(str)
    return {
        "available": True,
        "rows": int(len(df)),
        "data_ok": int((guard_state == "DATA_OK").sum()),
        "warnings": int(guard_state.ne("DATA_OK").sum()),
        "manual_review": int(recommended.eq("MANUAL_REVIEW").sum()),
        "corp_actions": int(corp_action.sum()),
        "adjusted_verified": int(adjusted.sum()),
        "extreme_jumps": int(((one_day.abs() > 15.0) | (gap.abs() > 10.0)).sum()),
        "processing_errors": int(notes.str.contains("Error:", case=False, na=False).sum()),
    }


def freshness_by_strategy() -> dict[str, dict[str, Any]]:
    df = read_csv(FRESHNESS_GATE)
    out: dict[str, dict[str, Any]] = {}
    if df.empty:
        return out
    for _, row in df.iterrows():
        area = str(row.get("strategy_area", ""))
        out[area] = {
            "freshness_gate": str(row.get("freshness_gate", "UNKNOWN")),
            "stale_files": int(pd.to_numeric(pd.Series([row.get("stale_files", 0)]), errors="coerce").fillna(0).iloc[0]),
            "missing_files": int(pd.to_numeric(pd.Series([row.get("missing_files", 0)]), errors="coerce").fillna(0).iloc[0]),
            "latest_data_date": str(row.get("latest_data_date", "")),
            "reason_codes": str(row.get("reason_codes", "")),
        }
    return out


def freshness_for_engine(engine: str, freshness: dict[str, dict[str, Any]]) -> dict[str, Any]:
    mapping = {
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_CHAMPION",
        "HMM_REGIME_DETECTOR": "HMM_REGIME_DETECTOR",
        "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ROTATION",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY",
        "FULL_SYSTEM_V0_8": "FULL_SYSTEM_V0_7",
        "DEFENSIVE_SLEEVE": "FULL_SYSTEM_V0_7",
        "NIFTY_BENCHMARK": "FULL_SYSTEM_V0_7",
        "GOLD_BENCHMARK": "FULL_SYSTEM_V0_7",
        "BHARAT_BOND_BENCHMARK": "FULL_SYSTEM_V0_7",
    }
    area = mapping.get(engine, engine)
    return freshness.get(area, {"freshness_gate": "UNKNOWN", "stale_files": 0, "missing_files": 0, "latest_data_date": "", "reason_codes": "NO_FRESHNESS_ROW"})


def make_row(
    engine: str,
    check_area: str,
    status: str,
    evidence: str,
    blocker: str,
    required_fix: str,
    source_file: str,
) -> dict[str, Any]:
    return {
        "engine": engine,
        "check_area": check_area,
        "status": status,
        "evidence": evidence,
        "blocker": blocker,
        "required_fix": required_fix,
        "source_file": source_file,
    }


def build_checklist() -> pd.DataFrame:
    stats = corp_snapshot_stats()
    freshness = freshness_by_strategy()
    lowvol_text = read_text(LOWVOL_CERT) + "\n" + read_text(REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_report.md")
    poolb_text = read_text(REPORTS / "pool_b_certification" / "pool_b_certification_report.md") + "\n" + read_text(REPORTS / "pool_b_certification" / "pool_b_variant_cap_audit_report.md")
    rows: list[dict[str, Any]] = []

    for engine in ENGINES:
        fresh = freshness_for_engine(engine, freshness)
        fresh_status = "PASS" if fresh["freshness_gate"] == "PASS" else "WARN" if "WARN" in fresh["freshness_gate"] else "FAIL" if "FAIL" in fresh["freshness_gate"] else "UNKNOWN"

        if not stats["available"]:
            split_status, split_evidence = "UNKNOWN", "Corporate action guard snapshot is missing."
            ohlcv_status, ohlcv_evidence = "UNKNOWN", "Cannot inspect OHLCV anomalies without guard snapshot."
        else:
            split_status = "WARN" if stats["corp_actions"] > 0 or stats["adjusted_verified"] == 0 else "PASS"
            split_evidence = (
                f"Guard snapshot rows={stats['rows']}; recent corporate actions={stats['corp_actions']}; "
                f"adjusted_data_verified rows={stats['adjusted_verified']}."
            )
            ohlcv_status = "WARN" if stats["warnings"] > 0 or stats["processing_errors"] > 0 or stats["extreme_jumps"] > 0 else "PASS"
            ohlcv_evidence = (
                f"DATA_OK={stats['data_ok']}; warnings={stats['warnings']}; processing_errors={stats['processing_errors']}; "
                f"extreme jump/gap rows={stats['extreme_jumps']}."
            )

        dividend_status = "WARN"
        dividend_evidence = "Adjusted-price proxy is used where available; explicit cash dividends are not booked in full-system return math."
        if engine in {"NIFTY_BENCHMARK", "GOLD_BENCHMARK", "BHARAT_BOND_BENCHMARK", "DEFENSIVE_SLEEVE"}:
            dividend_evidence = "ETF/benchmark curves inherit adjusted-price assumptions; explicit dividend cash booking is not independently verified."

        survivorship_status = "WARN"
        survivorship_evidence = "Current-universe/survivorship bias remains possible unless point-in-time universe and delisted-symbol coverage are proven."
        if engine == "HMM_REGIME_DETECTOR":
            survivorship_status = "PASS"
            survivorship_evidence = "HMM uses benchmark/regime features rather than stock-universe selection."
        elif engine == "LOW_VOL_SECTOR_ROTATION" and "survivorship" in lowvol_text.lower():
            survivorship_status = "WARN"
            survivorship_evidence = "Low-Vol certification explicitly documents current-universe/survivorship bias."
        elif engine == "POOL_B_RECOVERY" and "survivorship" in poolb_text.lower():
            survivorship_status = "WARN"
            survivorship_evidence = "Pool B certification explicitly documents current-universe/survivorship bias."

        pit_status = "PASS" if engine == "HMM_REGIME_DETECTOR" else "WARN"
        pit_evidence = "Price-derived features can be computed using past data only." if engine == "HMM_REGIME_DETECTOR" else "Point-in-time universe/sector/corporate-action certification is incomplete."
        if engine == "LOW_VOL_SECTOR_ROTATION":
            pit_status = "FAIL" if "point-in-time sector" in lowvol_text.lower() or "point_in_time" in lowvol_text.lower() else "WARN"
            pit_evidence = "Low-Vol sector constituents/metadata are not point-in-time certified."
        if engine == "FULL_SYSTEM_V0_8":
            pit_status = "WARN"
            pit_evidence = "v0.8 excludes fundamentals/valuation from return math, but inherits component universe and data assumptions."

        benchmark_status = "PASS" if engine in {"NIFTY_BENCHMARK", "GOLD_BENCHMARK"} else "WARN" if engine in {"BHARAT_BOND_BENCHMARK", "DEFENSIVE_SLEEVE", "FULL_SYSTEM_V0_8"} else "PASS"
        benchmark_evidence = "Benchmark chain available from full-system replay caches; Bharat Bond/dividend assumptions are not independently certified." if benchmark_status == "WARN" else "No benchmark-specific blocker detected for this engine."

        engine_status = "PASS"
        engine_evidence = "Engine remains eligible for current research status."
        if engine == "POOL_B_RECOVERY":
            engine_status = "WARN"
            engine_evidence = "Pool B remains WATCH_CONTINUE/research-grade; production certification blockers remain."
        elif engine == "LOW_VOL_SECTOR_ROTATION":
            engine_status = "WARN"
            engine_evidence = "Low-Vol remains WATCH-grade; daily MTM exists, but PIT constituents and corporate-action coverage are incomplete."
        elif engine == "FULL_SYSTEM_V0_8":
            engine_status = "WARN"
            engine_evidence = "v0.8 passed sanity with warnings; not paper/promoted until freshness and corporate-action guard issues are fixed."

        rows.extend(
            [
                make_row(engine, "split_handling", split_status, split_evidence, "Adjusted-data verification is not fully proven.", "Verify adjusted OHLCV against corporate-action events and manually clear recent split symbols.", str(CORP_SNAPSHOT.relative_to(ROOT))),
                make_row(engine, "dividend_handling", dividend_status, dividend_evidence, "Dividends are not explicitly booked as cash.", "Document adjusted-close total-return limitations or add dividend cashflow treatment where needed.", "reports/full_system_replay/full_system_v0_3_corporate_action_audit.csv"),
                make_row(engine, "survivorship_current_universe_bias", survivorship_status, survivorship_evidence, "Point-in-time universe/delisted-symbol coverage is incomplete.", "Add PIT universe snapshots or explicit survivorship-bias tracker before promotion.", "multiple research certification reports"),
                make_row(engine, "point_in_time_data_discipline", pit_status, pit_evidence, "PIT status cannot be fully proven for every component.", "Certify sector membership, universe membership, and corporate-action guards as of each historical date.", "reports/full_system_replay/full_system_v0_8_sanity_attribution_report.md"),
                make_row(engine, "ohlcv_quality", ohlcv_status, ohlcv_evidence, "Guard has warnings or unverified adjustment rows.", "Resolve processing errors, extreme jumps, zero/near-zero price anomalies, and manual review queue.", str(CORP_REPORT.relative_to(ROOT))),
                make_row(engine, "benchmark_integrity", benchmark_status, benchmark_evidence, "Benchmark dividend/split treatment is inherited from adjusted-price caches.", "Document NIFTY/Gold/Bharat Bond cache source and adjustment assumptions; verify Bharat Bond ticker coverage.", "reports/full_system_replay/*benchmark_cache.csv"),
                make_row(engine, "freshness_gate", fresh_status, f"Freshness gate={fresh['freshness_gate']}; stale_files={fresh['stale_files']}; latest_data_date={fresh['latest_data_date']}; reason={fresh['reason_codes']}.", "Stale files block paper-shadow promotion.", "Refresh/rebuild stale input chains and rerun research_data_freshness_rollout.py.", str(FRESHNESS_GATE.relative_to(ROOT))),
                make_row(engine, "engine_level_certification", engine_status, engine_evidence, "Engine certification is not production/paper-promotion ready where WARN/FAIL/UNKNOWN remains.", "Close all FAIL/UNKNOWN items; accept only documented WARNs for research baseline.", "reports/full_system_replay/full_system_v0_8_sanity_attribution_report.md"),
            ]
        )

    return pd.DataFrame(rows)


def build_by_engine(checklist: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for engine, group in checklist.groupby("engine", sort=False):
        statuses = group["status"].astype(str).tolist()
        overall = status_max(statuses)
        fail_count = int((group["status"] == "FAIL").sum())
        unknown_count = int((group["status"] == "UNKNOWN").sum())
        warn_count = int((group["status"] == "WARN").sum())
        critical = group[group["status"].isin(["FAIL", "UNKNOWN"])]["check_area"].tolist()
        if engine == "FULL_SYSTEM_V0_8":
            research_status = "CAN_REMAIN_RESEARCH_BASELINE_WITH_WARNINGS" if fail_count == 0 else "RESEARCH_BASELINE_REVIEW_REQUIRED"
            paper_status = "BLOCKED_UNTIL_GUARDS_PROMOTED"
        else:
            research_status = "OK_FOR_CURRENT_RESEARCH_STATUS" if overall in {"PASS", "WARN"} else "REVIEW_REQUIRED"
            paper_status = "BLOCKED" if overall != "PASS" else "ELIGIBLE_AFTER_FINAL_REVIEW"
        rows.append(
            {
                "engine": engine,
                "overall_guard_status": overall,
                "pass_count": int((group["status"] == "PASS").sum()),
                "warn_count": warn_count,
                "unknown_count": unknown_count,
                "fail_count": fail_count,
                "critical_blockers": "; ".join(critical) if critical else "",
                "research_baseline_status": research_status,
                "paper_shadow_promotion_status": paper_status,
            }
        )
    return pd.DataFrame(rows)


def build_issues(checklist: pd.DataFrame) -> pd.DataFrame:
    issues = checklist[checklist["status"].ne("PASS")].copy()
    if issues.empty:
        return issues
    issues["issue_priority"] = issues["status"].map(issue_priority)
    return issues.sort_values(["issue_priority", "engine", "check_area"]).reset_index(drop=True)


def build_promotion_summary(checklist: pd.DataFrame, by_engine: pd.DataFrame) -> pd.DataFrame:
    v08 = by_engine[by_engine["engine"] == "FULL_SYSTEM_V0_8"]
    v08_status = str(v08.iloc[0]["overall_guard_status"]) if not v08.empty else "UNKNOWN"
    v08_fail = int(v08.iloc[0]["fail_count"]) if not v08.empty else 0
    v08_unknown = int(v08.iloc[0]["unknown_count"]) if not v08.empty else 0
    can_research = v08_fail == 0
    can_paper = v08_status == "PASS" and v08_fail == 0 and v08_unknown == 0
    critical = [
        "refresh stale Pool B/full-system input chains",
        "verify adjusted OHLCV around recent split symbols",
        "document or fix explicit dividend handling",
        "add PIT universe/sector-membership evidence",
        "clear corporate-action processing errors/manual review queue",
    ]
    return pd.DataFrame(
        [
            {
                "subject": "FULL_SYSTEM_V0_8",
                "guard_status": v08_status,
                "can_remain_research_baseline": bool(can_research),
                "can_promote_to_paper_shadow": bool(can_paper),
                "paper_shadow_status": "READY" if can_paper else "BLOCKED",
                "critical_blockers": "; ".join(critical),
                "next_required_action": "Corporate Action/Data Guard promotion fixes, then Data Freshness Guard rerun.",
            }
        ]
    )


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.replace({np.nan: ""})
    headers = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in view.columns) + " |")
    return "\n".join(lines)


def write_report(checklist: pd.DataFrame, by_engine: pd.DataFrame, issues: pd.DataFrame, summary: pd.DataFrame) -> None:
    v08 = by_engine[by_engine["engine"] == "FULL_SYSTEM_V0_8"]
    v08_status = str(v08.iloc[0]["overall_guard_status"]) if not v08.empty else "UNKNOWN"
    paper = str(summary.iloc[0]["paper_shadow_status"]) if not summary.empty else "UNKNOWN"
    lines = [
        "# Corporate Action and Data Guard Promotion Checklist",
        "",
        "Documentation/audit/reporting only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Full System v0.8 guard status: **{v08_status}**.",
        f"Paper-shadow promotion status: **{paper}**.",
        "v0.8 can remain a research baseline candidate with warnings, but it should not be promoted toward paper-shadow governance until freshness, adjusted-price/corporate-action, PIT universe, and dividend assumptions are resolved or explicitly accepted.",
        "",
        "## Checklist Table",
        markdown_table(checklist, max_rows=120),
        "",
        "## Engine-Level Guard Status",
        markdown_table(by_engine),
        "",
        "## Critical Blockers",
        markdown_table(issues[issues["status"].isin(["FAIL", "UNKNOWN"])], max_rows=80),
        "",
        "## Warnings",
        markdown_table(issues[issues["status"].eq("WARN")], max_rows=80),
        "",
        "## What Is Acceptable for Research Baseline",
        "- v0.8 may remain a research baseline candidate because no production mutation occurs and sanity checks passed.",
        "- WARN items are acceptable only when clearly disclosed in reports.",
        "- UNKNOWN items must stay visible and cannot be converted into PASS without evidence.",
        "",
        "## Required Before Production/Paper Promotion",
        "- Refresh stale input chains and rerun Data Freshness Guard.",
        "- Manually clear recent split/corporate-action symbols and verify adjusted OHLCV.",
        "- Decide dividend treatment: adjusted-close proxy disclosure or explicit dividend cashflow model.",
        "- Add PIT universe/sector-membership evidence or a formal survivorship-bias tracker.",
        "- Rebuild v0.8 after guard fixes and re-run sanity/cost/freshness audits.",
        "",
        "## Promotion Summary",
        markdown_table(summary),
    ]
    (OUT_DIR / "corporate_action_data_guard_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_design_doc() -> None:
    path = ROOT / "docs" / "strategy_dossiers" / "CORPORATE_ACTION_DATA_GUARD_PROMOTION_CHECKLIST.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = """# Corporate Action and Data Guard Promotion Checklist

Research/documentation only. This checklist defines what must be true before a research baseline such as Full System v0.8 can move toward paper-shadow governance.

## Current Verdict

Full System v0.8 may remain a research baseline candidate, but paper-shadow promotion is blocked until data guard evidence is upgraded.

## Required Guard Areas

| Area | Promotion Requirement |
| --- | --- |
| Split handling | Adjusted OHLCV must be verified around recent split symbols; suspicious one-day jumps must be cleared. |
| Dividend handling | Either explicit dividend cashflows are modeled or adjusted-close proxy limitations are documented. |
| Survivorship/current-universe bias | Point-in-time universe and delisted-symbol coverage must be available, or bias must remain a blocker. |
| Point-in-time discipline | Features must be computed using only historical data available at the decision date. |
| OHLCV quality | Missing dates, duplicate dates, stale symbols, zero prices, and abnormal jumps must be reported and cleared. |
| Benchmark integrity | NIFTY, GoldBees, and Bharat Bond sources and adjustment assumptions must be documented. |
| Engine certification | Old Pool A, HMM, Low-Vol, Pool B, Defensive Sleeve, and Full System v0.8 must each have explicit PASS/WARN/FAIL/UNKNOWN rows. |

## Promotion Rules

- `PASS`: acceptable for promotion evidence.
- `WARN`: acceptable for research baseline only if disclosed.
- `UNKNOWN`: not acceptable for paper-shadow promotion.
- `FAIL`: blocker.

## v0.8 Gate

v0.8 requires:

- Data Freshness Guard PASS for the current v0.8 chain.
- Corporate Action/Data Guard snapshot with no unresolved processing errors or manual review blockers.
- Verified split adjustment for recent corporate-action symbols.
- PIT universe/sector-membership evidence for Low-Vol and Pool B, or explicit downgrade to research-only satellite.
- Dividend/split assumptions documented in the replay report.

## Next Implementation

Run:

```powershell
python research/corporate_action_data_guard_promotion_checklist.py
```

Outputs are written under `reports/data_integrity/`.

No live trading, broker calls, production JSON mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
"""
    path.write_text(text, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_design_doc()
    checklist = build_checklist()
    by_engine = build_by_engine(checklist)
    issues = build_issues(checklist)
    summary = build_promotion_summary(checklist, by_engine)

    checklist.to_csv(OUT_DIR / "corporate_action_data_guard_checklist.csv", index=False)
    by_engine.to_csv(OUT_DIR / "corporate_action_data_guard_by_engine.csv", index=False)
    issues.to_csv(OUT_DIR / "corporate_action_data_guard_issues.csv", index=False)
    summary.to_csv(OUT_DIR / "corporate_action_data_guard_promotion_summary.csv", index=False)
    write_report(checklist, by_engine, issues, summary)

    print("Corporate Action/Data Guard promotion checklist written.")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
