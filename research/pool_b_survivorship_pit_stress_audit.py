"""Pool B survivorship and PIT risk stress audit.

Research/risk audit only. This script stress-tests the canonical Pool B
B_RECOVERY_TREND replay against survivorship/current-universe fragility
assumptions. It does not import broker/execution modules, place orders, mutate
production JSON state, modify live Pool A/Pool B logic, or change
approved_universe.json.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"

TRADES = REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv"
POSITIONS = REPORTS / "pool_b_production_replay" / "pool_b_production_positions.csv"
EQUITY = REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
SURVIVORSHIP = OUT_DIR / "pool_b_traded_symbol_survivorship_audit.csv"
PIT_SUMMARY = OUT_DIR / "pool_b_pit_survivorship_summary.csv"
CORP_SUMMARY = OUT_DIR / "pool_b_corporate_action_manual_review_summary.csv"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"
DATA_INTEGRITY_CHECKLIST_CSV = REPORTS / "data_integrity" / "data_integrity_promotion_checklist.csv"
FRESHNESS_GATE_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"

SUMMARY_OUT = OUT_DIR / "pool_b_survivorship_pit_stress_summary.csv"
SYMBOL_CONTRIB_OUT = OUT_DIR / "pool_b_symbol_contribution_audit.csv"
TOP_WINNER_OUT = OUT_DIR / "pool_b_top_winner_removal_stress.csv"
RANDOM_OUT = OUT_DIR / "pool_b_random_symbol_removal_stress.csv"
HAIRCUT_OUT = OUT_DIR / "pool_b_return_haircut_stress.csv"
PIT_EVIDENCE_OUT = OUT_DIR / "pool_b_pit_evidence_feasibility.csv"
BLOCKER_OUT = OUT_DIR / "pool_b_survivorship_pit_blocker_update.csv"
REPORT_OUT = OUT_DIR / "pool_b_survivorship_pit_stress_report.md"
DOC_OUT = ROOT / "docs" / "strategy_dossiers" / "POOL_B_SURVIVORSHIP_PIT_STRESS_AUDIT.md"

RANDOM_SEED = 42
RANDOM_ITERATIONS = 500

PROMOTION_REQUIREMENTS = [
    "freshness clean",
    "PIT universe evidence acceptable",
    "survivorship risk reduced with evidence",
    "corporate-action risk acceptable",
    "close-execution realism addressed",
    "B_RECOVERY_TREND vs A_BASELINE production-default issue resolved",
]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def norm_symbol(value: Any) -> str:
    return str(value or "").strip().upper()


def base_symbol(symbol: str) -> str:
    sym = norm_symbol(symbol)
    for suffix in [".NS", ".BO"]:
        if sym.endswith(suffix):
            return sym[: -len(suffix)]
    return sym


def load_approved_symbols() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        obj = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    if isinstance(obj, dict):
        items = obj.keys()
        for value in obj.values():
            if isinstance(value, str):
                symbols.add(norm_symbol(value))
            elif isinstance(value, dict):
                for key in ["symbol", "ticker", "nse_symbol"]:
                    if key in value:
                        symbols.add(norm_symbol(value[key]))
    elif isinstance(obj, list):
        items = obj
    else:
        items = []
    for item in items:
        if isinstance(item, str):
            symbols.add(norm_symbol(item))
        elif isinstance(item, dict):
            for key in ["symbol", "ticker", "nse_symbol"]:
                if key in item:
                    symbols.add(norm_symbol(item[key]))
    return symbols


def prepare_equity() -> pd.DataFrame:
    eq = read_csv(EQUITY)
    if eq.empty:
        raise RuntimeError("Missing Pool B equity curve.")
    eq = eq.copy()
    eq["Date"] = pd.to_datetime(eq["Date"], errors="coerce").dt.tz_localize(None)
    eq["total_equity"] = pd.to_numeric(eq["total_equity"], errors="coerce")
    eq = eq.dropna(subset=["Date", "total_equity"]).sort_values("Date").drop_duplicates("Date", keep="last")
    return eq


def max_drawdown_pct(equity: pd.Series) -> float:
    clean = pd.to_numeric(equity, errors="coerce").dropna()
    if clean.empty:
        return np.nan
    return float((clean / clean.cummax() - 1.0).min() * 100.0)


def return_pct_from_equity(equity: pd.Series) -> float:
    clean = pd.to_numeric(equity, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def position_events(positions: pd.DataFrame, eq: pd.DataFrame) -> pd.DataFrame:
    if positions.empty:
        return pd.DataFrame(columns=["ticker", "event_date", "pnl"])
    latest = eq["Date"].max()
    rows = []
    for _, row in positions.iterrows():
        ticker = norm_symbol(row.get("ticker"))
        event_date = pd.to_datetime(row.get("exit_date"), errors="coerce")
        if pd.isna(event_date):
            event_date = latest
        rows.append(
            {
                "ticker": ticker,
                "event_date": pd.Timestamp(event_date).tz_localize(None).normalize(),
                "pnl": float(pd.to_numeric(pd.Series([row.get("pnl")]), errors="coerce").fillna(0.0).iloc[0]),
            }
        )
    return pd.DataFrame(rows)


def adjusted_equity_for_removed(eq: pd.DataFrame, events: pd.DataFrame, removed: set[str]) -> pd.Series:
    base = eq.set_index("Date")["total_equity"].copy()
    if not removed or events.empty:
        return base
    removed_events = events[events["ticker"].isin(removed)].copy()
    if removed_events.empty:
        return base
    daily = removed_events.groupby("event_date")["pnl"].sum()
    cumulative = daily.reindex(base.index, fill_value=0.0).cumsum()
    adjusted = base - cumulative
    return adjusted.clip(lower=1.0)


def build_symbol_contribution() -> pd.DataFrame:
    trades = read_csv(TRADES)
    positions = read_csv(POSITIONS)
    surv = read_csv(SURVIVORSHIP)
    approved = load_approved_symbols()
    initial = float(prepare_equity()["total_equity"].iloc[0])
    rows = []
    position_symbols = set(positions.get("ticker", pd.Series(dtype=str)).dropna().astype(str).str.upper())
    trade_symbols = set(trades.get("ticker", pd.Series(dtype=str)).dropna().astype(str).str.upper()) if not trades.empty else set()
    symbols = sorted(position_symbols | trade_symbols)
    for symbol in symbols:
        pos = positions[positions["ticker"].astype(str).str.upper().eq(symbol)].copy()
        tr = trades[trades.get("ticker", pd.Series(dtype=str)).astype(str).str.upper().eq(symbol)].copy() if not trades.empty else pd.DataFrame()
        action = tr.get("action", pd.Series(dtype=str)).astype(str).str.upper() if not tr.empty else pd.Series(dtype=str)
        pnl = pd.to_numeric(pos.get("pnl", pd.Series(dtype=float)), errors="coerce").fillna(0.0)
        returns = pd.to_numeric(pos.get("pnl_pct", pd.Series(dtype=float)), errors="coerce")
        surv_row = surv[surv.get("symbol", pd.Series(dtype=str)).astype(str).str.upper().eq(symbol)] if not surv.empty else pd.DataFrame()
        risk = surv_row["survivorship_status"].iloc[0] if not surv_row.empty and "survivorship_status" in surv_row.columns else "UNKNOWN"
        rows.append(
            {
                "symbol": symbol,
                "trade_count": int(len(tr)),
                "buy_trade_count": int(action.eq("BUY").sum()) if len(action) else 0,
                "exit_trade_count": int(action.str.contains("EXIT|SELL", na=False).sum()) if len(action) else 0,
                "skip_or_diagnostic_count": int(action.str.contains("SKIP", na=False).sum()) if len(action) else 0,
                "position_count": int(len(pos)),
                "total_pnl": round(float(pnl.sum()), 2),
                "contribution_to_total_return_pct": round(float(pnl.sum()) / initial * 100.0, 4) if initial else np.nan,
                "avg_return_pct": round(float(returns.mean()), 4) if returns.notna().any() else np.nan,
                "win_rate_pct": round(float((pnl > 0).mean() * 100.0), 2) if len(pnl) else np.nan,
                "best_trade_pct": round(float(returns.max()), 4) if returns.notna().any() else np.nan,
                "worst_trade_pct": round(float(returns.min()), 4) if returns.notna().any() else np.nan,
                "current_universe_member": bool(symbol in approved or base_symbol(symbol) in approved),
                "survivorship_risk_label": risk,
            }
        )
    return pd.DataFrame(rows).sort_values("total_pnl", ascending=False)


def stress_result(eq: pd.DataFrame, events: pd.DataFrame, removed_symbols: list[str]) -> dict[str, Any]:
    adjusted = adjusted_equity_for_removed(eq, events, set(removed_symbols))
    return {
        "removed_symbols": ",".join(removed_symbols),
        "removed_symbol_count": len(removed_symbols),
        "approx_remaining_return_pct": round(return_pct_from_equity(adjusted), 2),
        "approx_max_drawdown_pct": round(max_drawdown_pct(adjusted), 2),
        "method": "APPROX_NO_REDEPLOYMENT",
    }


def build_top_winner_stress(symbols: pd.DataFrame) -> pd.DataFrame:
    eq = prepare_equity()
    events = position_events(read_csv(POSITIONS), eq)
    base_ret = return_pct_from_equity(eq["total_equity"])
    rows = []
    top = symbols.sort_values("total_pnl", ascending=False)
    for n in [1, 3, 5, 10]:
        removed = top.head(n)["symbol"].tolist()
        result = stress_result(eq, events, removed)
        result.update(
            {
                "scenario": f"REMOVE_TOP_{n}",
                "base_return_pct": round(base_ret, 2),
                "return_degradation_pct_points": round(base_ret - result["approx_remaining_return_pct"], 2),
            }
        )
        rows.append(result)
    return pd.DataFrame(rows)


def build_random_stress(symbols: pd.DataFrame) -> pd.DataFrame:
    eq = prepare_equity()
    events = position_events(read_csv(POSITIONS), eq)
    base_ret = return_pct_from_equity(eq["total_equity"])
    universe = symbols["symbol"].dropna().astype(str).tolist()
    rng = np.random.default_rng(RANDOM_SEED)
    rows = []
    for pct in [5, 10, 20, 30]:
        remove_n = max(1, int(round(len(universe) * pct / 100.0)))
        returns = []
        dds = []
        for _ in range(RANDOM_ITERATIONS):
            removed = list(rng.choice(universe, size=remove_n, replace=False))
            adjusted = adjusted_equity_for_removed(eq, events, set(removed))
            returns.append(return_pct_from_equity(adjusted))
            dds.append(max_drawdown_pct(adjusted))
        rows.append(
            {
                "scenario": f"RANDOM_REMOVE_{pct}_PCT_SYMBOLS",
                "seed": RANDOM_SEED,
                "iterations": RANDOM_ITERATIONS,
                "symbols_removed_each_run": remove_n,
                "base_return_pct": round(base_ret, 2),
                "median_remaining_return_pct": round(float(np.nanmedian(returns)), 2),
                "worst_remaining_return_pct": round(float(np.nanmin(returns)), 2),
                "best_remaining_return_pct": round(float(np.nanmax(returns)), 2),
                "median_max_drawdown_pct": round(float(np.nanmedian(dds)), 2),
                "worst_max_drawdown_pct": round(float(np.nanmin(dds)), 2),
                "method": "APPROX_NO_REDEPLOYMENT",
            }
        )
    return pd.DataFrame(rows)


def defensive_return_pct() -> tuple[float | None, str]:
    candidates = [
        REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv",
        REPORTS / "full_system_replay" / "full_system_v0_7_summary.csv",
        REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv",
    ]
    for path in candidates:
        df = read_csv(path)
        if df.empty:
            continue
        lower_cols = {c.lower(): c for c in df.columns}
        if "variant" in lower_cols and "total_return_pct" in lower_cols:
            variant_col = lower_cols["variant"]
            ret_col = lower_cols["total_return_pct"]
            block = df[df[variant_col].astype(str).str.contains("DEFENSIVE", case=False, na=False)]
            if not block.empty:
                return float(pd.to_numeric(block[ret_col], errors="coerce").dropna().iloc[0]), str(path.relative_to(ROOT))
        if "DEFENSIVE_SLEEVE_ONLY" in df.columns:
            clean = pd.to_numeric(df["DEFENSIVE_SLEEVE_ONLY"], errors="coerce").dropna()
            if len(clean) > 1:
                return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0), str(path.relative_to(ROOT))
    return None, "UNAVAILABLE"


def build_haircut_stress() -> pd.DataFrame:
    eq = prepare_equity()
    base_ret = return_pct_from_equity(eq["total_equity"])
    defensive, source = defensive_return_pct()
    rows = []
    for haircut in [10, 20, 30, 40, 50]:
        remaining = base_ret * (1.0 - haircut / 100.0)
        rows.append(
            {
                "haircut_pct": haircut,
                "base_return_pct": round(base_ret, 2),
                "haircut_remaining_return_pct": round(remaining, 2),
                "defensive_benchmark_return_pct": round(defensive, 2) if defensive is not None else "UNKNOWN",
                "defensive_benchmark_source": source,
                "beats_defensive_after_haircut": bool(remaining > defensive) if defensive is not None else "UNKNOWN",
                "method": "RETURN_ONLY_HAIRCUT",
            }
        )
    return pd.DataFrame(rows)


def build_pit_evidence() -> pd.DataFrame:
    ignored_dirs = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}
    keywords = ("universe", "signal", "snapshot", "approved", "membership", "survivorship")
    candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in ignored_dirs]
        current = Path(dirpath)
        for filename in filenames:
            path = current / filename
            rel = str(path.relative_to(ROOT)).lower()
            if any(keyword in rel for keyword in keywords):
                candidates.append(path)
    explicit = [
        ROOT / "archive" / "walk_forward_oos_signals.parquet",
        ROOT / "archive" / "universe_metadata.json",
        REPORTS / "pool_b_certification" / "pool_b_universe_source_inventory.csv",
        ROOT / "config" / "research_universe_candidates.csv",
    ]
    candidates = sorted(set(candidates + explicit), key=lambda p: str(p.relative_to(ROOT)).lower())
    rows = []
    pit_found = False
    partial_found = False
    for path in candidates:
        exists = path.exists()
        evidence_type = "MISSING"
        verdict = "NO_PIT_EVIDENCE"
        note = ""
        if exists:
            rel = str(path.relative_to(ROOT)).lower()
            name = path.name.lower()
            if "pool_b" in rel and ("universe" in name or "survivorship" in name):
                evidence_type = "POOL_B_AUDIT_EVIDENCE"
                verdict = "PARTIAL_EVIDENCE_FOUND"
                partial_found = True
                note = "Pool B audit evidence exists, but prior verdict remains current-universe-derived."
            elif "walk_forward_oos_signals" in name:
                evidence_type = "ARCHIVED_SIGNAL_FILE"
                verdict = "PARTIAL_EVIDENCE_FOUND"
                partial_found = True
                note = "Archived signal file may prove signal history for another chain, but Pool B simulator still uses current approved_universe.json."
            elif "universe_metadata" in name or "master_history" in name or "snapshot" in name:
                evidence_type = "HISTORICAL_OR_METADATA_FILE"
                verdict = "PARTIAL_EVIDENCE_FOUND"
                partial_found = True
                note = "Historical metadata exists, but Pool B membership linkage is not proven."
            elif "approved_universe" in name:
                evidence_type = "CURRENT_UNIVERSE_FILE"
                verdict = "NO_PIT_EVIDENCE_FOUND"
                note = "Current universe file is not PIT evidence."
            else:
                evidence_type = "SUPPORTING_NOT_PIT_PROOF"
                verdict = "NOT_PIT_EVIDENCE"
                note = "File name is universe/signal related, but it does not prove PIT Pool B membership."
        rows.append(
            {
                "file_path": str(path.relative_to(ROOT)) if exists else str(path.relative_to(ROOT)),
                "exists": bool(exists),
                "evidence_type": evidence_type,
                "pit_evidence_verdict": verdict,
                "note": note,
            }
        )
    overall = "PIT_EVIDENCE_FOUND" if pit_found else ("PARTIAL_EVIDENCE_FOUND" if partial_found else "NO_PIT_EVIDENCE_FOUND")
    rows.append(
        {
            "file_path": "OVERALL",
            "exists": True,
            "evidence_type": "SUMMARY",
            "pit_evidence_verdict": overall,
            "note": "No file proves Pool B replay used point-in-time universe membership; current source remains current-universe-derived.",
        }
    )
    return pd.DataFrame(rows)


def build_blockers(top: pd.DataFrame, randoms: pd.DataFrame, pit: pd.DataFrame) -> pd.DataFrame:
    top10 = top[top["scenario"].eq("REMOVE_TOP_10")]
    top10_return = float(top10["approx_remaining_return_pct"].iloc[0]) if not top10.empty else np.nan
    base = float(top["base_return_pct"].iloc[0]) if not top.empty else np.nan
    worst_random_30 = randoms[randoms["scenario"].eq("RANDOM_REMOVE_30_PCT_SYMBOLS")]
    worst_30_return = float(worst_random_30["worst_remaining_return_pct"].iloc[0]) if not worst_random_30.empty else np.nan
    pit_overall = pit[pit["file_path"].eq("OVERALL")]["pit_evidence_verdict"].iloc[0] if not pit.empty else "UNKNOWN"
    resilient = bool(top10_return > 0 and worst_30_return > 0) if not np.isnan(top10_return) and not np.isnan(worst_30_return) else False
    survivorship_status = "WATCH_BLOCKER" if resilient else "BLOCKING"
    pit_status = "WATCH_BLOCKER" if pit_overall == "PARTIAL_EVIDENCE_FOUND" else "BLOCKING"
    promotion = "BLOCKED_FOR_PROMOTION"
    return pd.DataFrame(
        [
            {
                "blocker": "survivorship_current_universe_risk",
                "status": survivorship_status,
                "evidence": f"base_return={base:.2f}; remove_top10_return={top10_return:.2f}; random30_worst_return={worst_30_return:.2f}",
                "promotion_impact": "Does not clear ACTIVE promotion; stress resilience can only reduce confidence risk to WATCH-level.",
            },
            {
                "blocker": "PIT_universe_evidence",
                "status": pit_status,
                "evidence": f"pit_evidence={pit_overall}; Pool B prior verdict remains CURRENT_UNIVERSE_DERIVED.",
                "promotion_impact": "Still blocks ACTIVE promotion.",
            },
            {
                "blocker": "close_based_replay_assumption",
                "status": "WATCH_BLOCKER",
                "evidence": "This stress audit uses canonical close-based replay outputs and does not model intraday stop/fill uncertainty.",
                "promotion_impact": "Still blocks ACTIVE promotion.",
            },
            {
                "blocker": "B_RECOVERY_TREND_research_grade_status",
                "status": "WATCH_BLOCKER",
                "evidence": "B_RECOVERY_TREND is canonical research replay; A_BASELINE remains production-faithful default.",
                "promotion_impact": "Keep Pool B WATCH and excluded from ACTIVE routing.",
            },
            {
                "blocker": "promotion_eligibility",
                "status": promotion,
                "evidence": "Pool B remains research-grade and A_BASELINE remains production-faithful default.",
                "promotion_impact": "Keep Pool B WATCH / shadow_or_tiny_paper_only.",
            },
        ]
    )


def pool_b_stress_promotion_status(
    *,
    pit_evidence_verdict: str,
    survivorship_blocker_status: str,
    stress_resilient: bool,
    current_universe_derived: bool = True,
    corporate_action_clean: bool = False,
    freshness_clean: bool = False,
    close_execution_realism_addressed: bool = False,
    recovery_trend_default_resolved: bool = False,
) -> dict[str, Any]:
    """Return the strict Pool B promotion status used by stress and checklist reports."""
    blockers: list[str] = []
    if not freshness_clean:
        blockers.append("freshness_not_clean_or_only_static_research")
    if pit_evidence_verdict != "PIT_EVIDENCE_FOUND":
        blockers.append("missing_pit_universe_evidence")
    if survivorship_blocker_status != "CLEARED":
        blockers.append("survivorship_not_cleared")
    if current_universe_derived:
        blockers.append("current_universe_derived_replay")
    if not corporate_action_clean:
        blockers.append("corporate_action_not_fully_clean")
    if not close_execution_realism_addressed:
        blockers.append("close_execution_realism_not_addressed")
    if not recovery_trend_default_resolved:
        blockers.append("b_recovery_trend_vs_a_baseline_default_unresolved")

    if blockers:
        if stress_resilient and "missing_pit_universe_evidence" in blockers:
            status = "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
        else:
            status = "WATCH_BLOCKER"
        return {
            "pool_b_status": status,
            "promotable": False,
            "research_only_not_promotable": True,
            "blockers": blockers,
        }

    return {
        "pool_b_status": "CLEARED_FOR_SEPARATE_PROMOTION_REVIEW",
        "promotable": True,
        "research_only_not_promotable": False,
        "blockers": [],
    }


def previous_pool_b_checklist_status() -> dict[str, str]:
    df = read_csv(DATA_INTEGRITY_CHECKLIST_CSV)
    if df.empty or "module" not in df.columns:
        return {
            "previous_pool_b_status": "UNKNOWN",
            "previous_pool_b_promotable": "UNKNOWN",
            "previous_pool_b_label": "UNKNOWN",
        }
    rows = df[df["module"].astype(str).eq("Pool B Recovery")]
    if rows.empty:
        return {
            "previous_pool_b_status": "UNKNOWN",
            "previous_pool_b_promotable": "UNKNOWN",
            "previous_pool_b_label": "UNKNOWN",
        }
    row = rows.iloc[0]
    return {
        "previous_pool_b_status": str(row.get("integrity_status", "UNKNOWN")),
        "previous_pool_b_promotable": str(row.get("promotable", "UNKNOWN")),
        "previous_pool_b_label": str(row.get("module_status_label", "UNKNOWN")),
    }


def pool_b_freshness_clean() -> bool:
    df = read_csv(FRESHNESS_GATE_SUMMARY)
    if df.empty or "strategy_area" not in df.columns:
        return False
    rows = df[df["strategy_area"].astype(str).eq("POOL_B_RECOVERY")]
    if rows.empty:
        return False
    row = rows.iloc[0]
    return (
        str(row.get("freshness_gate", "")).upper() == "PASS"
        and str(row.get("freshness_status", "")).upper() == "FRESH"
    )


def build_summary(symbols: pd.DataFrame, top: pd.DataFrame, randoms: pd.DataFrame, haircuts: pd.DataFrame, pit: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    eq = prepare_equity()
    base_ret = return_pct_from_equity(eq["total_equity"])
    base_dd = max_drawdown_pct(eq["total_equity"])
    top1 = top[top["scenario"].eq("REMOVE_TOP_1")].iloc[0].to_dict() if not top.empty else {}
    top10 = top[top["scenario"].eq("REMOVE_TOP_10")].iloc[0].to_dict() if not top.empty else {}
    random30 = randoms[randoms["scenario"].eq("RANDOM_REMOVE_30_PCT_SYMBOLS")].iloc[0].to_dict() if not randoms.empty else {}
    pit_overall = pit[pit["file_path"].eq("OVERALL")]["pit_evidence_verdict"].iloc[0] if not pit.empty else "UNKNOWN"
    survivorship = blockers[blockers["blocker"].eq("survivorship_current_universe_risk")]["status"].iloc[0]
    pit_status = blockers[blockers["blocker"].eq("PIT_universe_evidence")]["status"].iloc[0]
    stress_resilient = survivorship == "WATCH_BLOCKER"
    corp = read_csv(CORP_SUMMARY)
    corp_status = (
        str(corp.get("corporate_action_blocker_status", pd.Series(["UNKNOWN"])).iloc[0])
        if not corp.empty
        else "UNKNOWN"
    )
    strict_status = pool_b_stress_promotion_status(
        pit_evidence_verdict=pit_overall,
        survivorship_blocker_status=survivorship,
        stress_resilient=stress_resilient,
        current_universe_derived=True,
        corporate_action_clean=corp_status.upper() == "CLEARED",
        freshness_clean=pool_b_freshness_clean(),
        close_execution_realism_addressed=False,
        recovery_trend_default_resolved=False,
    )
    health = str(strict_status["pool_b_status"])
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_SURVIVORSHIP_PIT_STRESS_AUDIT",
                "canonical_variant": "B_RECOVERY_TREND",
                "base_return_pct": round(base_ret, 2),
                "base_max_drawdown_pct": round(base_dd, 2),
                "symbols_tested": int(len(symbols)),
                "corporate_action_materiality_status": corp_status,
                "top1_removed_return_pct": top1.get("approx_remaining_return_pct", np.nan),
                "top10_removed_return_pct": top10.get("approx_remaining_return_pct", np.nan),
                "random30_worst_return_pct": random30.get("worst_remaining_return_pct", np.nan),
                "pit_evidence_verdict": pit_overall,
                "survivorship_blocker_status": survivorship,
                "pit_blocker_status": pit_status,
                "updated_pool_b_health_recommendation": health,
                "data_integrity_new_pool_b_status": health,
                "data_integrity_pool_b_research_only_not_promotable": bool(strict_status["research_only_not_promotable"]),
                "data_integrity_remaining_blockers": "|".join(strict_status["blockers"]),
                "pool_b_promoted_to_active": False,
                "stress_method": "APPROX_NO_REDEPLOYMENT",
                "no_production_mutation": True,
            }
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    cols = list(view.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in cols) + " |")
    return "\n".join(lines)


def build_report(summary: pd.DataFrame, symbols: pd.DataFrame, top: pd.DataFrame, randoms: pd.DataFrame, haircuts: pd.DataFrame, pit: pd.DataFrame, blockers: pd.DataFrame) -> str:
    s = summary.iloc[0].to_dict()
    previous = previous_pool_b_checklist_status()
    blocker_change = (
        "Stress resilience reduced concentration anxiety to WATCH-level, "
        "but PIT/current-universe/default-variant blockers remain promotion blocking."
    )
    remaining = [
        "freshness clean for live-like Pool B monitoring",
        "dated point-in-time Pool B universe membership",
        "survivorship evidence beyond current approved-universe survivors",
        "corporate-action evidence beyond adjusted-price/manual-review proxy",
        "close/near-close execution realism or next-open/slippage sensitivity",
        "formal resolution of B_RECOVERY_TREND versus A_BASELINE production default",
    ]
    return "\n".join(
        [
            "# Pool B Survivorship and PIT Risk Stress Audit",
            "",
            "## Executive Verdict",
            "",
            f"Updated Pool B recommendation: **{s.get('updated_pool_b_health_recommendation')}**.",
            f"PIT evidence verdict: **{s.get('pit_evidence_verdict')}**.",
            f"Survivorship blocker status: **{s.get('survivorship_blocker_status')}**.",
            "",
            "Pool B remains WATCH. This audit does not promote Pool B to ACTIVE.",
            "",
            "## PIT Evidence Found Or Not",
            "",
            md_table(pit),
            "",
            "## Symbol Concentration Findings",
            "",
            md_table(symbols.head(20)),
            "",
            "## Top-Winner Removal Stress",
            "",
            md_table(top),
            "",
            "## Random Removal Stress",
            "",
            md_table(randoms),
            "",
            "## Haircut Stress",
            "",
            md_table(haircuts),
            "",
            "## Updated Blocker Status",
            "",
            md_table(blockers),
            "",
            "## Impact on Data Integrity Promotion Checklist",
            "",
            f"- Previous Pool B status: `{previous.get('previous_pool_b_status')}` / `{previous.get('previous_pool_b_label')}`",
            f"- New Pool B stress status: `{s.get('data_integrity_new_pool_b_status')}`",
            f"- Blocker change: {blocker_change}",
            f"- Pool B remains `RESEARCH_ONLY_NOT_PROMOTABLE`: `{s.get('data_integrity_pool_b_research_only_not_promotable')}`",
            "- Exact remaining evidence needed for promotion:",
            *[f"  - {item}" for item in remaining],
            "",
            "## Method Limitations",
            "",
            "- Removal stress is `APPROX_NO_REDEPLOYMENT`: it subtracts removed-symbol PnL after each position exit/end date and does not simulate replacement trades or changed cash deployment.",
            "- Stress resilience does not prove point-in-time universe membership.",
            "- Current-universe-derived membership remains the key promotion blocker.",
            "",
            "## Exact Next Task",
            "",
            "Build a Pool B point-in-time universe reconstruction plan: locate dated universe snapshots or create an explicit current-universe-only scope with downgrade-safe governance labels.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    symbols = build_symbol_contribution()
    top = build_top_winner_stress(symbols)
    randoms = build_random_stress(symbols)
    haircuts = build_haircut_stress()
    pit = build_pit_evidence()
    blockers = build_blockers(top, randoms, pit)
    summary = build_summary(symbols, top, randoms, haircuts, pit, blockers)
    report = build_report(summary, symbols, top, randoms, haircuts, pit, blockers)

    symbols.to_csv(SYMBOL_CONTRIB_OUT, index=False)
    top.to_csv(TOP_WINNER_OUT, index=False)
    randoms.to_csv(RANDOM_OUT, index=False)
    haircuts.to_csv(HAIRCUT_OUT, index=False)
    pit.to_csv(PIT_EVIDENCE_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.parent.mkdir(parents=True, exist_ok=True)
    DOC_OUT.write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
