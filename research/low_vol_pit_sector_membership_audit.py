"""Low-Vol PIT sector membership and survivorship audit.

Research/data-integrity audit only. This script inspects Low-Vol Sector
Rotation data lineage, rebalance membership, constituent survivorship, and
promotion blockers. It does not call broker/execution modules, place orders,
mutate production JSON state, modify live Pool A/Pool B/Low-Vol logic, or
change approved_universe.json.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "sector_rotation_certification"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "LOW_VOL_PIT_SECTOR_MEMBERSHIP_AUDIT.md"

DAILY_REBALANCE = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_rebalance_log.csv"
DAILY_POSITIONS = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_positions.csv"
DAILY_SUMMARY = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_summary.csv"
REBALANCE_SUMMARY = REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_summary.csv"
CERT_SUMMARY = OUT_DIR / "low_vol_sector_certification_summary.csv"
SECTOR_TRADES = REPORTS / "sector_rotation" / "sector_rotation_trades.csv"
FUNDAMENTAL_SCORECARD = REPORTS / "fundamental_scorecard" / "fundamental_scorecard_v2.csv"
V08_SATELLITE = REPORTS / "full_system_replay" / "full_system_v0_8_satellite_contribution.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"

SUMMARY_OUT = OUT_DIR / "low_vol_pit_sector_summary.csv"
SOURCE_INVENTORY_OUT = OUT_DIR / "low_vol_sector_source_inventory.csv"
MEMBERSHIP_OUT = OUT_DIR / "low_vol_sector_membership_audit.csv"
SURVIVORSHIP_OUT = OUT_DIR / "low_vol_constituent_survivorship_audit.csv"
REBALANCE_MEMBERSHIP_OUT = OUT_DIR / "low_vol_sector_rebalance_membership_audit.csv"
BLOCKER_OUT = OUT_DIR / "low_vol_pit_sector_blocker_update.csv"
REPORT_OUT = OUT_DIR / "low_vol_pit_sector_membership_report.md"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def norm_symbol(value: Any) -> str:
    text = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
    return text


def split_semicolon(value: Any) -> list[str]:
    if pd.isna(value):
        return []
    return [item.strip() for item in str(value).split(";") if item.strip()]


def first_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {}
    return df.iloc[0].to_dict()


def load_approved_symbols() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        data = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    items = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    if isinstance(data, dict):
        symbols.update(norm_symbol(k) for k in data.keys())
    for item in items:
        if isinstance(item, str):
            symbols.add(norm_symbol(item))
        elif isinstance(item, dict):
            for key in ("symbol", "ticker", "nse_symbol"):
                if key in item:
                    symbols.add(norm_symbol(item[key]))
    return {s for s in symbols if s}


def discover_sector_history_files() -> list[Path]:
    ignored = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}
    keywords = ("sector", "constituent", "membership", "universe", "metadata")
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in ignored]
        current = Path(dirpath)
        for filename in filenames:
            rel = str((current / filename).relative_to(ROOT)).lower()
            if any(key in rel for key in keywords):
                found.append(current / filename)
    return sorted(set(found), key=lambda p: str(p.relative_to(ROOT)).lower())


def classify_source() -> tuple[str, str]:
    if FUNDAMENTAL_SCORECARD.exists():
        return (
            "STATIC_CURRENT_SECTOR_MAP",
            "Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path.",
        )
    trades = read_csv(SECTOR_TRADES)
    if not trades.empty and "sector" in trades.columns:
        return (
            "STATIC_CURRENT_SECTOR_MAP",
            "Low-Vol trade rows contain sector labels, but source is stored as static trade metadata rather than PIT sector membership.",
        )
    return ("UNKNOWN", "No sector metadata source could be proven from available files.")


def build_source_inventory() -> pd.DataFrame:
    source_verdict, source_reason = classify_source()
    rows = []
    for path, role, freshness_class in [
        (FUNDAMENTAL_SCORECARD, "STATIC_SECTOR_METADATA_SOURCE", "WEEKLY_RESEARCH"),
        (SECTOR_TRADES, "MONTHLY_LOW_VOL_TRADE_LOG_WITH_SECTOR_LABELS", "HISTORICAL_REPLAY_STATIC"),
        (DAILY_REBALANCE, "DAILY_MTM_REBALANCE_MEMBERSHIP_OUTPUT", "MONTHLY_REBALANCE"),
        (DAILY_POSITIONS, "DAILY_MTM_CONSTITUENT_POSITION_OUTPUT", "MONTHLY_REBALANCE"),
        (REBALANCE_SUMMARY, "REBALANCE_FREQUENCY_EXPERIMENT_SUMMARY", "HISTORICAL_REPLAY_STATIC"),
        (CERT_SUMMARY, "LOW_VOL_CERTIFICATION_SUMMARY", "HISTORICAL_REPLAY_STATIC"),
    ]:
        df = read_csv(path)
        date_cols = [c for c in df.columns if "date" in c.lower()] if not df.empty else []
        min_date = max_date = ""
        if date_cols:
            dates = pd.to_datetime(df[date_cols[0]], errors="coerce").dropna()
            if not dates.empty:
                min_date = dates.min().date().isoformat()
                max_date = dates.max().date().isoformat()
        rows.append(
            {
                "file_path": str(path.relative_to(ROOT)),
                "exists": path.exists(),
                "role": role,
                "rows": len(df),
                "min_date": min_date,
                "max_date": max_date,
                "expected_freshness_class": freshness_class,
                "sector_source_verdict": source_verdict,
                "source_reason": source_reason,
            }
        )
    for path in discover_sector_history_files()[:80]:
        rel = str(path.relative_to(ROOT))
        low_rel = rel.lower()
        pit_like = any(token in low_rel for token in ("history", "snapshot", "constituent", "membership"))
        rows.append(
            {
                "file_path": rel,
                "exists": True,
                "role": "PIT_EVIDENCE_CANDIDATE" if pit_like else "SUPPORTING_FILE_NOT_PIT_PROOF",
                "rows": "",
                "min_date": "",
                "max_date": "",
                "expected_freshness_class": "UNKNOWN",
                "sector_source_verdict": source_verdict,
                "source_reason": "Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership.",
            }
        )
    return pd.DataFrame(rows)


def build_rebalance_membership() -> pd.DataFrame:
    rebalances = read_csv(DAILY_REBALANCE)
    rows = []
    if rebalances.empty:
        return pd.DataFrame(
            [
                {
                    "rebalance_date": "",
                    "selected_sectors": "",
                    "selected_constituents": "",
                    "constituent_count": 0,
                    "membership_source": "UNKNOWN",
                    "membership_evidence_status": "UNKNOWN",
                }
            ]
        )
    for _, row in rebalances.iterrows():
        symbols = split_semicolon(row.get("selected_symbols"))
        sectors = split_semicolon(row.get("selected_sectors"))
        rows.append(
            {
                "period_id": row.get("period_id", ""),
                "rebalance_date": row.get("entry_date", row.get("score_date", "")),
                "score_date": row.get("score_date", ""),
                "exit_date": row.get("exit_date", ""),
                "selected_sectors": "; ".join(sectors),
                "selected_constituents": "; ".join(symbols),
                "constituent_count": len(symbols),
                "priced_constituent_count": row.get("priced_holdings", ""),
                "membership_source": "STATIC_CURRENT_SECTOR_MAP",
                "historical_membership_proven": False,
                "delisted_or_changed_symbol_observed": False,
                "membership_evidence_status": "PIT_SECTOR_NOT_PROVEN",
            }
        )
    return pd.DataFrame(rows)


def build_sector_membership_audit(rebalance_membership: pd.DataFrame) -> pd.DataFrame:
    positions = read_csv(DAILY_POSITIONS)
    trades = read_csv(SECTOR_TRADES)
    approved = load_approved_symbols()
    selected = set()
    sectors: dict[str, set[str]] = {}
    if not positions.empty and "yf_symbol" in positions.columns:
        for _, row in positions.drop_duplicates("yf_symbol").iterrows():
            sym = norm_symbol(row.get("yf_symbol"))
            selected.add(sym)
            sectors.setdefault(str(row.get("sector", "UNKNOWN")), set()).add(sym)
    elif not trades.empty and "yf_symbol" in trades.columns:
        low = trades[trades.get("variant", "").astype(str).eq("LOW_VOL_SECTOR_FILTER")] if "variant" in trades.columns else trades
        for _, row in low.drop_duplicates("yf_symbol").iterrows():
            sym = norm_symbol(row.get("yf_symbol"))
            selected.add(sym)
            sectors.setdefault(str(row.get("sector", "UNKNOWN")), set()).add(sym)
    rows = []
    for sector, symbols in sorted(sectors.items()):
        rows.append(
            {
                "sector": sector,
                "selected_constituent_count": len(symbols),
                "current_universe_members": sum(1 for s in symbols if s in approved),
                "missing_from_current_universe": "; ".join(sorted(s for s in symbols if s not in approved)),
                "rebalance_periods_using_sector": int(
                    rebalance_membership["selected_sectors"].astype(str).str.contains(sector, regex=False).sum()
                ) if not rebalance_membership.empty else 0,
                "sector_membership_source": "STATIC_CURRENT_SECTOR_MAP",
                "pit_sector_membership_status": "BLOCKING",
                "evidence_note": "Sector labels are static/current metadata; dated sector membership is not proven.",
            }
        )
    return pd.DataFrame(rows)


def build_constituent_survivorship() -> pd.DataFrame:
    positions = read_csv(DAILY_POSITIONS)
    approved = load_approved_symbols()
    if positions.empty or "yf_symbol" not in positions.columns:
        return pd.DataFrame()
    grouped = positions.copy()
    grouped["date"] = pd.to_datetime(grouped.get("date"), errors="coerce")
    rows = []
    for symbol, group in grouped.groupby("yf_symbol", sort=True):
        base = norm_symbol(symbol)
        sectors = sorted(group.get("sector", pd.Series(dtype=str)).dropna().astype(str).unique())
        rows.append(
            {
                "symbol": str(symbol),
                "base_symbol": base,
                "sector_labels_seen": "; ".join(sectors),
                "first_seen_date": group["date"].min().date().isoformat() if group["date"].notna().any() else "",
                "last_seen_date": group["date"].max().date().isoformat() if group["date"].notna().any() else "",
                "daily_position_rows": int(len(group)),
                "rebalance_period_count": int(group.get("period_id", pd.Series(dtype=int)).nunique()),
                "still_in_current_approved_universe": bool(base in approved),
                "missing_from_current_universe": bool(base not in approved),
                "sector_membership_changed_over_time": len(sectors) > 1,
                "survivorship_status": "SURVIVORSHIP_RISK_MEDIUM" if base in approved else "SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED",
                "evidence_note": "Current survivor if still in approved universe; absence of delisted representation is not proven.",
            }
        )
    return pd.DataFrame(rows)


def v08_low_vol_materiality() -> dict[str, Any]:
    satellite = read_csv(V08_SATELLITE)
    summary = read_csv(V08_SUMMARY)
    row = first_row(satellite[satellite.get("variant", pd.Series(dtype=str)).astype(str).eq("V0_8_CORE_PLUS_LOWVOL_5")]) if not satellite.empty else {}
    simple = first_row(summary[summary.get("variant", pd.Series(dtype=str)).astype(str).eq("V0_8_SIMPLE_CORE")]) if not summary.empty else {}
    lowvol = first_row(summary[summary.get("variant", pd.Series(dtype=str)).astype(str).eq("V0_8_CORE_PLUS_LOWVOL_5")]) if not summary.empty else {}
    daily = first_row(read_csv(DAILY_SUMMARY))
    return {
        "standalone_return_pct": daily.get("total_return_pct", ""),
        "standalone_max_drawdown_pct": daily.get("max_drawdown_pct", ""),
        "v0_8_simple_core_return_pct": simple.get("total_return_pct", ""),
        "v0_8_lowvol_5_return_pct": lowvol.get("total_return_pct", ""),
        "v0_8_contribution_vs_simple_core_pct_points": row.get("return_delta_vs_simple_core_pct_points", ""),
        "v0_8_drawdown_delta_vs_simple_core_pct_points": row.get("drawdown_delta_vs_simple_core_pct_points", ""),
        "materiality_verdict": "MATERIAL_RESEARCH_EDGE_BUT_NOT_PROMOTION_READY",
    }


def build_blockers() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "blocker": "PIT_sector_membership",
                "status": "BLOCKING",
                "evidence": "Low-Vol uses static/current sector metadata; no dated sector membership file is linked to rebalance dates.",
                "promotion_impact": "Blocks paper-shadow/promotion path inclusion.",
            },
            {
                "blocker": "current_universe_sector_bias",
                "status": "WATCH_BLOCKER",
                "evidence": "Sector metadata source is static/current and current-universe limitations are documented.",
                "promotion_impact": "Keep Low-Vol WATCH and research-only for v0.8 baseline.",
            },
            {
                "blocker": "constituent_survivorship_risk",
                "status": "WATCH_BLOCKER",
                "evidence": "Selected constituents are mostly/current survivors; delisted/symbol-changed representation is not proven.",
                "promotion_impact": "Blocks promotion until lifecycle evidence improves.",
            },
            {
                "blocker": "monthly_daily_curve_quality",
                "status": "CLEARED",
                "evidence": "Daily MTM reconstructed and monthly baseline validated; weekly overtrade rejected.",
                "promotion_impact": "Supports WATCH, not ACTIVE.",
            },
            {
                "blocker": "corporate_action_data_guard",
                "status": "WATCH_BLOCKER",
                "evidence": "Existing Low-Vol reports classify corporate-action/data guard as partial.",
                "promotion_impact": "Requires symbol-level guard before promotion.",
            },
            {
                "blocker": "promotion_eligibility",
                "status": "BLOCKING",
                "evidence": "PIT sector membership is not proven, so Low-Vol cannot enter promotion path despite positive v0.8 contribution.",
                "promotion_impact": "V0_8_CORE_PLUS_LOWVOL_5 remains research-only baseline.",
            },
        ]
    )


def build_summary(source_inventory: pd.DataFrame, membership: pd.DataFrame, survivorship: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    source_verdict, source_reason = classify_source()
    daily = first_row(read_csv(DAILY_SUMMARY))
    materiality = v08_low_vol_materiality()
    missing_count = int(survivorship.get("missing_from_current_universe", pd.Series(dtype=bool)).sum()) if not survivorship.empty else 0
    sector_change_count = int(survivorship.get("sector_membership_changed_over_time", pd.Series(dtype=bool)).sum()) if not survivorship.empty else 0
    return pd.DataFrame(
        [
            {
                "subject": "LOW_VOL_PIT_SECTOR_MEMBERSHIP_AUDIT",
                "sector_source_verdict": source_verdict,
                "source_reason": source_reason,
                "selected_constituents": int(survivorship["base_symbol"].nunique()) if not survivorship.empty else 0,
                "rebalance_periods": int(len(membership)),
                "missing_from_current_universe_count": missing_count,
                "sector_membership_change_count": sector_change_count,
                "standalone_return_pct": materiality["standalone_return_pct"],
                "standalone_max_drawdown_pct": materiality["standalone_max_drawdown_pct"],
                "v0_8_contribution_vs_simple_core_pct_points": materiality["v0_8_contribution_vs_simple_core_pct_points"],
                "pit_sector_blocker_status": blockers[blockers["blocker"].eq("PIT_sector_membership")]["status"].iloc[0],
                "updated_strategy_health_recommendation": "WATCH_WITH_PIT_SECTOR_WARNINGS",
                "promotion_decision": "BLOCKED_FOR_PROMOTION",
                "v0_8_core_plus_lowvol_5_status": "CURRENT_RESEARCH_BASELINE_RESEARCH_ONLY",
                "low_vol_allowed_in_promotion_path": False,
                "no_production_mutation": True,
            }
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("") if max_rows else df.fillna("")
    cols = list(view.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(summary: pd.DataFrame, source: pd.DataFrame, membership: pd.DataFrame, survivorship: pd.DataFrame, blockers: pd.DataFrame) -> str:
    s = first_row(summary)
    return "\n".join(
        [
            "# Low-Vol PIT Sector Membership Audit",
            "",
            "## Executive Verdict",
            "",
            f"Low-Vol sector source verdict: **{s.get('sector_source_verdict')}**.",
            f"PIT sector blocker status: **{s.get('pit_sector_blocker_status')}**.",
            "Low-Vol remains WATCH with PIT sector warnings and is not promotion-ready.",
            "",
            "V0_8_CORE_PLUS_LOWVOL_5 can remain a research baseline because the Low-Vol 5% satellite adds material research value, but it remains blocked from the cleaner promotion path until PIT sector membership and survivorship evidence improve.",
            "",
            "## Sector Source Verdict",
            "",
            md_table(summary),
            "",
            "## Source Inventory",
            "",
            md_table(source, 30),
            "",
            "## Rebalance Membership Findings",
            "",
            md_table(membership, 20),
            "",
            "## Survivorship/Data-Bias Findings",
            "",
            md_table(survivorship, 30),
            "",
            "## Blockers Cleared/Reduced/Remaining",
            "",
            md_table(blockers),
            "",
            "## Exact Next Task",
            "",
            "Build a dated sector membership reconstruction plan for Low-Vol: locate historical sector maps or index/industry constituent snapshots, then rerun the monthly selections with explicit PIT membership labels.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, Pool A/Pool B/Low-Vol live execution logic, or `approved_universe.json` was modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    source = build_source_inventory()
    rebalance_membership = build_rebalance_membership()
    sector_membership = build_sector_membership_audit(rebalance_membership)
    survivorship = build_constituent_survivorship()
    blockers = build_blockers()
    summary = build_summary(source, rebalance_membership, survivorship, blockers)
    report = build_report(summary, source, rebalance_membership, survivorship, blockers)

    summary.to_csv(SUMMARY_OUT, index=False)
    source.to_csv(SOURCE_INVENTORY_OUT, index=False)
    sector_membership.to_csv(MEMBERSHIP_OUT, index=False)
    survivorship.to_csv(SURVIVORSHIP_OUT, index=False)
    rebalance_membership.to_csv(REBALANCE_MEMBERSHIP_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
