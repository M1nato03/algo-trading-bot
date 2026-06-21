"""Validate the read-only PA52 Prospective OOS dashboard panel."""

from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "dashboard_v2.py"
MONITOR_DIR = (
    ROOT
    / "reports"
    / "strategy_arena"
    / "price_action_breakout_52w_prospective_oos_monitor"
)
OUT = ROOT / "reports" / "strategy_arena" / "dashboard_pa52_prospective_oos_panel"
READINESS_OUT = OUT / "dashboard_pa52_prospective_oos_panel_readiness.csv"
REPORT_OUT = OUT / "dashboard_pa52_prospective_oos_panel_report.md"

FILES = {
    "monitor_readiness": (
        MONITOR_DIR / "pa52_prospective_oos_monitor_readiness.csv",
        {
            "latest_available_data_date",
            "freeze_date",
            "eligible_trade_count",
            "eligible_day_count",
            "sample_status",
            "recertification_ready",
            "final_monitor_label",
            "exact_next_task",
        },
    ),
    "sample_status": (
        MONITOR_DIR / "pa52_prospective_oos_sample_status.csv",
        {
            "first_eligible_oos_date",
            "eligible_day_count",
            "eligible_trade_count",
            "sample_status",
        },
    ),
    "primary_tracking": (
        MONITOR_DIR / "pa52_prospective_oos_primary_candidate_tracking.csv",
        {"candidate_id", "eligible_trade_count", "candidate_status"},
    ),
    "router_c_tracking": (
        MONITOR_DIR / "pa52_prospective_oos_router_c_tracking.csv",
        {"candidate_id", "eligible_trade_count", "candidate_status"},
    ),
    "decision_thresholds": (
        MONITOR_DIR / "pa52_prospective_oos_decision_thresholds.csv",
        {"threshold_id", "threshold_rule", "observed_value", "threshold_met"},
    ),
}

FORBIDDEN_NAMES = {
    "paper_trades.json",
    "master_regime.json",
    "approved_universe.json",
    "dip_buyer_trades.json",
    "monthly_report.json",
    "dip_buyer_status.json",
    "portfolio_summary.json",
    "equity_history.json",
}
FORBIDDEN_PANEL_TOKENS = {
    "safe_write_json(",
    "save_json(",
    "execution_router",
    "place_order",
    "broker.",
    "paper_trader",
    "DASHBOARD_WRITE_SNAPSHOT",
}
FINAL_LABEL = "PA52_DASHBOARD_PROSPECTIVE_OOS_PANEL_READ_ONLY_READY"
HARD_WARNING = (
    "Research-only monitor. It does not authorize live trading, broker execution, "
    "tiny paper, or production routing."
)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def changed_paths() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return [
        line.strip().replace("\\", "/")
        for line in result.stdout.splitlines()
        if line.strip()
    ]


def markdown_table(frame: pd.DataFrame) -> str:
    view = frame.fillna("").astype(str)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append(
            "| "
            + " | ".join(row[column].replace("|", "/") for column in view.columns)
            + " |"
        )
    return "\n".join(lines)


def main() -> None:
    dashboard_text = DASHBOARD.read_text(encoding="utf-8")
    start = '# PA52 Prospective OOS Monitor inputs (read-only research reports).'
    panel_start = 'st.markdown("#### PA52 Prospective OOS Monitor")'
    panel_end = 'st.markdown("---")\n        readiness_row = ('
    source_updated = start in dashboard_text and panel_start in dashboard_text
    panel_source = ""
    if panel_start in dashboard_text and panel_end in dashboard_text:
        panel_source = dashboard_text.split(panel_start, 1)[1].split(panel_end, 1)[0]

    checks: list[dict[str, str]] = []
    files_ok = True
    columns_ok = True
    for name, (path, required) in FILES.items():
        frame = read_csv(path)
        missing = sorted(required - set(frame.columns))
        exists = path.exists() and path.stat().st_size > 0 and not frame.empty
        valid = exists and not missing
        files_ok &= exists
        columns_ok &= valid
        checks.append(
            {
                "check": f"source_{name}",
                "status": "PASS" if valid else "FAIL",
                "detail": (
                    f"{path.relative_to(ROOT)}; rows={len(frame)}"
                    if valid
                    else f"missing_or_invalid; missing_columns={missing}"
                ),
            }
        )

    required_cards = all(
        label in panel_source
        for label in [
            '"Latest data"',
            '"Freeze date"',
            '"First eligible"',
            '"Eligible days"',
            '"Eligible trades"',
            '"Sample status"',
            '"Recertification ready"',
            '"Final monitor label"',
        ]
    )
    required_tables = all(
        label in panel_source
        for label in [
            "Primary PA52 tracking",
            "Router C tracking",
            "Prospective OOS decision thresholds",
        ]
    )
    insufficient_warning = (
        "PA52 prospective OOS sample is insufficient" in panel_source
    )
    missing_file_behavior = (
        "python research/price_action_52w_prospective_oos_monitor.py"
        in panel_source
    )
    hard_warning_present = all(
        fragment in panel_source
        for fragment in [
            "Research-only monitor.",
            "does not authorize live trading",
            "broker ",
            "execution, tiny paper",
            "tiny paper",
            "production routing",
        ]
    )
    forbidden_tokens = sorted(
        token for token in FORBIDDEN_PANEL_TOKENS if token in panel_source
    )
    changed = changed_paths()
    forbidden_changed = [
        path
        for path in changed
        if Path(path).name in FORBIDDEN_NAMES
        or path.startswith("data_cache/")
        or path.startswith("archive/")
    ]

    checks.extend(
        [
            {
                "check": "dashboard_source_updated",
                "status": "PASS" if source_updated else "FAIL",
                "detail": "read-only PA52 prospective OOS panel is present",
            },
            {
                "check": "summary_cards_present",
                "status": "PASS" if required_cards else "FAIL",
                "detail": "eight requested summary cards",
            },
            {
                "check": "tracking_tables_present",
                "status": "PASS" if required_tables else "FAIL",
                "detail": "primary, Router C, and threshold tables",
            },
            {
                "check": "insufficient_sample_warning",
                "status": "PASS" if insufficient_warning else "FAIL",
                "detail": "visible warning when sample is insufficient",
            },
            {
                "check": "hard_warning_present",
                "status": "PASS" if hard_warning_present else "FAIL",
                "detail": HARD_WARNING,
            },
            {
                "check": "graceful_missing_file_behavior",
                "status": "PASS" if missing_file_behavior else "FAIL",
                "detail": "rebuild command is shown",
            },
            {
                "check": "panel_read_only",
                "status": "PASS" if not forbidden_tokens else "FAIL",
                "detail": "none" if not forbidden_tokens else ";".join(forbidden_tokens),
            },
            {
                "check": "forbidden_runtime_files_unchanged",
                "status": "PASS" if not forbidden_changed else "FAIL",
                "detail": "none" if not forbidden_changed else ";".join(forbidden_changed),
            },
        ]
    )
    checks_df = pd.DataFrame(checks)
    ready = bool(
        source_updated
        and files_ok
        and columns_ok
        and required_cards
        and required_tables
        and insufficient_warning
        and hard_warning_present
        and missing_file_behavior
        and not forbidden_tokens
        and not forbidden_changed
    )

    monitor = read_csv(FILES["monitor_readiness"][0])
    row = monitor.iloc[0].to_dict() if not monitor.empty else {}
    readiness = pd.DataFrame(
        [
            {
                "dashboard_source_updated": source_updated,
                "monitor_files_exist": files_ok,
                "required_columns_exist": columns_ok,
                "summary_cards_present": required_cards,
                "tracking_tables_present": required_tables,
                "insufficient_sample_warning_present": insufficient_warning,
                "graceful_missing_file_behavior": missing_file_behavior,
                "panel_read_only": not forbidden_tokens,
                "forbidden_runtime_files_modified": bool(forbidden_changed),
                "sample_status_displayed": row.get("sample_status", ""),
                "eligible_day_count_displayed": row.get("eligible_day_count", ""),
                "eligible_trade_count_displayed": row.get("eligible_trade_count", ""),
                "recertification_ready_displayed": row.get(
                    "recertification_ready", ""
                ),
                "exact_next_task": row.get("exact_next_task", ""),
                "dashboard_panel_ready": ready,
                "final_label": (
                    FINAL_LABEL
                    if ready
                    else "PA52_DASHBOARD_PROSPECTIVE_OOS_PANEL_BLOCKED"
                ),
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )

    OUT.mkdir(parents=True, exist_ok=True)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(
        f"""# PA52 Dashboard Prospective OOS Panel Readiness

Generated: {datetime.now().isoformat(timespec="seconds")}

## Verdict

`{"READY" if ready else "BLOCKED"}` — `{readiness.iloc[0]["final_label"]}`.

The Strategy Arena Registry tab contains a read-only PA52 prospective OOS
subsection backed by the five monitor CSVs.

## Validation

{markdown_table(checks_df)}

## Current sample

- Status: `{row.get("sample_status", "")}`
- Eligible days/trades: `{row.get("eligible_day_count", "")} / {row.get("eligible_trade_count", "")}`
- Recertification ready: `{row.get("recertification_ready", "")}`
- Exact next task: `{row.get("exact_next_task", "")}`

## Hard warning

{HARD_WARNING}
""",
        encoding="utf-8",
    )
    if not ready:
        failures = checks_df[checks_df["status"].eq("FAIL")]["check"].tolist()
        raise RuntimeError(f"PA52 dashboard panel readiness failed: {failures}")


if __name__ == "__main__":
    main()
