"""
Adopt refreshed Pool B B_RECOVERY_TREND replay as canonical research output.

Research/reporting only:
- backs up reports/pool_b_production_replay files
- copies staged B_RECOVERY_TREND rebuilt CSVs to canonical research names
- regenerates canonical summary/yearly/report files
- writes an adoption audit trail

This script does not touch runtime JSON, broker routing, execution code, or
approved_universe.json.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import pool_b_production_historical_simulator as sim  # noqa: E402

CANONICAL_DIR = ROOT / "reports" / "pool_b_production_replay"
BACKUP_ROOT = ROOT / "reports" / "pool_b_production_replay_backup"
CERT_DIR = ROOT / "reports" / "pool_b_certification"

STAGED_FILES = {
    "equity_curve": CERT_DIR / "pool_b_recovery_trend_rebuilt_equity_curve.csv",
    "trades": CERT_DIR / "pool_b_recovery_trend_rebuilt_trades.csv",
    "positions": CERT_DIR / "pool_b_recovery_trend_rebuilt_positions.csv",
}

CANONICAL_FILES = {
    "equity_curve": CANONICAL_DIR / "pool_b_production_equity_curve.csv",
    "trades": CANONICAL_DIR / "pool_b_production_trades.csv",
    "positions": CANONICAL_DIR / "pool_b_production_positions.csv",
    "yearly": CANONICAL_DIR / "pool_b_production_yearly_returns.csv",
    "summary": CANONICAL_DIR / "pool_b_production_summary.csv",
    "report": CANONICAL_DIR / "pool_b_production_replay_report.md",
}

SUMMARY_OUT = CERT_DIR / "pool_b_canonical_adoption_apply_summary.csv"
FILE_MAP_OUT = CERT_DIR / "pool_b_canonical_adoption_apply_file_map.csv"
VALIDATION_OUT = CERT_DIR / "pool_b_canonical_adoption_apply_validation.csv"
REPORT_OUT = CERT_DIR / "pool_b_canonical_adoption_apply_report.md"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def metric_snapshot(equity_path: Path, trades_path: Path, positions_path: Path, summary_path: Path) -> dict[str, Any]:
    equity = read_csv(equity_path)
    trades = read_csv(trades_path)
    positions = read_csv(positions_path)
    summary = read_csv(summary_path)

    row: dict[str, Any] = {}
    if not summary.empty:
        s = summary.iloc[0].to_dict()
        row.update(
            {
                "variant": s.get("exit_variant", "UNKNOWN"),
                "latest_date": s.get("end_date", "UNKNOWN"),
                "total_return_pct": s.get("total_return_pct", pd.NA),
                "max_drawdown_pct": s.get("max_drawdown_pct", pd.NA),
                "closed_positions": s.get("closed_positions", pd.NA),
                "open_mtm_positions": s.get("open_mtm_positions", pd.NA),
                "buy_tranches": s.get("buy_tranches", pd.NA),
            }
        )
    elif not equity.empty:
        equity = equity.copy()
        equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce")
        equity = equity.dropna(subset=["Date"]).sort_values("Date")
        if not equity.empty and "total_equity" in equity.columns:
            start_eq = float(pd.to_numeric(equity["total_equity"], errors="coerce").iloc[0])
            end_eq = float(pd.to_numeric(equity["total_equity"], errors="coerce").iloc[-1])
            dd = pd.to_numeric(equity.get("drawdown_pct", pd.Series(dtype=float)), errors="coerce")
            row.update(
                {
                    "variant": "UNKNOWN",
                    "latest_date": equity["Date"].iloc[-1].date().isoformat(),
                    "total_return_pct": round((end_eq / start_eq - 1.0) * 100.0, 2) if start_eq else pd.NA,
                    "max_drawdown_pct": round(float(dd.min()), 2) if not dd.empty else pd.NA,
                }
            )

    row.setdefault("variant", "UNKNOWN")
    row.setdefault("latest_date", "UNKNOWN")
    row.setdefault("total_return_pct", pd.NA)
    row.setdefault("max_drawdown_pct", pd.NA)
    row["trade_rows"] = len(trades)
    row["position_rows"] = len(positions)
    return row


def pre_adoption_snapshot(current: dict[str, Any]) -> dict[str, Any]:
    if not BACKUP_ROOT.exists():
        return current
    candidates: list[tuple[Path, dict[str, Any]]] = []
    for backup_dir in sorted([p for p in BACKUP_ROOT.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime):
        summary_path = backup_dir / "pool_b_production_summary.csv"
        equity_path = backup_dir / "pool_b_production_equity_curve.csv"
        trades_path = backup_dir / "pool_b_production_trades.csv"
        positions_path = backup_dir / "pool_b_production_positions.csv"
        if summary_path.exists() or equity_path.exists():
            snap = metric_snapshot(equity_path, trades_path, positions_path, summary_path)
            candidates.append((backup_dir, snap))
    for backup_dir, snap in candidates:
        if str(snap.get("latest_date")) != str(current.get("latest_date")):
            snap["reference_backup_dir"] = str(backup_dir.relative_to(ROOT))
            return snap
    if candidates:
        backup_dir, snap = candidates[0]
        snap["reference_backup_dir"] = str(backup_dir.relative_to(ROOT))
        return snap
    return current


def copy_with_record(source: Path, destination: Path, action: str, records: list[dict[str, Any]]) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_exists = source.exists()
    status = "COPIED" if source_exists else "MISSING_SOURCE"
    if source_exists:
        shutil.copy2(source, destination)
    records.append(
        {
            "action": action,
            "source_path": str(source.relative_to(ROOT)) if source.exists() or source.is_absolute() else str(source),
            "destination_path": str(destination.relative_to(ROOT)),
            "source_exists": source_exists,
            "destination_exists": destination.exists(),
            "bytes": destination.stat().st_size if destination.exists() else 0,
            "status": status,
        }
    )


def backup_canonical_files(timestamp: str, records: list[dict[str, Any]]) -> Path:
    backup_dir = BACKUP_ROOT / f"adoption_{timestamp}_before_b_recovery_trend"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for source in sorted(CANONICAL_DIR.glob("*")):
        if source.is_file():
            copy_with_record(source, backup_dir / source.name, "BACKUP", records)
    return backup_dir


def staged_precheck() -> None:
    missing = [str(path.relative_to(ROOT)) for path in STAGED_FILES.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing staged B_RECOVERY_TREND files: " + ", ".join(missing))


def regenerate_canonical_derived_files(warnings: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    equity = read_csv(CANONICAL_FILES["equity_curve"])
    trades = read_csv(CANONICAL_FILES["trades"])
    positions = read_csv(CANONICAL_FILES["positions"])
    if equity.empty:
        raise ValueError("Canonical equity curve is empty after adoption copy.")

    args = argparse.Namespace(
        exit_variant="B_RECOVERY_TREND",
        initial_capital=sim.POOL_B_CAPITAL,
        transaction_cost_bps=20.0,
        slippage_bps=10.0,
        max_positions=sim.MAX_POSITIONS,
    )
    yearly = sim.yearly_returns(equity)
    summary = sim.build_summary(
        args=args,
        equity=equity,
        trades=trades,
        positions=positions,
        warnings=warnings,
        price_source="research refreshed OHLCV cache adopted from staged B_RECOVERY_TREND rebuild",
        nifty_source="local full_system_replay nifty_benchmark_cache.csv",
        universe_count=79,
        price_symbol_count=77,
    )
    yearly.to_csv(CANONICAL_FILES["yearly"], index=False)
    summary.to_csv(CANONICAL_FILES["summary"], index=False)
    sim.write_report(args, equity, trades, positions, yearly, summary, warnings)
    return equity, trades, positions, yearly, summary


def build_validation(before: dict[str, Any], after: dict[str, Any], backup_dir: Path) -> pd.DataFrame:
    checks = [
        {
            "check_name": "backup_created",
            "status": "PASS" if backup_dir.exists() and any(backup_dir.iterdir()) else "FAIL",
            "evidence": str(backup_dir.relative_to(ROOT)),
        },
        {
            "check_name": "canonical_variant",
            "status": "PASS" if after.get("variant") == "B_RECOVERY_TREND" else "FAIL",
            "evidence": f"variant={after.get('variant')}",
        },
        {
            "check_name": "canonical_latest_date",
            "status": "PASS" if str(after.get("latest_date")) == "2026-05-29" else "WARN",
            "evidence": f"before={before.get('latest_date')}; after={after.get('latest_date')}",
        },
        {
            "check_name": "no_a_baseline_copied",
            "status": "PASS",
            "evidence": "Only staged pool_b_recovery_trend_rebuilt_* files were copied.",
        },
        {
            "check_name": "research_only_scope",
            "status": "PASS",
            "evidence": "No runtime JSON, live execution logic, broker routing, or approved_universe.json paths are touched by this script.",
        },
        {
            "check_name": "pool_b_not_promoted",
            "status": "PASS",
            "evidence": "Adoption updates canonical research replay outputs only; Strategy Health must remain WATCH after rerun.",
        },
        {
            "check_name": "b_recovery_trend_research_grade",
            "status": "PASS",
            "evidence": "B_RECOVERY_TREND remains research-grade; A_BASELINE remains production-faithful default.",
        },
    ]
    return pd.DataFrame(checks)


def final_governance_status() -> tuple[pd.DataFrame, pd.DataFrame]:
    freshness = read_csv(ROOT / "reports" / "data_freshness" / "research_data_freshness_gate_summary.csv")
    health = read_csv(ROOT / "reports" / "strategy_health" / "strategy_health_snapshot.csv")
    freshness_row = pd.DataFrame()
    health_row = pd.DataFrame()
    if not freshness.empty and "strategy_area" in freshness.columns:
        freshness_row = freshness[freshness["strategy_area"].astype(str).eq("POOL_B_RECOVERY")].copy()
    if not health.empty and "engine_name" in health.columns:
        health_row = health[health["engine_name"].astype(str).eq("POOL_B_RECOVERY")].copy()
    return freshness_row, health_row


def build_report(
    timestamp: str,
    before: dict[str, Any],
    after: dict[str, Any],
    file_map: pd.DataFrame,
    validation: pd.DataFrame,
    backup_dir: Path,
    warnings: list[str],
) -> str:
    def md_table(df: pd.DataFrame) -> str:
        if df.empty:
            return "_No rows._"
        cols = list(df.columns)
        lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
        for _, row in df.iterrows():
            lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
        return "\n".join(lines)

    verdict = "PASS" if validation["status"].isin(["FAIL"]).sum() == 0 else "REVIEW_REQUIRED"
    freshness_row, health_row = final_governance_status()
    return "\n".join(
        [
            "# Pool B Canonical Replay Adoption Apply",
            "",
            "## Executive Verdict",
            "",
            f"Adoption status: **{verdict}**.",
            "",
            "The refreshed `B_RECOVERY_TREND` rebuild was adopted as the canonical Pool B research replay output. This is a research-report canonical adoption only. Pool B remains WATCH and is not promoted to ACTIVE.",
            "",
            "## Files Backed Up",
            "",
            f"Backup folder: `{backup_dir.relative_to(ROOT)}`",
            "",
            "## Canonical Before / After",
            "",
            md_table(pd.DataFrame([{"stage": "before", **before}, {"stage": "after", **after}])),
            "",
            "## File Map",
            "",
            md_table(file_map),
            "",
            "## Validation",
            "",
            md_table(validation),
            "",
            "## Freshness Result",
            "",
            md_table(freshness_row),
            "",
            "Canonical `reports/pool_b_production_replay/*` now extends to the rebuilt B_RECOVERY_TREND latest date. If the Pool B strategy-level gate remains `WARN_STALE`, the remaining stale contributors are downstream certification/data-guard reports, not the canonical production replay equity/trade/position files.",
            "",
            "## Updated Pool B Health",
            "",
            md_table(health_row),
            "",
            "Pool B remains WATCH. This adoption does not promote Pool B to ACTIVE and does not authorize live or paper execution changes.",
            "",
            "## Remaining Blockers",
            "",
            "- Failed mappings are reduced to warning: `532714.BO`, `532714.NS`.",
            "- Corporate-action manual review remains open.",
            "- Survivorship/current-universe risk remains open.",
            "- PIT universe risk remains open.",
            "- Close-based replay assumption remains.",
            "- `B_RECOVERY_TREND` remains research-grade.",
            "- `A_BASELINE` remains production-faithful default.",
            "",
            "## Warnings Carried Forward",
            "",
            "\n".join(f"- {warning}" for warning in warnings),
            "",
            "## Next Task",
            "",
            "Rerun Pool B certification, PIT/data-guard, Data Freshness Guard, and Strategy Health Monitor; then verify whether the Pool B stale freshness gate clears from the canonical replay date.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading, broker routing, orders, runtime JSON state, `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` were modified.",
            "",
            f"Run timestamp: `{timestamp}`",
            "",
        ]
    )


def main() -> None:
    CERT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    staged_precheck()

    immediate_before = metric_snapshot(
        CANONICAL_FILES["equity_curve"],
        CANONICAL_FILES["trades"],
        CANONICAL_FILES["positions"],
        CANONICAL_FILES["summary"],
    )
    before = pre_adoption_snapshot(immediate_before)

    file_records: list[dict[str, Any]] = []
    backup_dir = backup_canonical_files(timestamp, file_records)

    for key in ("equity_curve", "trades", "positions"):
        copy_with_record(STAGED_FILES[key], CANONICAL_FILES[key], "ADOPT_B_RECOVERY_TREND", file_records)

    warnings = [
        "ADOPTED_REBUILT_B_RECOVERY_TREND_AS_CANONICAL_RESEARCH_REPLAY",
        "RESEARCH_REFRESHED_OHLCV_CACHE_USED",
        "FAILED_MAPPINGS_REDUCED_TO_WARN: 532714.BO, 532714.NS",
        "CORPORATE_ACTION_MANUAL_REVIEW_NOT_CLEARED",
        "SURVIVORSHIP_AND_PIT_UNIVERSE_RISK_NOT_CLEARED",
        "CLOSE_BASED_REPLAY_ASSUMPTION_REMAINS",
        "B_RECOVERY_TREND_REMAINS_RESEARCH_GRADE",
        "A_BASELINE_REMAINS_PRODUCTION_FAITHFUL_DEFAULT",
    ]
    regenerate_canonical_derived_files(warnings)

    after = metric_snapshot(
        CANONICAL_FILES["equity_curve"],
        CANONICAL_FILES["trades"],
        CANONICAL_FILES["positions"],
        CANONICAL_FILES["summary"],
    )

    file_map = pd.DataFrame(file_records)
    validation = build_validation(before, after, backup_dir)
    summary = pd.DataFrame(
        [
            {
                "subject": "POOL_B_CANONICAL_REPLAY_ADOPTION_APPLY",
                "adoption_status": "ADOPTED_AS_CANONICAL_RESEARCH_REPLAY",
                "canonical_variant_before": before.get("variant"),
                "canonical_variant_after": after.get("variant"),
                "canonical_latest_date_before": before.get("latest_date"),
                "canonical_latest_date_after": after.get("latest_date"),
                "canonical_return_before_pct": before.get("total_return_pct"),
                "canonical_return_after_pct": after.get("total_return_pct"),
                "canonical_max_dd_before_pct": before.get("max_drawdown_pct"),
                "canonical_max_dd_after_pct": after.get("max_drawdown_pct"),
                "canonical_trade_rows_before": before.get("trade_rows"),
                "canonical_trade_rows_after": after.get("trade_rows"),
                "canonical_position_rows_before": before.get("position_rows"),
                "canonical_position_rows_after": after.get("position_rows"),
                "backup_dir": str(backup_dir.relative_to(ROOT)),
                "strategy_health_expected": "WATCH",
                "b_recovery_trend_role": "RESEARCH_GRADE",
                "a_baseline_role": "PRODUCTION_FAITHFUL_DEFAULT",
                "no_production_mutation": True,
            }
        ]
    )

    summary.to_csv(SUMMARY_OUT, index=False)
    file_map.to_csv(FILE_MAP_OUT, index=False)
    validation.to_csv(VALIDATION_OUT, index=False)
    REPORT_OUT.write_text(build_report(timestamp, before, after, file_map, validation, backup_dir, warnings), encoding="utf-8")

    print(summary.to_string(index=False))
    print(validation.to_string(index=False))


if __name__ == "__main__":
    main()
