"""Research-only Strategy Health Monitor v0.

Reads existing research outputs and classifies strategy engine health for
router governance. This script writes only under reports/strategy_health/ and
does not place orders, call broker/execution code, mutate production JSON
state, modify Pool A or Pool B execution, or change approved_universe.json.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data_freshness_guard import NOT_PROMOTABLE_DUE_TO_STALE_DATA, PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUTPUT_DIR = REPORTS / "strategy_health"

OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
OLD_POOL_A_SUMMARY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_summary.csv"
C466_CURVE = REPORTS / "portfolio_simulation" / "portfolio_equity_curve.csv"
C466_SUMMARY = REPORTS / "portfolio_simulation" / "portfolio_simulation_summary.csv"
FULL_SYSTEM_V04_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_4_summary.csv"
POOL_B_CURVE = REPORTS / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
SECTOR_CURVE = REPORTS / "sector_rotation" / "sector_rotation_equity_curve.csv"
LOW_VOL_DAILY_CURVE = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_equity_curve.csv"
LOW_VOL_DAILY_SUMMARY = REPORTS / "sector_rotation_daily" / "low_vol_sector_daily_summary.csv"
LOW_VOL_REBALANCE_SUMMARY = REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_summary.csv"
LOW_VOL_REBALANCE_REPORT = REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_report.md"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
GOLD_CACHE = REPORTS / "full_system_replay" / "gold_benchmark_cache.csv"
BHARAT_BOND_CACHE = REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv"
ROUTER_SWEEP = REPORTS / "full_system_replay" / "full_system_v0_4_router_sweep.csv"
FULL_SYSTEM_V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
FULL_SYSTEM_V08_COST_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
V08_PROMOTION_PATH_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_promotion_path_summary.csv"
V08_PROMOTION_BLOCKERS = REPORTS / "full_system_replay" / "full_system_v0_8_promotion_blockers.csv"
V08_SIMPLE_CORE_READINESS = REPORTS / "data_integrity" / "v0_8_simple_core_shadow_baseline_readiness.csv"
OLD_POOL_A_PIT_SUMMARY = REPORTS / "data_integrity" / "old_pool_a_pit_universe_summary.csv"
OLD_POOL_A_PIT_SCORECARD = REPORTS / "data_integrity" / "old_pool_a_pit_evidence_scorecard.csv"
HMM_TRAIN_EXPANDING_EQUITY = REPORTS / "hmm_regime" / "hmm_3_train_expanding_equity_curve.csv"
HMM_CURRENT_POSTURE = REPORTS / "hmm_regime" / "hmm_current_posture.csv"
HMM_RECOVERY_READINESS = REPORTS / "hmm_regime" / "hmm_recovery_state_readiness.csv"
HMM_VALIDATION_REPORT = REPORTS / "hmm" / "hmm_regime_detector_validation_report.json"
POOL_A_SHADOW_MONITOR_SUMMARY = REPORTS / "pool_a_activation" / "pool_a_shadow_daily_monitor_summary.csv"
POOL_A_SHADOW_MONITOR_DECISION = REPORTS / "pool_a_activation" / "pool_a_shadow_daily_monitor_decision.json"
CORP_GUARD_PROMOTION_SUMMARY = REPORTS / "data_integrity" / "corporate_action_data_guard_promotion_summary.csv"
DATA_FRESHNESS_GATE_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
CORP_GUARD_REPORT = REPORTS / "data_integrity" / "corporate_action_data_guard_report.md"
CORP_GUARD_SNAPSHOT = REPORTS / "data_integrity" / "corporate_action_data_guard_snapshot.csv"
POOL_B_CURRENT_UNIVERSE_SCOPE_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_current_universe_scope_summary.csv"
POOL_B_SURVIVORSHIP_WARNING_LABELS = REPORTS / "pool_b_certification" / "pool_b_survivorship_warning_labels.csv"
LOW_VOL_PIT_SECTOR_SUMMARY = REPORTS / "sector_rotation_certification" / "low_vol_pit_sector_summary.csv"
LOW_VOL_PIT_SECTOR_BLOCKERS = REPORTS / "sector_rotation_certification" / "low_vol_pit_sector_blocker_update.csv"

SNAPSHOT_PATH = OUTPUT_DIR / "strategy_health_snapshot.csv"
HISTORY_PATH = OUTPUT_DIR / "strategy_health_history.csv"
REPORT_PATH = OUTPUT_DIR / "strategy_health_report.md"

FRESH_BUSINESS_DAYS = 15
STALE_BUSINESS_DAYS = 30
V08_START = pd.Timestamp("2021-02-01")
V08_END = pd.Timestamp("2026-04-30")


@dataclass
class EngineRecord:
    engine_name: str
    data_available: bool
    data_quality_level: str
    actual_start: str
    actual_end: str
    row_count: int
    total_return_pct: float | None
    cagr_pct: float | None
    max_drawdown_pct: float | None
    return_drawdown_score: float | None
    trailing_1m_return_pct: float | None
    trailing_3m_return_pct: float | None
    trailing_6m_return_pct: float | None
    trailing_12m_return_pct: float | None
    latest_drawdown_pct: float | None
    benchmark_excess_vs_nifty_pct: float | None
    underperformance_streak_months: int | None
    freshness_status: str
    reason_codes: str
    health_status: str
    router_permission: str


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size <= 2:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def normalize_index(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    out = df.copy()
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=[date_col]).sort_values(date_col)
    out = out.drop_duplicates(subset=[date_col], keep="last")
    return out.set_index(date_col)


def load_curve(path: Path, date_col: str, value_cols: list[str]) -> pd.Series:
    df = read_csv_safe(path, parse_dates=[date_col])
    if df.empty or date_col not in df.columns:
        return pd.Series(dtype=float)
    df = normalize_index(df, date_col)
    value_col = next((col for col in value_cols if col in df.columns), None)
    if value_col is None:
        return pd.Series(dtype=float)
    series = pd.to_numeric(df[value_col], errors="coerce").dropna()
    series = series[series > 0]
    return series


def total_return_pct(series: pd.Series) -> float | None:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return None
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    days = (pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days
    return max(days / 365.25, 0.0)


def cagr_pct(series: pd.Series) -> float | None:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return None
    years = annualized_years(clean.index)
    if years <= 0:
        return None
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def drawdown_series(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return clean
    running_max = clean.cummax()
    return (clean / running_max - 1.0) * 100.0


def trailing_return_pct(series: pd.Series, months: int) -> float | None:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    end_date = pd.Timestamp(clean.index[-1])
    target_date = end_date - pd.DateOffset(months=months)
    prior = clean.loc[clean.index <= target_date]
    if prior.empty:
        return None
    start_value = prior.iloc[-1]
    end_value = clean.iloc[-1]
    if start_value == 0:
        return None
    return float((end_value / start_value - 1.0) * 100.0)


def monthly_returns(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype=float)
    monthly = clean.resample("ME").last().dropna()
    if len(monthly) < 2:
        return pd.Series(dtype=float)
    return monthly.pct_change().dropna() * 100.0


def underperformance_streak_months(series: pd.Series, benchmark: pd.Series) -> int | None:
    left = monthly_returns(series)
    right = monthly_returns(benchmark)
    if left.empty or right.empty:
        return None
    paired = pd.concat(
        [left.rename("engine"), right.rename("benchmark")],
        axis=1,
        sort=True,
    ).dropna()
    if paired.empty:
        return None
    streak = 0
    for _, row in paired.sort_index(ascending=False).iterrows():
        if row["engine"] < row["benchmark"]:
            streak += 1
        else:
            break
    return int(streak)


def business_days_lag(last_date: pd.Timestamp | None, as_of: pd.Timestamp) -> int | None:
    if last_date is None or pd.isna(last_date):
        return None
    if last_date >= as_of:
        return 0
    return int(np.busday_count(last_date.date(), as_of.date()))


def classify_freshness(last_date: pd.Timestamp | None, as_of: pd.Timestamp) -> str:
    lag = business_days_lag(last_date, as_of)
    if lag is None:
        return "MISSING"
    if lag <= FRESH_BUSINESS_DAYS:
        return "FRESH"
    if lag <= STALE_BUSINESS_DAYS:
        return "STALE_WARNING"
    return "STALE"


def permission_for_status(status: str) -> str:
    mapping = {
        "ACTIVE": "normal_allocation_allowed",
        "REDUCED": "capped_allocation",
        "WATCH": "shadow_or_tiny_paper_only",
        "DISABLED": "zero_allocation",
        "RESEARCH_ONLY": "reports_only",
        "ADVISOR_CANDIDATE": "research_advisor_only_no_hard_gate",
        "ADVISOR_SCALER_CANDIDATE": "research_advisor_scaler_only_no_hard_gate",
        "SHADOW_ADVISOR": "shadow_advisor_only",
        "CURRENT_RESEARCH_BASELINE": "research_baseline_not_production",
        "CLEANER_PROMOTION_CANDIDATE": "shadow_only_baseline_candidate_with_restrictions",
        "SHADOW_ONLY": "shadow_monitoring_only",
    }
    return mapping.get(status, "reports_only")


def first_row(df: pd.DataFrame) -> pd.Series | None:
    if df.empty:
        return None
    return df.iloc[0]


def blank_metric_record(
    engine_name: str,
    data_available: bool,
    data_quality_level: str,
    actual_start: str,
    actual_end: str,
    row_count: int,
    reason_codes: list[str],
    health_status: str,
    total_return: float | None = None,
    cagr: float | None = None,
    max_dd: float | None = None,
    rd_score: float | None = None,
) -> dict[str, Any]:
    return {
        "engine_name": engine_name,
        "data_available": bool(data_available),
        "data_quality_level": data_quality_level,
        "actual_start": actual_start,
        "actual_end": actual_end,
        "row_count": int(row_count),
        "total_return_pct": round(float(total_return), 4) if total_return is not None else np.nan,
        "cagr_pct": round(float(cagr), 4) if cagr is not None else np.nan,
        "max_drawdown_pct": round(float(max_dd), 4) if max_dd is not None else np.nan,
        "return_drawdown_score": round(float(rd_score), 4) if rd_score is not None else np.nan,
        "trailing_1m_return_pct": np.nan,
        "trailing_3m_return_pct": np.nan,
        "trailing_6m_return_pct": np.nan,
        "trailing_12m_return_pct": np.nan,
        "latest_drawdown_pct": np.nan,
        "benchmark_excess_vs_nifty_pct": np.nan,
        "underperformance_streak_months": np.nan,
        "freshness_status": classify_freshness(pd.Timestamp(actual_end) if actual_end else None, pd.Timestamp.today().normalize()),
        "reason_codes": "|".join(dict.fromkeys(reason_codes)),
        "health_status": health_status,
        "router_permission": permission_for_status(health_status),
    }


def load_summary_row(summary_df: pd.DataFrame, variant: str) -> pd.Series | None:
    if summary_df.empty or "variant" not in summary_df.columns:
        return None
    row = summary_df[summary_df["variant"].astype(str) == variant]
    return first_row(row)


def load_nifty_curve() -> pd.Series:
    return load_curve(NIFTY_CACHE, "Date", ["Close"])


def latest_defensive_guard_warning() -> tuple[bool, list[str]]:
    if not CORP_GUARD_SNAPSHOT.exists():
        return False, []
    df = read_csv_safe(CORP_GUARD_SNAPSHOT)
    if df.empty or "ticker" not in df.columns or "recommended_action" not in df.columns:
        return False, []
    watch_tickers = {"GOLDBEES.NS", "EBBETF0430.NS"}
    flagged = df[
        df["ticker"].astype(str).isin(watch_tickers)
        & (df["recommended_action"].astype(str) != "ALLOW")
    ]
    return (not flagged.empty), flagged["ticker"].astype(str).tolist()


def build_input_inventory() -> pd.DataFrame:
    rows = []
    for path in [
        OLD_POOL_A_CURVE,
        OLD_POOL_A_SUMMARY,
        C466_CURVE,
        C466_SUMMARY,
        FULL_SYSTEM_V04_SUMMARY,
        POOL_B_CURVE,
        SECTOR_CURVE,
        LOW_VOL_DAILY_CURVE,
        LOW_VOL_DAILY_SUMMARY,
        LOW_VOL_REBALANCE_SUMMARY,
        LOW_VOL_REBALANCE_REPORT,
        NIFTY_CACHE,
        GOLD_CACHE,
        BHARAT_BOND_CACHE,
        ROUTER_SWEEP,
        FULL_SYSTEM_V08_SUMMARY,
        FULL_SYSTEM_V08_COST_SUMMARY,
        V08_PROMOTION_PATH_SUMMARY,
        V08_PROMOTION_BLOCKERS,
        V08_SIMPLE_CORE_READINESS,
        OLD_POOL_A_PIT_SUMMARY,
        OLD_POOL_A_PIT_SCORECARD,
        HMM_TRAIN_EXPANDING_EQUITY,
        HMM_CURRENT_POSTURE,
        HMM_RECOVERY_READINESS,
        POOL_A_SHADOW_MONITOR_SUMMARY,
        POOL_A_SHADOW_MONITOR_DECISION,
        CORP_GUARD_PROMOTION_SUMMARY,
        DATA_FRESHNESS_GATE_SUMMARY,
        CORP_GUARD_REPORT,
        CORP_GUARD_SNAPSHOT,
        POOL_B_CURRENT_UNIVERSE_SCOPE_SUMMARY,
        POOL_B_SURVIVORSHIP_WARNING_LABELS,
        LOW_VOL_PIT_SECTOR_SUMMARY,
        LOW_VOL_PIT_SECTOR_BLOCKERS,
    ]:
        rows.append(
            {
                "file": str(path.relative_to(ROOT)),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            }
        )
    return pd.DataFrame(rows)


def summarize_engine(
    engine_name: str,
    curve: pd.Series,
    data_quality_level: str,
    benchmark_curve: pd.Series,
    extra_reason_codes: list[str] | None = None,
    explicit_total_return: float | None = None,
    explicit_cagr: float | None = None,
    explicit_max_dd: float | None = None,
    explicit_rd_score: float | None = None,
    explicit_benchmark_excess: float | None = None,
) -> dict[str, Any]:
    extra_reason_codes = extra_reason_codes or []
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    available = not clean.empty
    actual_start = clean.index.min().strftime("%Y-%m-%d") if available else ""
    actual_end = clean.index.max().strftime("%Y-%m-%d") if available else ""
    row_count = int(len(clean)) if available else 0
    total_return = explicit_total_return if explicit_total_return is not None else total_return_pct(clean)
    cagr = explicit_cagr if explicit_cagr is not None else cagr_pct(clean)
    dd = drawdown_series(clean)
    max_dd = explicit_max_dd if explicit_max_dd is not None else (float(dd.min()) if not dd.empty else None)
    latest_dd = float(dd.iloc[-1]) if not dd.empty else None
    rd_score = explicit_rd_score
    if rd_score is None and total_return is not None and max_dd not in (None, 0):
        rd_score = float(total_return) / abs(float(max_dd)) if float(max_dd) < 0 else None
    trailing_1m = trailing_return_pct(clean, 1)
    trailing_3m = trailing_return_pct(clean, 3)
    trailing_6m = trailing_return_pct(clean, 6)
    trailing_12m = trailing_return_pct(clean, 12)
    bench_excess = explicit_benchmark_excess
    if bench_excess is None and available and not benchmark_curve.empty:
        aligned = pd.concat([clean.rename("engine"), benchmark_curve.rename("nifty")], axis=1).dropna()
        if len(aligned) >= 2:
            bench_excess = total_return_pct(aligned["engine"]) - total_return_pct(aligned["nifty"])
    freshness = classify_freshness(clean.index.max() if available else None, pd.Timestamp.today().normalize())
    underperf = underperformance_streak_months(clean, benchmark_curve) if available and not benchmark_curve.empty else None
    reasons = list(extra_reason_codes)
    if not available:
        reasons.append("NO_DATA")
    if freshness == "STALE_WARNING":
        reasons.append("STALE_WARNING")
    if freshness == "STALE":
        reasons.append("STALE_DATA")
    return {
        "engine_name": engine_name,
        "data_available": bool(available),
        "data_quality_level": data_quality_level,
        "actual_start": actual_start,
        "actual_end": actual_end,
        "row_count": row_count,
        "total_return_pct": round(float(total_return), 4) if total_return is not None else np.nan,
        "cagr_pct": round(float(cagr), 4) if cagr is not None else np.nan,
        "max_drawdown_pct": round(float(max_dd), 4) if max_dd is not None else np.nan,
        "return_drawdown_score": round(float(rd_score), 4) if rd_score is not None else np.nan,
        "trailing_1m_return_pct": round(float(trailing_1m), 4) if trailing_1m is not None else np.nan,
        "trailing_3m_return_pct": round(float(trailing_3m), 4) if trailing_3m is not None else np.nan,
        "trailing_6m_return_pct": round(float(trailing_6m), 4) if trailing_6m is not None else np.nan,
        "trailing_12m_return_pct": round(float(trailing_12m), 4) if trailing_12m is not None else np.nan,
        "latest_drawdown_pct": round(float(latest_dd), 4) if latest_dd is not None else np.nan,
        "benchmark_excess_vs_nifty_pct": round(float(bench_excess), 4) if bench_excess is not None else np.nan,
        "underperformance_streak_months": int(underperf) if underperf is not None else np.nan,
        "freshness_status": freshness,
        "reason_codes": reasons,
    }


def classify_health(engine_name: str, metrics: dict[str, Any]) -> tuple[str, str]:
    reasons = list(metrics.get("reason_codes", []))
    data_available = bool(metrics.get("data_available", False))
    freshness = str(metrics.get("freshness_status", "MISSING"))
    quality = str(metrics.get("data_quality_level", "UNKNOWN"))
    trailing_6m = metrics.get("trailing_6m_return_pct")
    max_dd = metrics.get("max_drawdown_pct")
    benchmark_excess = metrics.get("benchmark_excess_vs_nifty_pct")

    if not data_available:
        reasons.append("DATA_UNAVAILABLE")
        status = "RESEARCH_ONLY" if engine_name.startswith("FUTURE_") else "DISABLED"
        return status, "|".join(dict.fromkeys(reasons))

    if engine_name == "OLD_POOL_A_CHAMPION":
        if freshness in {"STALE", "STALE_WARNING"}:
            reasons.append("WATCH_STALE_DATA")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        if str(quality) == "DAILY_TRUE_EXACT_REPLAY":
            reasons.append("EXACT_REPLAY_VALIDATED")
        if pd.notna(trailing_6m) and pd.notna(max_dd) and float(trailing_6m) < 0 and float(max_dd) < -25.62:
            reasons.append("NEGATIVE_6M_AND_DD_BREACH")
            return "REDUCED", "|".join(dict.fromkeys(reasons))
        return "ACTIVE", "|".join(dict.fromkeys(reasons))

    if engine_name == "DEFENSIVE_SLEEVE":
        if freshness in {"STALE", "STALE_WARNING"}:
            reasons.append("DEFENSIVE_DATA_STALE")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        if "CORPORATE_ACTION_WARNING" in reasons:
            return "WATCH", "|".join(dict.fromkeys(reasons))
        return "ACTIVE", "|".join(dict.fromkeys(reasons))

    if engine_name == "C466_CHALLENGER":
        if freshness in {"STALE", "STALE_WARNING"}:
            reasons.append("STALE_CHALLENGER_DATA")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        if pd.notna(benchmark_excess) and float(benchmark_excess) > 0 and pd.notna(max_dd) and float(max_dd) > -15:
            reasons.append("PROMISING_BUT_UNPROMOTED")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        reasons.append("CHALLENGER_NOT_PROMOTED")
        return "RESEARCH_ONLY", "|".join(dict.fromkeys(reasons))

    if engine_name == "POOL_B_RECOVERY":
        if freshness in {"STALE", "STALE_WARNING"}:
            reasons.append("STALE_POOL_B_REPLAY")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        if pd.notna(trailing_6m) and float(trailing_6m) > 0:
            reasons.append("RESEARCH_GRADE_HEALTHY")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        reasons.append("RESEARCH_GRADE_NOT_CERTIFIED")
        return "RESEARCH_ONLY", "|".join(dict.fromkeys(reasons))

    if engine_name == "LOW_VOL_SECTOR_ROTATION":
        if "DAILY_MTM_RECONSTRUCTED" in reasons and "MONTHLY_BASELINE_VALIDATED" in reasons:
            reasons.append("WATCH_NOT_ACTIVE_DUE_TO_DATA_BIAS")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        if pd.notna(trailing_6m) and float(trailing_6m) > 0:
            reasons.append("MONTHLY_CURVE_STRONG_RECENT")
            return "WATCH", "|".join(dict.fromkeys(reasons))
        reasons.append("MONTHLY_CURVE_RESEARCH_ONLY")
        return "RESEARCH_ONLY", "|".join(dict.fromkeys(reasons))

    if engine_name.startswith("FUTURE_"):
        reasons.append("FUTURE_PLACEHOLDER")
        return "RESEARCH_ONLY", "|".join(dict.fromkeys(reasons))

    reasons.append("DEFAULT_RESEARCH_ONLY")
    return "RESEARCH_ONLY", "|".join(dict.fromkeys(reasons))


def build_snapshot() -> tuple[pd.DataFrame, pd.DataFrame]:
    as_of = pd.Timestamp.today().normalize()
    nifty_curve = load_nifty_curve()
    full_summary = read_csv_safe(FULL_SYSTEM_V04_SUMMARY)
    v08_summary = read_csv_safe(FULL_SYSTEM_V08_SUMMARY)
    v08_cost_summary = read_csv_safe(FULL_SYSTEM_V08_COST_SUMMARY)
    v08_promotion_summary = read_csv_safe(V08_PROMOTION_PATH_SUMMARY)
    v08_simple_core_readiness = read_csv_safe(V08_SIMPLE_CORE_READINESS)
    old_pool_a_pit_summary = read_csv_safe(OLD_POOL_A_PIT_SUMMARY)
    old_pool_a_pit_scorecard = read_csv_safe(OLD_POOL_A_PIT_SCORECARD)
    c466_summary = read_csv_safe(C466_SUMMARY)
    old_summary = read_csv_safe(OLD_POOL_A_SUMMARY)
    hmm_posture = read_csv_safe(HMM_CURRENT_POSTURE)
    hmm_recovery = read_csv_safe(HMM_RECOVERY_READINESS)
    hmm_validation = read_json_safe(HMM_VALIDATION_REPORT)
    shadow_monitor = read_csv_safe(POOL_A_SHADOW_MONITOR_SUMMARY)
    corp_promotion = read_csv_safe(CORP_GUARD_PROMOTION_SUMMARY)
    freshness_summary = read_csv_safe(DATA_FRESHNESS_GATE_SUMMARY)
    pool_b_scope_summary = read_csv_safe(POOL_B_CURRENT_UNIVERSE_SCOPE_SUMMARY)
    pool_b_warning_labels = read_csv_safe(POOL_B_SURVIVORSHIP_WARNING_LABELS)
    low_vol_pit_summary = read_csv_safe(LOW_VOL_PIT_SECTOR_SUMMARY)
    low_vol_pit_blockers = read_csv_safe(LOW_VOL_PIT_SECTOR_BLOCKERS)
    guard_warning, guard_tickers = latest_defensive_guard_warning()
    simple_core_readiness_row = first_row(v08_simple_core_readiness)
    pit_summary_row = first_row(old_pool_a_pit_summary)

    def freshness_guard_reasons(area: str) -> tuple[list[str], bool]:
        if freshness_summary.empty or "strategy_area" not in freshness_summary.columns:
            return [f"{area}_FRESHNESS_SUMMARY_MISSING", PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE], False
        row = first_row(freshness_summary[freshness_summary["strategy_area"].astype(str).eq(area)])
        if row is None:
            return [f"{area}_FRESHNESS_ROW_MISSING", PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE], False
        gate = str(row.get("freshness_gate", "UNKNOWN"))
        status = str(row.get("freshness_status", gate))
        promotable = str(row.get("promotable", "False")).strip().lower() == "true"
        promotion_status = str(row.get("promotion_status", NOT_PROMOTABLE_DUE_TO_STALE_DATA))
        reasons = [
            f"{area}_FRESHNESS_GATE_{gate}",
            f"{area}_FRESHNESS_STATUS_{status}",
            f"{area}_PROMOTION_STATUS_{promotion_status}",
        ]
        if not promotable or gate not in {"PASS", "FRESH"}:
            reasons.extend([NOT_PROMOTABLE_DUE_TO_STALE_DATA, PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE])
            promotable = False
        return reasons, promotable

    old_curve = load_curve(OLD_POOL_A_CURVE, "Date", ["Total_Equity", "total_equity"])
    c466_curve = load_curve(C466_CURVE, "date", ["total_equity"])
    pool_b_curve = load_curve(POOL_B_CURVE, "Date", ["total_equity"])
    sector_curve = load_curve(SECTOR_CURVE, "date", ["LOW_VOL_SECTOR_FILTER"])
    low_vol_daily_curve = load_curve(LOW_VOL_DAILY_CURVE, "date", ["equity"])
    hmm_train_expanding_curve = load_curve(HMM_TRAIN_EXPANDING_EQUITY, "date", ["equity", "total_equity"])
    gold_curve = load_curve(GOLD_CACHE, "Date", ["Close"])
    bond_curve = load_curve(BHARAT_BOND_CACHE, "Date", ["Close"])

    defensive_curve = pd.Series(dtype=float)
    if not gold_curve.empty and not bond_curve.empty:
        common_index = gold_curve.index.union(bond_curve.index).sort_values()
        aligned = pd.concat(
            [
                gold_curve.reindex(common_index).ffill().rename("gold"),
                bond_curve.reindex(common_index).ffill().rename("bond"),
            ],
            axis=1,
        ).dropna()
        if not aligned.empty:
            defensive_curve = 0.70 * aligned["gold"] + 0.30 * aligned["bond"]

    records: list[dict[str, Any]] = []

    old_v04 = load_summary_row(full_summary, "OLD_POOL_A_CHAMPION_ONLY")
    old_reasons: list[str] = []
    old_summary_row = first_row(old_summary)
    if old_summary_row is not None:
        if str(old_summary_row.get("trust_label", "")) == "EXACT_REPLAY":
            old_reasons.append("EXACT_REPLAY")
    old_metrics = summarize_engine(
        "OLD_POOL_A_CHAMPION",
        old_curve,
        str(old_v04.get("data_quality", "DAILY_TRUE_EXACT_REPLAY")) if old_v04 is not None else "DAILY_TRUE_EXACT_REPLAY",
        nifty_curve,
        extra_reason_codes=old_reasons,
        explicit_total_return=float(old_v04["total_return_pct"]) if old_v04 is not None else None,
        explicit_cagr=float(old_v04["cagr_pct"]) if old_v04 is not None else None,
        explicit_max_dd=float(old_v04["max_drawdown_pct"]) if old_v04 is not None else None,
        explicit_rd_score=float(old_v04["return_drawdown_score"]) if old_v04 is not None else None,
        explicit_benchmark_excess=float(old_v04["excess_return_vs_nifty_pct"]) if old_v04 is not None else None,
    )
    status, reasons = classify_health("OLD_POOL_A_CHAMPION", old_metrics)
    old_metrics["reason_codes"] = reasons
    old_metrics["health_status"] = status
    old_metrics["router_permission"] = permission_for_status(status)
    records.append(old_metrics)

    c466_row = first_row(c466_summary)
    c466_metrics = summarize_engine(
        "C466_CHALLENGER",
        c466_curve,
        "DAILY_EVENT_RESEARCH_BACKTEST",
        nifty_curve,
        extra_reason_codes=["CHALLENGER"],
        explicit_total_return=float(c466_row["total_return_pct"]) if c466_row is not None and "total_return_pct" in c466_row else None,
        explicit_cagr=float(c466_row["cagr_pct"]) if c466_row is not None and "cagr_pct" in c466_row else None,
        explicit_max_dd=float(c466_row["max_drawdown_pct"]) if c466_row is not None and "max_drawdown_pct" in c466_row else None,
        explicit_rd_score=(float(c466_row["total_return_pct"]) / abs(float(c466_row["max_drawdown_pct"]))) if c466_row is not None and float(c466_row["max_drawdown_pct"]) != 0 else None,
        explicit_benchmark_excess=float(c466_row["total_return_pct"] - c466_row["benchmark_nifty_return_pct"]) if c466_row is not None and "benchmark_nifty_return_pct" in c466_row else None,
    )
    status, reasons = classify_health("C466_CHALLENGER", c466_metrics)
    c466_metrics["reason_codes"] = reasons
    c466_metrics["health_status"] = status
    c466_metrics["router_permission"] = permission_for_status(status)
    records.append(c466_metrics)

    pool_b_v04 = load_summary_row(full_summary, "POOL_B_RECOVERY_ONLY")
    pool_b_metrics = summarize_engine(
        "POOL_B_RECOVERY",
        pool_b_curve,
        str(pool_b_v04.get("data_quality", "DAILY_TRUE_RESEARCH_REPLAY")) if pool_b_v04 is not None else "DAILY_TRUE_RESEARCH_REPLAY",
        nifty_curve,
        extra_reason_codes=["RESEARCH_GRADE_REPLAY"],
        explicit_total_return=float(pool_b_v04["total_return_pct"]) if pool_b_v04 is not None else None,
        explicit_cagr=float(pool_b_v04["cagr_pct"]) if pool_b_v04 is not None else None,
        explicit_max_dd=float(pool_b_v04["max_drawdown_pct"]) if pool_b_v04 is not None else None,
        explicit_rd_score=float(pool_b_v04["return_drawdown_score"]) if pool_b_v04 is not None else None,
        explicit_benchmark_excess=float(pool_b_v04["excess_return_vs_nifty_pct"]) if pool_b_v04 is not None else None,
    )
    pool_b_freshness_reasons, pool_b_promotable = freshness_guard_reasons("POOL_B_RECOVERY")
    pool_b_metrics["reason_codes"].extend(pool_b_freshness_reasons)
    if not pool_b_promotable:
        pool_b_metrics["reason_codes"].append("POOL_B_STALE_WARNING")
    pool_b_scope_row = first_row(pool_b_scope_summary)
    if pool_b_scope_row is not None:
        governance_status = str(pool_b_scope_row.get("governance_status", "UNKNOWN"))
        pool_b_metrics["reason_codes"].append(f"POOL_B_GOVERNANCE_STATUS_{governance_status}")
        reason_codes = str(pool_b_scope_row.get("reason_codes", ""))
        pool_b_metrics["reason_codes"].extend([code for code in reason_codes.split("|") if code])
        tiny_status = str(pool_b_scope_row.get("tiny_paper_status", "UNKNOWN"))
        pool_b_metrics["reason_codes"].append(f"TINY_PAPER_STATUS_{tiny_status}")
        pool_b_metrics["reason_codes"].append("V0_8_SIMPLE_CORE_INCLUSION_NOT_ALLOWED")
    if not pool_b_warning_labels.empty and "label" in pool_b_warning_labels.columns:
        labels = pool_b_warning_labels["label"].dropna().astype(str).tolist()
        pool_b_metrics["reason_codes"].extend(labels)
    status, reasons = classify_health("POOL_B_RECOVERY", pool_b_metrics)
    pool_b_metrics["reason_codes"] = reasons
    pool_b_metrics["health_status"] = status
    pool_b_metrics["router_permission"] = permission_for_status(status)
    records.append(pool_b_metrics)

    sector_v04 = load_summary_row(full_summary, "LOW_VOL_SECTOR_ONLY")
    low_vol_daily_summary = read_csv_safe(LOW_VOL_DAILY_SUMMARY)
    low_vol_rebalance_summary = read_csv_safe(LOW_VOL_REBALANCE_SUMMARY)
    low_vol_daily_row = first_row(low_vol_daily_summary)
    monthly_baseline = load_summary_row(low_vol_rebalance_summary, "MONTHLY_BASELINE")
    weekly_row = load_summary_row(low_vol_rebalance_summary, "WEEKLY")
    sector_reasons = ["MONTHLY_CURVE"]
    if low_vol_daily_row is not None and not low_vol_daily_curve.empty:
        if str(low_vol_daily_row.get("daily_curve_quality_label", "")) == "DAILY_MTM_RECONSTRUCTED":
            sector_reasons.append("DAILY_MTM_RECONSTRUCTED")
        if str(low_vol_daily_row.get("recommended_health_status", "")) == "WATCH":
            sector_reasons.append("DAILY_MTM_WATCH_RECOMMENDED")
        sector_reasons.extend(["POINT_IN_TIME_CONSTITUENTS_NOT_CERTIFIED", "CURRENT_UNIVERSE_BIAS", "CORPORATE_ACTION_GUARD_PARTIAL"])
    if monthly_baseline is not None:
        sector_reasons.append("MONTHLY_BASELINE_VALIDATED")
    if weekly_row is not None:
        try:
            if float(weekly_row.get("total_return_pct", 0)) < 50 or int(weekly_row.get("whipsaw_count", 0)) > 100:
                sector_reasons.append("WEEKLY_OVERTRADE_REJECTED")
        except Exception:
            pass
    if not v08_promotion_summary.empty and "variant" in v08_promotion_summary.columns:
        v08_lowvol = v08_promotion_summary[v08_promotion_summary["variant"].astype(str).eq("V0_8_CORE_PLUS_LOWVOL_5")]
        if not v08_lowvol.empty and str(v08_lowvol.iloc[0].get("PIT_sector_status", "")).upper() == "FAIL":
            sector_reasons.extend(["LOW_VOL_PIT_SECTOR_FAIL", "PROMOTION_BLOCKED_DATA_GUARD"])
    low_vol_pit_row = first_row(low_vol_pit_summary)
    if low_vol_pit_row is not None:
        sector_reasons.extend(
            [
                f"LOW_VOL_GOVERNANCE_STATUS_{low_vol_pit_row.get('updated_strategy_health_recommendation', 'UNKNOWN')}",
                f"LOW_VOL_SECTOR_SOURCE_{low_vol_pit_row.get('sector_source_verdict', 'UNKNOWN')}",
                f"LOW_VOL_PIT_SECTOR_BLOCKER_{low_vol_pit_row.get('pit_sector_blocker_status', 'UNKNOWN')}",
                "LOW_VOL_PROMOTION_PATH_BLOCKED",
                "V0_8_CORE_PLUS_LOWVOL_5_RESEARCH_ONLY",
            ]
        )
    if not low_vol_pit_blockers.empty and "blocker" in low_vol_pit_blockers.columns:
        for _, blocker_row in low_vol_pit_blockers.iterrows():
            sector_reasons.append(
                f"{str(blocker_row.get('blocker', 'UNKNOWN')).upper()}_{str(blocker_row.get('status', 'UNKNOWN')).upper()}"
            )
    sector_curve_for_health = low_vol_daily_curve if not low_vol_daily_curve.empty else sector_curve
    sector_quality = (
        str(low_vol_daily_row.get("daily_curve_quality_label", "DAILY_MTM_RECONSTRUCTED"))
        if low_vol_daily_row is not None and not low_vol_daily_curve.empty
        else str(sector_v04.get("data_quality", "MONTHLY_TRUE")) if sector_v04 is not None else "MONTHLY_TRUE"
    )
    sector_metrics = summarize_engine(
        "LOW_VOL_SECTOR_ROTATION",
        sector_curve_for_health,
        sector_quality,
        nifty_curve,
        extra_reason_codes=sector_reasons,
        explicit_total_return=float(low_vol_daily_row["total_return_pct"]) if low_vol_daily_row is not None and "total_return_pct" in low_vol_daily_row else float(sector_v04["total_return_pct"]) if sector_v04 is not None else None,
        explicit_cagr=float(low_vol_daily_row["cagr_pct"]) if low_vol_daily_row is not None and "cagr_pct" in low_vol_daily_row else float(sector_v04["cagr_pct"]) if sector_v04 is not None else None,
        explicit_max_dd=float(low_vol_daily_row["max_drawdown_pct"]) if low_vol_daily_row is not None and "max_drawdown_pct" in low_vol_daily_row else float(sector_v04["max_drawdown_pct"]) if sector_v04 is not None else None,
        explicit_rd_score=float(low_vol_daily_row["return_drawdown_score"]) if low_vol_daily_row is not None and "return_drawdown_score" in low_vol_daily_row else float(sector_v04["return_drawdown_score"]) if sector_v04 is not None else None,
        explicit_benchmark_excess=float(sector_v04["excess_return_vs_nifty_pct"]) if sector_v04 is not None else None,
    )
    status, reasons = classify_health("LOW_VOL_SECTOR_ROTATION", sector_metrics)
    sector_metrics["reason_codes"] = reasons
    sector_metrics["health_status"] = status
    sector_metrics["router_permission"] = permission_for_status(status)
    records.append(sector_metrics)

    sleeve_v04 = load_summary_row(full_summary, "DEFENSIVE_SLEEVE_BUY_HOLD")
    sleeve_reasons = ["DEFENSIVE_ALLOCATOR"]
    if guard_warning:
        sleeve_reasons.extend(["CORPORATE_ACTION_WARNING", *guard_tickers])
    sleeve_metrics = summarize_engine(
        "DEFENSIVE_SLEEVE",
        defensive_curve,
        str(sleeve_v04.get("data_quality", "DAILY_TRUE_DEFENSIVE_SLEEVE")) if sleeve_v04 is not None else "DAILY_TRUE_DEFENSIVE_SLEEVE",
        nifty_curve,
        extra_reason_codes=sleeve_reasons,
        explicit_total_return=float(sleeve_v04["total_return_pct"]) if sleeve_v04 is not None else None,
        explicit_cagr=float(sleeve_v04["cagr_pct"]) if sleeve_v04 is not None else None,
        explicit_max_dd=float(sleeve_v04["max_drawdown_pct"]) if sleeve_v04 is not None else None,
        explicit_rd_score=float(sleeve_v04["return_drawdown_score"]) if sleeve_v04 is not None else None,
        explicit_benchmark_excess=float(sleeve_v04["excess_return_vs_nifty_pct"]) if sleeve_v04 is not None else None,
    )
    status, reasons = classify_health("DEFENSIVE_SLEEVE", sleeve_metrics)
    sleeve_metrics["reason_codes"] = reasons
    sleeve_metrics["health_status"] = status
    sleeve_metrics["router_permission"] = permission_for_status(status)
    records.append(sleeve_metrics)

    hmm_validation_decision = hmm_validation.get("decision", {}) if isinstance(hmm_validation, dict) else {}
    hmm_validation_freshness = hmm_validation.get("freshness", {}) if isinstance(hmm_validation, dict) else {}
    hmm_validation_integrity = hmm_validation.get("integrity", {}) if isinstance(hmm_validation, dict) else {}
    hmm_reasons = ["SHADOW_ONLY_VALIDATION", "HARD_GATE_BLOCKED", "NO_LIVE_EXECUTION"]
    if hmm_validation_decision:
        hmm_reasons.extend(
            [
                f"VALIDATION_ROLE_{hmm_validation_decision.get('final_role_decision', 'UNKNOWN')}",
                f"HARD_GATE_{hmm_validation_decision.get('hard_gate_status', 'HARD_GATE_BLOCKED')}",
                f"VALIDATION_FRESHNESS_{hmm_validation_freshness.get('freshness_status', 'UNKNOWN')}",
                f"VALIDATION_INTEGRITY_{hmm_validation_integrity.get('integrity_status', 'UNKNOWN')}",
            ]
        )
    hmm_freshness_reasons, hmm_freshness_promotable = freshness_guard_reasons("HMM_REGIME_DETECTOR")
    hmm_reasons.extend(hmm_freshness_reasons)
    hmm_posture_row = first_row(hmm_posture)
    hmm_recovery_row = first_row(hmm_recovery)
    if hmm_posture_row is not None:
        hmm_reasons.extend(
            [
                f"CURRENT_POSTURE_{hmm_posture_row.get('posture', 'UNKNOWN')}",
                f"SEMANTIC_{hmm_posture_row.get('semantic_label', 'UNKNOWN')}",
            ]
        )
    if hmm_recovery_row is not None:
        hmm_reasons.extend(
            [
                f"RECOVERY_STATUS_{hmm_recovery_row.get('recommended_status', 'UNKNOWN')}",
                f"RECOVERY_PROBATION_SUPPORTED_{hmm_recovery_row.get('recovery_probation_supported', 'UNKNOWN')}",
            ]
        )
    hmm_metrics = summarize_engine(
        "HMM_REGIME_DETECTOR",
        hmm_train_expanding_curve,
        "PERSISTED_DAILY_POSTURE_RESEARCH_ADVISOR",
        nifty_curve,
        extra_reason_codes=hmm_reasons,
    )
    hmm_status = str(hmm_validation_decision.get("final_role_decision", "")).strip() or "SHADOW_ONLY"
    if hmm_status not in {"REJECT", "RESEARCH_ONLY", "SHADOW_ONLY", "ADVISOR_SCALER_CANDIDATE"}:
        hmm_status = "SHADOW_ONLY"
    if not hmm_freshness_promotable and hmm_status == "ADVISOR_SCALER_CANDIDATE":
        hmm_status = "SHADOW_ONLY"
    if hmm_posture_row is not None and str(hmm_posture_row.get("posture", "")) == "RISK_OFF":
        hmm_reasons.append("CURRENT_HMM_RISK_OFF")
    hmm_metrics["reason_codes"] = "|".join(dict.fromkeys(hmm_reasons + list(hmm_metrics.get("reason_codes", []))))
    hmm_metrics["health_status"] = hmm_status
    hmm_metrics["router_permission"] = permission_for_status(hmm_status)
    records.append(hmm_metrics)

    def add_v08_variant(variant: str, status_name: str, extra_reasons: list[str]) -> None:
        summary_row = load_summary_row(v08_summary, variant)
        cost_row = load_summary_row(v08_cost_summary, variant)
        promotion_row = load_summary_row(v08_promotion_summary, variant)
        if summary_row is None and promotion_row is None:
            records.append(
                blank_metric_record(
                    variant,
                    False,
                    "V0_8_RESEARCH_BASELINE_MISSING",
                    "",
                    "",
                    0,
                    extra_reasons + ["DATA_UNAVAILABLE"],
                    "RESEARCH_ONLY",
                )
            )
            return
        source = summary_row if summary_row is not None else promotion_row
        reasons = list(extra_reasons)
        v08_freshness_reasons, v08_freshness_promotable = freshness_guard_reasons("FULL_SYSTEM_V0_8")
        reasons.extend(v08_freshness_reasons)
        if promotion_row is not None:
            for col in [
                "data_guard_status",
                "freshness_status",
                "cost_status",
                "corporate_action_status",
                "survivorship_bias_status",
                "PIT_universe_status",
                "PIT_sector_status",
                "recommended_role",
            ]:
                value = promotion_row.get(col)
                if pd.notna(value):
                    reasons.append(f"{col.upper()}_{value}")
        if cost_row is not None and pd.notna(cost_row.get("cost_adjusted_return_pct")):
            reasons.append(f"COST_ADJUSTED_RETURN_{float(cost_row.get('cost_adjusted_return_pct')):.2f}")
        effective_status_name = status_name
        if not v08_freshness_promotable and status_name in {"CURRENT_RESEARCH_BASELINE", "CLEANER_PROMOTION_CANDIDATE"}:
            effective_status_name = "RESEARCH_ONLY"
            reasons.append("V0_8_STATUS_DOWNGRADED_BY_STALE_FRESHNESS")
        records.append(
            blank_metric_record(
                variant,
                True,
                str(source.get("data_quality", "V0_8_RESEARCH_REPLAY")),
                V08_START.strftime("%Y-%m-%d"),
                V08_END.strftime("%Y-%m-%d"),
                int(source.get("rows", 0)) if pd.notna(source.get("rows", np.nan)) else 0,
                reasons,
                effective_status_name,
                total_return=float(source.get("total_return_pct", source.get("raw_return_pct", np.nan))),
                cagr=float(source.get("cagr_pct", np.nan)) if pd.notna(source.get("cagr_pct", np.nan)) else None,
                max_dd=float(source.get("max_drawdown_pct", source.get("raw_max_drawdown_pct", np.nan))),
                rd_score=float(source.get("return_drawdown_score", np.nan)) if pd.notna(source.get("return_drawdown_score", np.nan)) else None,
            )
        )

    add_v08_variant(
        "V0_8_CORE_PLUS_LOWVOL_5",
        "CURRENT_RESEARCH_BASELINE",
        [
            "V0_8_BASELINE_RESEARCH_ONLY",
            "PROMOTION_BLOCKED_DATA_GUARD",
            "LOW_VOL_PIT_SECTOR_FAIL",
            "NO_LIVE_EXECUTION",
        ],
    )
    add_v08_variant(
        "V0_8_SIMPLE_CORE",
        "CLEANER_PROMOTION_CANDIDATE",
        [
            "V0_8_SIMPLE_CORE_RESEARCH_ONLY",
            "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS",
            f"READINESS_{simple_core_readiness_row.get('updated_readiness', 'UNKNOWN') if simple_core_readiness_row is not None else 'UNKNOWN'}",
            f"PIT_BLOCKER_STATUS_{simple_core_readiness_row.get('pit_blocker_status', 'UNKNOWN') if simple_core_readiness_row is not None else 'UNKNOWN'}",
            "ARCHIVED_OOS_SIGNAL_PARQUET_REDUCES_CURRENT_UNIVERSE_DEPENDENCY",
            "DELISTED_SYMBOL_CHANGED_REPRESENTATION_NOT_PROVEN",
            "NO_PAPER_TRADES_MUTATION",
            "NO_TINY_PAPER",
            "NO_EXECUTOR_REPLACEMENT",
            f"UNIVERSE_SOURCE_{pit_summary_row.get('universe_source_verdict', 'UNKNOWN') if pit_summary_row is not None else 'UNKNOWN'}",
            "NO_LIVE_EXECUTION",
        ],
    )

    shadow_row = first_row(shadow_monitor)
    shadow_reasons = ["POOL_A_SHADOW_ONLY_HMM_RISK_OFF", "NO_LIVE_EXECUTION"]
    if shadow_row is not None:
        shadow_reasons.extend(
            [
                f"ALLOWED_ACTION_{shadow_row.get('allowed_action', 'UNKNOWN')}",
                f"HMM_POSTURE_{shadow_row.get('hmm_posture', 'UNKNOWN')}",
                f"RECOVERY_STATUS_{shadow_row.get('recommended_status', 'UNKNOWN')}",
            ]
        )
        shadow_end = str(shadow_row.get("latest_price_date", ""))
        shadow_rows = int(shadow_row.get("post_entry_rows", 0)) if pd.notna(shadow_row.get("post_entry_rows", np.nan)) else 0
        shadow_return = float(shadow_row.get("shadow_basket_return_pct", np.nan)) if pd.notna(shadow_row.get("shadow_basket_return_pct", np.nan)) else None
    else:
        shadow_reasons.append("NO_SHADOW_MONITOR_OUTPUT")
        shadow_end = ""
        shadow_rows = 0
        shadow_return = None
    records.append(
        blank_metric_record(
            "POOL_A_RECOVERY_SHADOW",
            shadow_row is not None,
            "WARNING_ONLY_SHADOW_MONITOR",
            str(shadow_row.get("shadow_entry_date", "")) if shadow_row is not None else "",
            shadow_end,
            shadow_rows,
            shadow_reasons,
            "SHADOW_ONLY",
            total_return=shadow_return,
        )
    )

    for future_engine in ["FUTURE_SHORT_TERM_ALPHA", "FUTURE_VALUATION_CONTEXT"]:
        metrics = summarize_engine(
            future_engine,
            pd.Series(dtype=float),
            "NOT_AVAILABLE",
            nifty_curve,
            extra_reason_codes=["FUTURE_PLACEHOLDER"],
        )
        status, reasons = classify_health(future_engine, metrics)
        metrics["reason_codes"] = reasons
        metrics["health_status"] = status
        metrics["router_permission"] = permission_for_status(status)
        records.append(metrics)

    snapshot = pd.DataFrame(records)
    snapshot.insert(0, "snapshot_date", as_of.strftime("%Y-%m-%d"))
    inventory = build_input_inventory()
    return snapshot, inventory


def append_history(snapshot: pd.DataFrame) -> pd.DataFrame:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if HISTORY_PATH.exists():
        history = read_csv_safe(HISTORY_PATH)
        if history.empty:
            history = snapshot.copy()
        else:
            history = pd.concat([history, snapshot], ignore_index=True)
    else:
        history = snapshot.copy()
    if {"snapshot_date", "engine_name"}.issubset(history.columns):
        history = history.drop_duplicates(subset=["snapshot_date", "engine_name"], keep="last")
    history.to_csv(HISTORY_PATH, index=False)
    return history


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values: list[str] = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(snapshot: pd.DataFrame, history: pd.DataFrame, inventory: pd.DataFrame) -> None:
    found = inventory[inventory["exists"] == True]  # noqa: E712
    missing = inventory[inventory["exists"] == False]  # noqa: E712
    validation_needed = snapshot[snapshot["health_status"].isin(["WATCH", "RESEARCH_ONLY", "DISABLED"])]
    recommendation_rows = snapshot[["engine_name", "health_status", "router_permission", "reason_codes"]].copy()

    rule_summary = pd.DataFrame(
        [
            {"health_status": "ACTIVE", "rule_summary": "Normal allocation allowed when evidence and freshness are acceptable."},
            {"health_status": "REDUCED", "rule_summary": "Allocation capped when recent behavior weakens but is not broken."},
            {"health_status": "WATCH", "rule_summary": "Shadow or tiny paper only when data is stale, sample is low, or behavior is unstable."},
            {"health_status": "DISABLED", "rule_summary": "Zero allocation when data is invalid or the engine is operationally broken."},
            {"health_status": "RESEARCH_ONLY", "rule_summary": "Reports only until validation tier improves."},
            {"health_status": "ADVISOR_CANDIDATE", "rule_summary": "Research advisor/scaler candidate only; cannot bypass Strategy Health or hard-gate routing."},
            {"health_status": "ADVISOR_SCALER_CANDIDATE", "rule_summary": "Research advisor/scaler candidate only after clean validation; cannot bypass Strategy Health, freshness, or hard-gate routing."},
            {"health_status": "CURRENT_RESEARCH_BASELINE", "rule_summary": "Current research baseline, not production or paper-shadow promoted."},
            {"health_status": "CLEANER_PROMOTION_CANDIDATE", "rule_summary": "Cleaner paper-shadow candidate, blocked until data/corporate-action/freshness guards clear."},
            {"health_status": "SHADOW_ONLY", "rule_summary": "Warning-only shadow monitoring; no real or paper portfolio mutation."},
        ]
    )

    router_permissions = snapshot[["engine_name", "health_status", "router_permission"]].copy()

    lines = [
        "# Strategy Health Monitor v0",
        "",
        "## 1. Purpose",
        "Classify each strategy engine's health for router governance using existing research outputs without mutating production state or execution logic.",
        "",
        "## 2. Input Files Found",
        markdown_table(found),
        "",
        "## 3. Input Files Missing",
        markdown_table(missing),
        "",
        "## 4. Engine Health Snapshot",
        markdown_table(snapshot),
        "",
        "## 5. Health-State Rule Summary",
        markdown_table(rule_summary),
        "",
        "## 6. Router Permission Table",
        markdown_table(router_permissions),
        "",
        "## 7. Initial Recommendations",
        markdown_table(recommendation_rows),
        "",
        "## 8. Engines Needing More Validation",
        markdown_table(validation_needed[["engine_name", "health_status", "reason_codes"]]),
        "",
        "## 9. History Rows",
        f"History file rows after append: **{len(history)}**.",
        "",
        "## 10. Data Limitations",
        "- `V0_8_CORE_PLUS_LOWVOL_5` is the current research baseline, but it is not production/paper-shadow promoted because data-guard and PIT sector-membership blockers remain.",
        "- `V0_8_SIMPLE_CORE` is the cleaner promotion candidate, but still needs freshness, corporate-action, dividend, survivorship, and PIT-universe evidence before paper-shadow promotion.",
        "- `HMM_REGIME_DETECTOR` is currently SHADOW_ONLY by validation; it cannot become advisor/scaler until freshness, data-integrity, leakage, and stability checks are clean, and it can never hard-gate production routing from this report.",
        "- `POOL_A_RECOVERY_SHADOW` is warning-only shadow evidence while HMM posture remains RISK_OFF.",
        "- `LOW_VOL_SECTOR_ROTATION` now has a reconstructed daily MTM curve and rebalance audit, but remains WATCH because point-in-time sector constituents, survivorship/current-universe bias, and corporate-action guard coverage are not fully certified.",
        "- `POOL_B_RECOVERY` is scoped as current-universe research-only WATCH with survivorship/PIT stress warnings; tiny paper still needs explicit approval and stronger PIT evidence.",
        "- `C466_CHALLENGER` has evidence, but not champion-replacement evidence on the same battlefield.",
        "- `FUTURE_*` engines are placeholders only and intentionally remain report-only.",
        "- Freshness is based on the latest available research curves and benchmark caches, not live execution state.",
        "",
        "## 11. Next Task",
        "Clear Corporate Action/Data Guard and PIT evidence blockers, then rerun v0.8 input-chain freshness and promotion-path audits.",
        "",
        "## 12. Disclaimer",
        "This script is research/reporting only. It does not enable live trading, place orders, call broker or execution code, mutate production JSON state, modify Pool A or Pool B execution, or change approved_universe.json.",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    snapshot, inventory = build_snapshot()
    snapshot.to_csv(SNAPSHOT_PATH, index=False)
    history = append_history(snapshot)
    write_report(snapshot, history, inventory)
    print(f"Wrote {SNAPSHOT_PATH}")
    print(f"Wrote {HISTORY_PATH}")
    print(f"Wrote {REPORT_PATH}")
    print(snapshot[["engine_name", "health_status", "router_permission", "reason_codes"]].to_string(index=False))


if __name__ == "__main__":
    main()
