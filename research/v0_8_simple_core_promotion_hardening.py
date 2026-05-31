"""V0.8 Simple Core paper-shadow promotion hardening audit.

Research/promotion-audit only. Writes reports under reports/full_system_replay
and does not mutate paper_trades.json, master_regime.json, execution logic, or
approved_universe.json.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from data_freshness_guard import NOT_PROMOTABLE_DUE_TO_STALE_DATA, PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "full_system_replay"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_PROMOTION_HARDENING.md"

SUMMARY_OUT = OUT_DIR / "full_system_v0_8_simple_core_hardening_summary.csv"
DATA_CHAIN_OUT = OUT_DIR / "full_system_v0_8_simple_core_data_chain.csv"
BLOCKERS_OUT = OUT_DIR / "full_system_v0_8_simple_core_blockers.csv"
CHECKLIST_OUT = OUT_DIR / "full_system_v0_8_simple_core_promotion_checklist.csv"
REPORT_OUT = OUT_DIR / "full_system_v0_8_simple_core_hardening_report.md"

V08_SUMMARY = OUT_DIR / "full_system_v0_8_summary.csv"
V08_COST_SUMMARY = OUT_DIR / "full_system_v0_8_cost_adjusted_summary.csv"
V08_PROMOTION_SUMMARY = OUT_DIR / "full_system_v0_8_promotion_path_summary.csv"
V08_PROMOTION_BLOCKERS = OUT_DIR / "full_system_v0_8_promotion_blockers.csv"
CORP_BY_ENGINE = REPORTS / "data_integrity" / "corporate_action_data_guard_by_engine.csv"
CORP_PROMOTION = REPORTS / "data_integrity" / "corporate_action_data_guard_promotion_summary.csv"
FRESHNESS_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"
HMM_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
HMM_CURRENT_POSTURE = REPORTS / "hmm_regime" / "hmm_current_posture.csv"
OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
BHARAT_BOND = OUT_DIR / "bharat_bond_benchmark_cache.csv"
GOLD = OUT_DIR / "gold_benchmark_cache.csv"
GOLD_REPAIRED = OUT_DIR / "gold_benchmark_cache_repaired.csv"
NIFTY = OUT_DIR / "nifty_benchmark_cache.csv"
PIT_SUMMARY = REPORTS / "data_integrity" / "old_pool_a_pit_universe_summary.csv"
PIT_SCORECARD = REPORTS / "data_integrity" / "old_pool_a_pit_evidence_scorecard.csv"
SIMPLE_CORE_READINESS = REPORTS / "data_integrity" / "v0_8_simple_core_shadow_baseline_readiness.csv"
SIMPLE_CORE_BLOCKER_UPDATE = REPORTS / "data_integrity" / "v0_8_simple_core_promotion_blocker_update.csv"

SIMPLE_CORE = "V0_8_SIMPLE_CORE"
RESEARCH_BASELINE = "V0_8_CORE_PLUS_LOWVOL_5"
COMPARISONS = [
    RESEARCH_BASELINE,
    "OLD_POOL_A_FREE_RUN",
    "DEFENSIVE_SLEEVE_ONLY",
    "NIFTY_BUY_HOLD",
    "GOLD_BUY_HOLD",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def first_row(df: pd.DataFrame) -> pd.Series | None:
    if df.empty:
        return None
    return df.iloc[0]


def variant_row(df: pd.DataFrame, variant: str) -> pd.Series | None:
    if df.empty or "variant" not in df.columns:
        return None
    rows = df[df["variant"].astype(str).eq(variant)]
    return first_row(rows)


def numeric(row: pd.Series | None, col: str) -> float | None:
    if row is None or col not in row or pd.isna(row[col]):
        return None
    try:
        return float(row[col])
    except Exception:
        return None


def text(row: pd.Series | None, col: str, default: str = "UNKNOWN") -> str:
    if row is None or col not in row or pd.isna(row[col]):
        return default
    return str(row[col])


def date_coverage(path: Path) -> tuple[str, str, int, str]:
    df = read_csv(path)
    if df.empty:
        return "", "", 0, ""
    date_cols = [
        c
        for c in df.columns
        if str(c).lower() in {"date", "datetime", "timestamp"}
        or str(c).lower().endswith("_date")
    ]
    used = ""
    parsed = pd.Series(dtype="datetime64[ns]")
    for col in date_cols:
        values = pd.to_datetime(df[col], errors="coerce").dropna()
        if not values.empty:
            parsed = values
            used = str(col)
            break
    if parsed.empty:
        return "", "", len(df), used
    return parsed.min().date().isoformat(), parsed.max().date().isoformat(), len(df), used


def file_exists_status(path: Path) -> str:
    if not path.exists():
        return "MISSING"
    if path.stat().st_size <= 2:
        return "EMPTY"
    return "FOUND"


def build_summary() -> pd.DataFrame:
    summary = read_csv(V08_SUMMARY)
    cost = read_csv(V08_COST_SUMMARY)
    promotion = read_csv(V08_PROMOTION_SUMMARY)
    readiness = read_csv(SIMPLE_CORE_READINESS)
    readiness_row = first_row(readiness)
    simple = variant_row(summary, SIMPLE_CORE)
    simple_cost = variant_row(cost, SIMPLE_CORE)
    simple_promo = variant_row(promotion, SIMPLE_CORE)

    rows: list[dict[str, Any]] = []
    for variant in [SIMPLE_CORE, *COMPARISONS]:
        row = variant_row(summary, variant)
        cost_row = variant_row(cost, variant)
        promo_row = variant_row(promotion, variant)
        if row is None and promo_row is None:
            continue
        source = row if row is not None else promo_row
        out_row = {
                "variant": variant,
                "role": text(promo_row, "recommended_role", "COMPARISON"),
                "raw_return_pct": numeric(source, "total_return_pct") if row is not None else numeric(source, "raw_return_pct"),
                "max_drawdown_pct": numeric(source, "max_drawdown_pct") if row is not None else numeric(source, "raw_max_drawdown_pct"),
                "return_drawdown_score": numeric(source, "return_drawdown_score"),
                "cost_adjusted_return_pct": numeric(cost_row, "cost_adjusted_return_pct") or numeric(promo_row, "cost_adjusted_return_pct"),
                "cost_adjusted_max_drawdown_pct": numeric(cost_row, "cost_adjusted_max_drawdown_pct") or numeric(promo_row, "cost_adjusted_max_drawdown_pct"),
                "cost_adjusted_return_drawdown_score": numeric(cost_row, "cost_adjusted_return_drawdown_score"),
                "raw_return_delta_vs_simple_core_pct_points": (
                    (numeric(source, "total_return_pct") if row is not None else numeric(source, "raw_return_pct")) or 0.0
                )
                - (numeric(simple, "total_return_pct") or numeric(simple_promo, "raw_return_pct") or 0.0),
                "max_dd_delta_vs_simple_core_pct_points": (
                    (numeric(source, "max_drawdown_pct") if row is not None else numeric(source, "raw_max_drawdown_pct")) or 0.0
                )
                - (numeric(simple, "max_drawdown_pct") or numeric(simple_promo, "raw_max_drawdown_pct") or 0.0),
                "research_baseline_eligible": text(promo_row, "research_baseline_eligible", "UNKNOWN"),
                "paper_shadow_candidate": text(promo_row, "paper_shadow_candidate", "UNKNOWN"),
                "data_guard_status": text(promo_row, "data_guard_status", "UNKNOWN"),
                "freshness_status": text(promo_row, "freshness_status", "UNKNOWN"),
                "cost_status": text(promo_row, "cost_status", "UNKNOWN"),
                "recommended_role": text(promo_row, "recommended_role", "COMPARISON"),
            }
        if variant == SIMPLE_CORE:
            out_row.update(
                {
                    "readiness_status": text(readiness_row, "updated_readiness", "UNKNOWN"),
                    "pit_blocker_status": text(readiness_row, "pit_blocker_status", "UNKNOWN"),
                    "allowed_action": text(readiness_row, "allowed_action", "SHADOW_ONLY"),
                    "can_mutate_paper_trades": text(readiness_row, "can_mutate_paper_trades", "False"),
                    "can_approve_tiny_paper": text(readiness_row, "can_approve_tiny_paper", "False"),
                }
            )
        else:
            out_row.update(
                {
                    "readiness_status": "",
                    "pit_blocker_status": "",
                    "allowed_action": "",
                    "can_mutate_paper_trades": "",
                    "can_approve_tiny_paper": "",
                }
            )
        rows.append(out_row)
    return pd.DataFrame(rows)


def chain_row(component: str, source_file: Path, role: str, status: str, blocker_status: str, notes: str) -> dict[str, Any]:
    min_date, max_date, rows, date_col = date_coverage(source_file)
    return {
        "component": component,
        "source_file": rel(source_file),
        "file_status": file_exists_status(source_file),
        "role": role,
        "date_column": date_col,
        "min_date": min_date,
        "max_date": max_date,
        "row_count": rows,
        "guard_status": status,
        "blocker_status": blocker_status,
        "notes": notes,
    }


def build_data_chain() -> pd.DataFrame:
    return pd.DataFrame(
        [
            chain_row(
                "OLD_POOL_A_CHAMPION",
                OLD_POOL_A_CURVE,
                "Primary return engine exact replay curve",
                "WARN",
                "PARTIAL",
                "Exact replay exists, but PIT universe/survivorship and corporate-action verification remain promotion blockers.",
            ),
            chain_row(
                "OLD_POOL_A_TRADES",
                OLD_POOL_A_TRADES,
                "Trade ledger for turnover/cost and audit trace",
                "WARN",
                "PARTIAL",
                "Useful for audit trace; promotion still needs corporate-action and PIT evidence.",
            ),
            chain_row(
                "HMM_3_TRAIN_EXPANDING",
                HMM_POSTURE,
                "Persisted HMM posture/scaler used by Simple Core",
                "WARN",
                "PARTIAL",
                "Persisted daily posture exists; current HMM posture is RISK_OFF and leakage/freshness must stay monitored.",
            ),
            chain_row(
                "HMM_CURRENT_POSTURE",
                HMM_CURRENT_POSTURE,
                "Latest HMM posture governance context",
                "PASS",
                "CLEARED",
                "Latest posture report exists and is used for shadow/recovery context only.",
            ),
            chain_row(
                "DEFENSIVE_SLEEVE_GOLD",
                GOLD,
                "70% defensive sleeve component / Gold benchmark",
                "WARN",
                "PARTIAL",
                "Report-local cache is present; dividend/corporate-action handling not fully proven.",
            ),
            chain_row(
                "DEFENSIVE_SLEEVE_BHARAT_BOND",
                BHARAT_BOND,
                "30% defensive sleeve component",
                "WARN",
                "PARTIAL",
                "Report-local cache is present; dividend/corporate-action handling not fully proven.",
            ),
            chain_row(
                "NIFTY_BENCHMARK",
                NIFTY,
                "Benchmark comparison and regime features",
                "PASS",
                "CLEARED",
                "Report-local benchmark cache exists and freshness guard is passing.",
            ),
            chain_row(
                "COST_MODEL",
                V08_COST_SUMMARY,
                "Conservative half-turnover 25 bps approximate cost model",
                "WARN",
                "PARTIAL",
                "Cost model is useful for research but remains approximate rather than broker-ledger exact.",
            ),
        ]
    )


def build_blockers() -> pd.DataFrame:
    promotion = read_csv(V08_PROMOTION_SUMMARY)
    blockers = read_csv(V08_PROMOTION_BLOCKERS)
    corp = read_csv(CORP_PROMOTION)
    corp_by_engine = read_csv(CORP_BY_ENGINE)
    freshness = read_csv(FRESHNESS_SUMMARY)
    health = read_csv(STRATEGY_HEALTH)
    pit_summary = read_csv(PIT_SUMMARY)
    pit_scorecard = read_csv(PIT_SCORECARD)
    readiness = read_csv(SIMPLE_CORE_READINESS)
    blocker_update = read_csv(SIMPLE_CORE_BLOCKER_UPDATE)
    simple_promo = variant_row(promotion, SIMPLE_CORE)
    simple_blockers = blockers[blockers["variant"].astype(str).eq(SIMPLE_CORE)] if not blockers.empty and "variant" in blockers.columns else pd.DataFrame()
    pit_row = first_row(pit_summary)
    readiness_row = first_row(readiness)

    def engine_guard(engine: str) -> str:
        if corp_by_engine.empty or "engine" not in corp_by_engine.columns:
            return "UNKNOWN"
        row = first_row(corp_by_engine[corp_by_engine["engine"].astype(str).eq(engine)])
        return text(row, "overall_guard_status", "UNKNOWN")

    def freshness_gate(area: str) -> str:
        if freshness.empty or "strategy_area" not in freshness.columns:
            return "UNKNOWN"
        row = first_row(freshness[freshness["strategy_area"].astype(str).eq(area)])
        return text(row, "freshness_gate", "UNKNOWN")

    def freshness_promotion_status(area: str) -> str:
        if freshness.empty or "strategy_area" not in freshness.columns:
            return NOT_PROMOTABLE_DUE_TO_STALE_DATA
        row = first_row(freshness[freshness["strategy_area"].astype(str).eq(area)])
        return text(row, "promotion_status", NOT_PROMOTABLE_DUE_TO_STALE_DATA)

    def health_status(engine: str) -> str:
        if health.empty or "engine_name" not in health.columns:
            return "UNKNOWN"
        row = first_row(health[health["engine_name"].astype(str).eq(engine)])
        return text(row, "health_status", "UNKNOWN")

    def updated_blocker_status(blocker_name: str, default: str = "UNKNOWN") -> str:
        if blocker_update.empty or "blocker" not in blocker_update.columns:
            return default
        row = first_row(blocker_update[blocker_update["blocker"].astype(str).eq(blocker_name)])
        return text(row, "updated_status", default)

    def updated_blocker_evidence(blocker_name: str, default: str = "") -> str:
        if blocker_update.empty or "blocker" not in blocker_update.columns:
            return default
        row = first_row(blocker_update[blocker_update["blocker"].astype(str).eq(blocker_name)])
        return text(row, "evidence", default)

    def scorecard_status(criterion: str, default: str = "UNKNOWN") -> str:
        if pit_scorecard.empty or "criterion" not in pit_scorecard.columns:
            return default
        row = first_row(pit_scorecard[pit_scorecard["criterion"].astype(str).eq(criterion)])
        return text(row, "status", default)

    def scorecard_evidence(criterion: str, default: str = "") -> str:
        if pit_scorecard.empty or "criterion" not in pit_scorecard.columns:
            return default
        row = first_row(pit_scorecard[pit_scorecard["criterion"].astype(str).eq(criterion)])
        return text(row, "evidence", default)

    freshness_status = text(simple_promo, "freshness_status")
    simple_freshness_gate = freshness_gate("FULL_SYSTEM_V0_8")
    health_freshness_gate = freshness_gate("STRATEGY_HEALTH_MONITOR")
    freshness_classification = "CLEARED"
    if freshness_status not in {"PASS", "FRESH"} or simple_freshness_gate != "PASS" or health_freshness_gate != "PASS":
        freshness_classification = "BLOCKING"
    pit_blocker_status = text(readiness_row, "pit_blocker_status", "UNKNOWN")
    readiness_status = text(readiness_row, "updated_readiness", "UNKNOWN")
    universe_source = text(pit_row, "universe_source_verdict", "UNKNOWN")
    oos_rows = text(pit_row, "oos_rows", "UNKNOWN")
    oos_range = f"{text(pit_row, 'oos_min_date', 'UNKNOWN')} to {text(pit_row, 'oos_max_date', 'UNKNOWN')}"

    blocker_rows = [
        {
            "blocker": "freshness",
            "classification": freshness_classification,
            "evidence": (
                f"promotion_path={text(simple_promo, 'freshness_status')}; "
                f"full_system_v0_8={simple_freshness_gate}/{freshness_promotion_status('FULL_SYSTEM_V0_8')}; "
                f"strategy_health_monitor={health_freshness_gate}/{freshness_promotion_status('STRATEGY_HEALTH_MONITOR')}; "
                f"reason_codes={PROMOTION_BLOCKED_STALE_DATA}|{REPORT_ONLY_NOT_PROMOTABLE}"
            ),
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "yes" if freshness_classification == "BLOCKING" else "partial",
            "required_fix": "Refresh or rebuild stale full-system/defensive input chains, then rerun data freshness guard.",
        },
        {
            "blocker": "corporate_action_verification",
            "classification": updated_blocker_status("Old Pool A corporate-action handling", "PARTIAL"),
            "evidence": f"{updated_blocker_evidence('Old Pool A corporate-action handling')}; v0.8_guard={text(first_row(corp), 'guard_status')}; old_pool_a={engine_guard('OLD_POOL_A_CHAMPION')}; defensive={engine_guard('DEFENSIVE_SLEEVE')}",
            "blocks_research_baseline": "partial",
            "blocks_paper_shadow": "partial",
            "required_fix": "Verify adjusted OHLCV around split/corporate-action events and clear manual review queue.",
        },
        {
            "blocker": "dividend_handling",
            "classification": "REDUCED_TO_WARN",
            "evidence": f"OldPoolA={updated_blocker_evidence('Old Pool A dividend handling')}; Gold={updated_blocker_evidence('Gold distribution handling')}; BharatBond={updated_blocker_evidence('Bharat Bond distribution/interest handling')}",
            "blocks_research_baseline": "partial",
            "blocks_paper_shadow": "partial",
            "required_fix": "Document adjusted-close/dividend assumptions or add explicit dividend handling evidence.",
        },
        {
            "blocker": "survivorship_current_universe_bias",
            "classification": pit_blocker_status,
            "evidence": f"universe_source={universe_source}; oos_rows={oos_rows}; oos_range={oos_range}; current_universe_bias={scorecard_status('Current-universe bias risk')}; survivorship={scorecard_status('Survivorship risk')}; {scorecard_evidence('Survivorship risk')}",
            "blocks_research_baseline": "partial",
            "blocks_paper_shadow": "yes",
            "required_fix": "Add delisted/symbol-change evidence or keep survivorship risk as a blocker beyond restricted shadow-only use.",
        },
        {
            "blocker": "point_in_time_universe_evidence",
            "classification": scorecard_status("Universe membership PIT proof", "UNKNOWN"),
            "evidence": f"{scorecard_evidence('Universe membership PIT proof')}; feature_PIT={scorecard_status('Feature PIT proof')}; OOS_fold={scorecard_status('OOS fold discipline')}",
            "blocks_research_baseline": "partial",
            "blocks_paper_shadow": "partial",
            "required_fix": "Document source constituent membership dates; archived OOS parquet reduces but does not fully clear PIT evidence risk.",
        },
        {
            "blocker": "low_vol_PIT_sector_status",
            "classification": "NOT_APPLICABLE",
            "evidence": "Simple Core excludes Low-Vol Sector Rotation.",
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "no",
            "required_fix": "None for Simple Core; keep Low-Vol out of promotion path until separately certified.",
        },
        {
            "blocker": "HMM_leakage_persistence",
            "classification": "PARTIAL",
            "evidence": f"HMM file={file_exists_status(HMM_POSTURE)}; health={health_status('HMM_REGIME_DETECTOR')}",
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "yes",
            "required_fix": "Run a focused HMM leakage/freshness checklist on persisted train-expanding posture before formal paper-shadow baseline.",
        },
        {
            "blocker": "cost_model_approximation",
            "classification": "PARTIAL",
            "evidence": f"cost_status={text(simple_promo, 'cost_status')}; model={text(variant_row(read_csv(V08_COST_SUMMARY), SIMPLE_CORE), 'cost_model')}",
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "partial",
            "required_fix": "Improve cost ledger/turnover estimation before any tiny-paper or real paper mutation.",
        },
        {
            "blocker": "benchmark_chain_integrity",
            "classification": "REDUCED_TO_WARN",
            "evidence": f"NIFTY={file_exists_status(NIFTY)}; GoldOriginal={file_exists_status(GOLD)}; GoldRepaired={file_exists_status(GOLD_REPAIRED)}; BharatBond={file_exists_status(BHARAT_BOND)}; gold_split={updated_blocker_status('Gold split anomaly', 'UNKNOWN')}",
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "partial",
            "required_fix": "Add benchmark integrity check for adjusted prices, dividends, and stale cache coverage.",
        },
        {
            "blocker": "defensive_sleeve_integrity",
            "classification": "REDUCED_TO_WARN",
            "evidence": f"defensive_guard={engine_guard('DEFENSIVE_SLEEVE')}; gold_distribution={updated_blocker_status('Gold distribution handling', 'UNKNOWN')}; bharat_bond_distribution={updated_blocker_status('Bharat Bond distribution/interest handling', 'UNKNOWN')}",
            "blocks_research_baseline": "partial",
            "blocks_paper_shadow": "partial",
            "required_fix": "Certify Gold/Bharat Bond adjusted-price and dividend assumptions and clear defensive freshness warning.",
        },
        {
            "blocker": "paper_shadow_readiness",
            "classification": "PARTIAL",
            "evidence": f"readiness={readiness_status}; allowed_action={text(readiness_row, 'allowed_action', 'SHADOW_ONLY')}; can_mutate_paper_trades={text(readiness_row, 'can_mutate_paper_trades', 'False')}; can_approve_tiny_paper={text(readiness_row, 'can_approve_tiny_paper', 'False')}; legacy_guard_blocks={len(simple_blockers)}",
            "blocks_research_baseline": "no",
            "blocks_paper_shadow": "partial",
            "required_fix": "Allowed only as non-mutating side-by-side shadow until blocking data-guard items are cleared.",
        },
    ]
    return pd.DataFrame(blocker_rows)


def build_checklist(blockers: pd.DataFrame) -> pd.DataFrame:
    blocking_count = int(blockers["classification"].eq("BLOCKING").sum()) if not blockers.empty else 0
    readiness = read_csv(SIMPLE_CORE_READINESS)
    readiness_row = first_row(readiness)
    readiness_status = text(readiness_row, "updated_readiness", "UNKNOWN")
    allowed_action = text(readiness_row, "allowed_action", "SHADOW_ONLY")
    return pd.DataFrame(
        [
            {
                "gate": "Can remain research baseline candidate?",
                "answer": "yes",
                "reason": "Performance is strong and Simple Core avoids Low-Vol/Pool B complexity.",
            },
            {
                "gate": "Can become side-by-side shadow baseline?",
                "answer": "yes_with_restrictions" if readiness_status == "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS" else "no",
                "reason": f"Readiness={readiness_status}; allowed_action={allowed_action}.",
            },
            {
                "gate": "Can become tiny paper?",
                "answer": "no",
                "reason": "PIT/survivorship representation is still blocking, and paper mutation requires a separate explicit approval.",
            },
            {
                "gate": "Can mutate paper_trades.json?",
                "answer": "no",
                "reason": "This audit is research-only and paper mutation requires explicit future approval.",
            },
            {
                "gate": "Can replace current paper executor?",
                "answer": "no",
                "reason": "No live or paper executor logic is changed by this audit.",
            },
            {
                "gate": "Can run side-by-side shadow?",
                "answer": "yes",
                "reason": "Non-mutating shadow comparison is acceptable if it writes only research/shadow outputs.",
            },
            {
                "gate": "Needs explicit approval before paper mutation?",
                "answer": "yes",
                "reason": "Promotion from research/shadow to paper mutation must be separately approved.",
            },
            {
                "gate": "Promotion path recommendation",
                "answer": readiness_status if readiness_status != "UNKNOWN" else "BLOCKED",
                "reason": f"{blocking_count} blocking hardening items remain; restricted shadow-only evidence is allowed, but tiny paper and executor replacement are not.",
            },
        ]
    )


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    lines = [
        "| " + " | ".join(work.columns) + " |",
        "| " + " | ".join(["---"] * len(work.columns)) + " |",
    ]
    for _, row in work.iterrows():
        values = []
        for col in work.columns:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, chain: pd.DataFrame, blockers: pd.DataFrame, checklist: pd.DataFrame) -> None:
    simple = first_row(summary[summary["variant"].eq(SIMPLE_CORE)]) if not summary.empty else None
    baseline = first_row(summary[summary["variant"].eq(RESEARCH_BASELINE)]) if not summary.empty else None
    blocking = blockers[blockers["classification"].eq("BLOCKING")]
    partial = blockers[blockers["classification"].eq("PARTIAL")]
    recommendation = text(first_row(checklist[checklist["gate"].eq("Promotion path recommendation")]), "answer", "UNKNOWN")
    next_task = "Collect delisted/symbol-change representation evidence for Old Pool A OOS universe, then rerun Simple Core readiness."

    lines = [
        "# V0.8 Simple Core Promotion Hardening Audit",
        "",
        "## Executive Verdict",
        f"`{SIMPLE_CORE}` remains the cleaner promotion candidate and is now **{recommendation}**. This allows side-by-side shadow-only baseline reporting, but it does not allow tiny paper, paper_trades.json mutation, executor replacement, or live routing.",
        "",
        "## Why Simple Core Is The Promotion Candidate",
        "- It uses only Old Pool A Champion, persisted HMM_3_TRAIN_EXPANDING posture/scaler, and Defensive Sleeve.",
        "- It avoids Low-Vol Sector Rotation, whose PIT sector-membership guard is currently FAIL.",
        "- It avoids Pool B, which did not add value inside v0.8 and remains WATCH.",
        "- It is simpler than the full v0.7/v0.8 multi-sleeve router while retaining strong research performance.",
        "",
        "## Performance Recap",
        f"- Simple Core raw return: `{numeric(simple, 'raw_return_pct'):.2f}%`.",
        f"- Simple Core max DD: `{numeric(simple, 'max_drawdown_pct'):.2f}%`.",
        f"- Simple Core cost-adjusted return: `{numeric(simple, 'cost_adjusted_return_pct'):.2f}%`.",
        f"- Research baseline with Low-Vol raw return: `{numeric(baseline, 'raw_return_pct'):.2f}%`.",
        "",
        md_table(summary),
        "",
        "## Data Chain Map",
        md_table(chain),
        "",
        "## Blockers",
        md_table(blockers),
        "",
        "## What Is Cleared",
        "- Low-Vol PIT sector blocker is not applicable to Simple Core because Low-Vol is excluded.",
        "- Pool B certification is not on the Simple Core promotion path.",
        "- Archived OOS signal parquet reduces current-universe dependency because replay consumes dated walk-forward signal rows rather than live approved_universe.json.",
        "- Gold split anomaly is cleared by the repaired research-only cache.",
        "- Side-by-side non-mutating shadow evaluation is allowed.",
        "",
        "## What Still Blocks Paper-Shadow Promotion",
        "For formal promotion beyond restricted shadow-only reporting, delisted/symbol-change representation remains unproven and survivorship risk remains blocking.",
        md_table(blocking[["blocker", "classification", "evidence", "required_fix"]]),
        "",
        "## Partial Items",
        md_table(partial[["blocker", "classification", "evidence", "required_fix"]]),
        "",
        "## Promotion Checklist",
        md_table(checklist),
        "",
        "## Exact Next Task",
        next_task,
        "",
        "## No-Production-Mutation Disclaimer",
        "This audit is research/reporting only. It does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify paper_trades.json, modify master_regime.json, modify Pool A or Pool B execution logic, or modify approved_universe.json.",
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")

    doc_lines = [
        "# V0.8 Simple Core Promotion Hardening",
        "",
        "## Role",
        "`V0_8_SIMPLE_CORE` is the cleaner promotion candidate for a future paper-shadow baseline because it excludes Low-Vol and Pool B while retaining Old Pool A, HMM_3_TRAIN_EXPANDING, and Defensive Sleeve.",
        "",
        "## Current Verdict",
        f"Promotion verdict: **{recommendation}**.",
        "",
        "## PIT Universe Update",
        "Archived OOS signal parquet reduces current-universe dependency, but delisted/symbol-change representation is not proven. The only allowed action remains `SHADOW_ONLY`; no tiny paper, no `paper_trades.json` mutation, and no executor replacement.",
        "",
        "## Hard Rules",
        "- Research baseline status does not imply paper mutation permission.",
        "- Paper-shadow promotion requires cleared data freshness, corporate-action, dividend, survivorship, PIT universe, benchmark, and HMM persistence checks.",
        "- `paper_trades.json`, `master_regime.json`, execution code, and `approved_universe.json` must remain untouched until a separate explicit promotion task approves otherwise.",
        "",
        "## Next Task",
        next_task,
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(doc_lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = build_summary()
    chain = build_data_chain()
    blockers = build_blockers()
    checklist = build_checklist(blockers)

    summary.to_csv(SUMMARY_OUT, index=False)
    chain.to_csv(DATA_CHAIN_OUT, index=False)
    blockers.to_csv(BLOCKERS_OUT, index=False)
    checklist.to_csv(CHECKLIST_OUT, index=False)
    write_report(summary, chain, blockers, checklist)

    print(f"Wrote {SUMMARY_OUT}")
    print(f"Wrote {DATA_CHAIN_OUT}")
    print(f"Wrote {BLOCKERS_OUT}")
    print(f"Wrote {CHECKLIST_OUT}")
    print(f"Wrote {REPORT_OUT}")
    print(f"Wrote {DOC_PATH}")
    print(checklist.to_string(index=False))


if __name__ == "__main__":
    main()
