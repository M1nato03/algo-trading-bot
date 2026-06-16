"""Research-only HMM snapshot retrain/refresh wrapper.

This wrapper builds HMM features from the V0.8 research snapshot data cache,
attempts the existing HMM_3_TRAIN_EXPANDING retrain path in memory, and writes
fresh posture/readiness reports under reports/hmm_snapshot_retrain/.

It does not call broker/execution code, does not mutate production JSON state,
does not overwrite archive files, and does not write root data_cache.
"""

from __future__ import annotations

import csv
import importlib
import math
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_snapshot_retrain"
DOCS = ROOT / "docs" / "strategy_dossiers"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
SNAPSHOT_NIFTY = SNAPSHOT_CACHE / "NIFTY.csv"
SNAPSHOT_GOLD = SNAPSHOT_CACHE / "GOLDBEES.csv"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
SNAPSHOT_DATA_CHAIN = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_data_chain.csv"
HMM_FRESHNESS_SUMMARY = REPORTS / "governance" / "hmm_v0_8_freshness_cost_recertification_summary.csv"
HMM_FRESHNESS_AUDIT = REPORTS / "governance" / "hmm_v0_8_freshness_gate_audit.csv"
HMM_DIR = REPORTS / "hmm_regime"
PERSISTED_POSTURE = HMM_DIR / "hmm_3_train_expanding_daily_posture.csv"
CURRENT_POSTURE = HMM_DIR / "hmm_current_posture.csv"
MASTER_REGIME = ROOT / "master_regime.json"

SOURCE_INVENTORY_OUT = OUT_DIR / "hmm_snapshot_source_inventory.csv"
FEATURE_CONTRACT_OUT = OUT_DIR / "hmm_snapshot_feature_contract.csv"
RETRAIN_ACTIONS_OUT = OUT_DIR / "hmm_snapshot_retrain_actions.csv"
POSTURE_OUT = OUT_DIR / "hmm_snapshot_posture.csv"
POSTURE_COMPARISON_OUT = OUT_DIR / "hmm_snapshot_posture_comparison.csv"
STABILITY_OUT = OUT_DIR / "hmm_snapshot_stability_audit.csv"
READINESS_OUT = OUT_DIR / "hmm_snapshot_retrain_readiness.csv"
REPORT_OUT = OUT_DIR / "hmm_snapshot_retrain_report.md"
DOC_OUT = DOCS / "HMM_SNAPSHOT_RETRAIN_WRAPPER.md"

FEATURE_COLS = [
    "nifty_daily_return_pct",
    "realized_vol20",
    "realized_vol60",
    "vol20_vol60_ratio",
    "sma50_distance_pct",
    "sma200_distance_pct",
    "drawdown_252d_pct",
    "momentum_20d",
    "momentum_60d",
    "momentum_120d",
]

HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "or production routing."
)


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Iterable[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = rows[0].keys() if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def date_text(value: Any) -> str:
    ts = pd.to_datetime(value, errors="coerce")
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def latest_date_from_df(df: pd.DataFrame) -> str:
    for col in ["Date", "date", "latest_data_date", "order_date", "signal_date"]:
        if col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce")
            if dates.notna().any():
                return date_text(dates.max())
    return ""


def row_count_if_csv(path: Path) -> int | str:
    if not path.exists() or path.suffix.lower() != ".csv":
        return ""
    try:
        return len(pd.read_csv(path))
    except Exception:
        return "READ_ERROR"


def inventory_one(
    path: Path,
    description: str,
    snapshot_compatible: bool,
    mutation_risk: bool,
    blocker_reason: str,
) -> Dict[str, Any]:
    exists = path.exists()
    df = read_csv_safe(path) if exists and path.suffix.lower() == ".csv" else pd.DataFrame()
    return {
        "description": description,
        "path": str(path.relative_to(ROOT) if path.is_absolute() and path.exists() else path),
        "exists": exists,
        "row_count": len(df) if not df.empty else row_count_if_csv(path),
        "latest_data_date": latest_date_from_df(df) if not df.empty else "",
        "read_only": True,
        "snapshot_compatible": snapshot_compatible,
        "mutation_risk": mutation_risk,
        "blocker_reason": blocker_reason,
    }


def build_source_inventory() -> List[Dict[str, Any]]:
    paths = [
        (SNAPSHOT_NIFTY, "Snapshot NIFTY OHLCV", True, False, ""),
        (SNAPSHOT_GOLD, "Snapshot GOLDBEES OHLCV", True, False, "Optional defensive context only."),
        (SNAPSHOT_SUMMARY, "V0.8 snapshot summary", True, False, ""),
        (SNAPSHOT_DATA_CHAIN, "V0.8 snapshot data chain", True, False, ""),
        (HMM_FRESHNESS_SUMMARY, "Prior HMM/V0.8 freshness recertification summary", False, False, "Prior governance evidence, not retrain input."),
        (HMM_FRESHNESS_AUDIT, "Prior HMM/V0.8 freshness gate audit", False, False, "Prior governance evidence, not retrain input."),
        (PERSISTED_POSTURE, "Persisted HMM_3_TRAIN_EXPANDING posture", False, False, "Comparison baseline only."),
        (CURRENT_POSTURE, "Current HMM posture refresh", False, False, "Comparison baseline only."),
        (MASTER_REGIME, "master_regime.json read-only context", False, True, "Read-only only; never mutate in this wrapper."),
        (RESEARCH / "hmm_train_expanding_persistence.py", "Existing HMM train-expanding persistence script", True, True, "Main writes persisted HMM reports; wrapper imports helper only."),
        (RESEARCH / "hmm_current_posture_refresh.py", "Existing current posture refresh script", True, True, "Main writes persisted current posture reports; wrapper does not call main."),
        (RESEARCH / "hmm_regime_detector_validation.py", "Existing HMM validation script", False, False, "Validation evidence only."),
        (RESEARCH / "hmm_regime_detector_experiment.py", "Base HMM feature/model implementation", True, False, "Imported for feature contract/model helper."),
        (RESEARCH / "hmm_state_posture_calibration.py", "Recovery posture calibration", True, False, "Imported for recovery features."),
        (RESEARCH / "hmm_bull_confirmation_tuning_experiment.py", "Bull confirmation posture tuning helpers", True, False, "Imported for posture mapping."),
    ]
    return [inventory_one(*item) for item in paths]


def feature_contract() -> List[Dict[str, Any]]:
    return [
        {"feature_name": "nifty_daily_return_pct", "formula/source": "Close.pct_change() * 100", "required_input": "NIFTY Close", "lookback_window": "1D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "realized_vol20", "formula/source": "20D std(daily_return) * sqrt(252) * 100", "required_input": "NIFTY Close", "lookback_window": "20D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "realized_vol60", "formula/source": "60D std(daily_return) * sqrt(252) * 100", "required_input": "NIFTY Close", "lookback_window": "60D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "vol20_vol60_ratio", "formula/source": "realized_vol20 / realized_vol60", "required_input": "realized_vol20, realized_vol60", "lookback_window": "60D", "source_file": "derived", "snapshot_compatible": True},
        {"feature_name": "sma50_distance_pct", "formula/source": "(Close / SMA50 - 1) * 100", "required_input": "NIFTY Close", "lookback_window": "50D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "sma200_distance_pct", "formula/source": "(Close / SMA200 - 1) * 100", "required_input": "NIFTY Close", "lookback_window": "200D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "drawdown_252d_pct", "formula/source": "(Close / rolling_252D_high - 1) * 100", "required_input": "NIFTY Close", "lookback_window": "252D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "momentum_20d", "formula/source": "Close.pct_change(20) * 100", "required_input": "NIFTY Close", "lookback_window": "20D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "momentum_60d", "formula/source": "Close.pct_change(60) * 100", "required_input": "NIFTY Close", "lookback_window": "60D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "momentum_120d", "formula/source": "Close.pct_change(120) * 100", "required_input": "NIFTY Close", "lookback_window": "120D", "source_file": str(SNAPSHOT_NIFTY.relative_to(ROOT)), "snapshot_compatible": True},
        {"feature_name": "recovery_confirmation_score", "formula/source": "Sum of seven contemporaneous/rolling recovery booleans", "required_input": "HMM feature frame", "lookback_window": "Up to 252D", "source_file": "research/hmm_state_posture_calibration.py", "snapshot_compatible": True},
        {"feature_name": "allocation_posture", "formula/source": "base_calibrated_posture(semantic_state, recovery_score)", "required_input": "HMM state + recovery score", "lookback_window": "current row", "source_file": "research/hmm_bull_confirmation_tuning_experiment.py", "snapshot_compatible": True},
    ]


def load_snapshot_nifty() -> pd.DataFrame:
    if not SNAPSHOT_NIFTY.exists():
        raise FileNotFoundError(f"Snapshot NIFTY missing: {SNAPSHOT_NIFTY}")
    df = pd.read_csv(SNAPSHOT_NIFTY)
    required = {"Date", "Close"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Snapshot NIFTY missing columns: {sorted(missing)}")
    out = df[["Date", "Close"]].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out["Close"] = pd.to_numeric(out["Close"], errors="coerce")
    out = out.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date", keep="last")
    if out.empty:
        raise ValueError("Snapshot NIFTY produced no valid Date/Close rows.")
    return out.reset_index(drop=True)


def build_snapshot_features() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    sys.path.insert(0, str(RESEARCH))
    hmm_base = importlib.import_module("hmm_regime_detector_experiment")
    nifty = load_snapshot_nifty()
    raw_rows = len(nifty)
    close = nifty["Close"]
    ret = close.pct_change()
    nifty["nifty_daily_return_pct"] = ret * 100.0
    nifty["realized_vol20"] = ret.rolling(20, min_periods=20).std() * math.sqrt(252) * 100.0
    nifty["realized_vol60"] = ret.rolling(60, min_periods=60).std() * math.sqrt(252) * 100.0
    nifty["vol20_vol60_ratio"] = nifty["realized_vol20"] / nifty["realized_vol60"].replace(0, np.nan)
    nifty["sma50"] = close.rolling(50, min_periods=50).mean()
    nifty["sma200"] = close.rolling(200, min_periods=200).mean()
    nifty["sma50_distance_pct"] = (close / nifty["sma50"] - 1.0) * 100.0
    nifty["sma200_distance_pct"] = (close / nifty["sma200"] - 1.0) * 100.0
    nifty["high_252d"] = close.rolling(252, min_periods=200).max()
    nifty["drawdown_252d_pct"] = (close / nifty["high_252d"] - 1.0) * 100.0
    nifty["momentum_20d"] = close.pct_change(20) * 100.0
    nifty["momentum_60d"] = close.pct_change(60) * 100.0
    nifty["momentum_120d"] = close.pct_change(120) * 100.0
    nifty["sma200_risk_on"] = close > nifty["sma200"]
    nifty["sma50_risk_on"] = close > nifty["sma50"]
    nifty["sma_trend_regime"] = np.select(
        [
            nifty["sma200_risk_on"] & nifty["sma50_risk_on"],
            nifty["sma200_risk_on"] & ~nifty["sma50_risk_on"],
            ~nifty["sma200_risk_on"],
        ],
        ["BULL_TREND", "WEAK_BULL_CHOP", "BEAR_CORRECTION"],
        default="UNKNOWN",
    )
    valid = nifty.dropna(subset=list(hmm_base.FEATURE_COLS)).copy().reset_index(drop=True)
    valid["sector_churn_available"] = False
    valid["india_vix_available"] = False
    meta = {
        "raw_rows": raw_rows,
        "feature_rows": len(valid),
        "latest_snapshot_data_date": date_text(nifty["Date"].max()),
        "latest_feature_date": date_text(valid["Date"].max()) if not valid.empty else "",
        "nan_rows_removed": raw_rows - len(valid),
        "required_feature_cols": ";".join(list(hmm_base.FEATURE_COLS)),
    }
    return valid, meta


def run_snapshot_hmm(features: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, str]:
    sys.path.insert(0, str(RESEARCH))
    persistence = importlib.import_module("hmm_train_expanding_persistence")
    calibration = importlib.import_module("hmm_state_posture_calibration")
    tuning = persistence._import_tuning_module()
    recovery = calibration.build_recovery_features(features)
    states, _metrics, _transitions = persistence.run_hmm_train_expanding(features)
    if states.empty:
        raise RuntimeError("HMM_3_TRAIN_EXPANDING produced no snapshot state rows.")
    base = tuning.build_base_frame(states, recovery)
    posture = tuning.make_variant_frame(
        base,
        persistence.VARIANT,
        persistence.VARIANT,
        persistence.FAMILY,
        tuning.base_calibrated_posture,
    )
    posture["date"] = pd.to_datetime(posture["date"], errors="coerce").dt.tz_localize(None)
    posture = posture.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    return states, posture, "HMM_RETRAIN_RAN"


def format_posture(posture: pd.DataFrame) -> pd.DataFrame:
    if posture.empty:
        return pd.DataFrame()
    out = pd.DataFrame(
        {
            "date": posture["date"].map(date_text),
            "hmm_state": posture.get("hidden_state"),
            "semantic_label": posture.get("semantic_state"),
            "posture": posture.get("allocation_posture"),
            "posture_scaler": pd.to_numeric(posture.get("old_pool_a_weight"), errors="coerce"),
            "old_pool_a_allocation": pd.to_numeric(posture.get("old_pool_a_weight"), errors="coerce"),
            "defensive_sleeve_allocation": pd.to_numeric(posture.get("defensive_weight"), errors="coerce"),
            "recovery_score": pd.to_numeric(posture.get("recovery_confirmation_score"), errors="coerce"),
            "recovery_strength": posture.get("recovery_confirmation_strength"),
            "train_window_start": posture.get("train_start", pd.Series(index=posture.index, dtype="object")).map(date_text),
            "train_window_end": posture.get("train_end", pd.Series(index=posture.index, dtype="object")).map(date_text),
            "source": "SNAPSHOT_RETRAIN_FROM_RESEARCH_SNAPSHOT_NIFTY",
        }
    )
    return out


def compare_posture(snapshot: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    old = read_csv_safe(PERSISTED_POSTURE)
    current = read_csv_safe(CURRENT_POSTURE)
    if snapshot.empty or old.empty or "date" not in old.columns:
        return pd.DataFrame(), {
            "agreement_pct": np.nan,
            "dates_compared": 0,
            "latest_old_persisted_date": "",
            "latest_old_persisted_posture": "",
            "latest_current_posture_date": "",
            "latest_current_posture": "",
            "latest_snapshot_posture_date": "",
            "latest_snapshot_posture": "",
        }

    snap = snapshot[["date", "posture", "semantic_label"]].copy()
    snap["date"] = pd.to_datetime(snap["date"], errors="coerce")
    old = old.copy()
    old["date"] = pd.to_datetime(old["date"], errors="coerce")
    old_col = "allocation_posture" if "allocation_posture" in old.columns else "posture"
    merged = old[["date", old_col]].merge(snap, on="date", how="inner")
    merged = merged.rename(columns={old_col: "old_persisted_posture", "posture": "snapshot_posture"})
    if not merged.empty:
        merged["posture_agrees"] = merged["old_persisted_posture"].astype(str) == merged["snapshot_posture"].astype(str)
        agreement = round(float(merged["posture_agrees"].mean()) * 100.0, 4)
    else:
        merged["posture_agrees"] = []
        agreement = np.nan

    old_latest = old.dropna(subset=["date"]).sort_values("date").iloc[-1].to_dict() if old["date"].notna().any() else {}
    snap_latest = snap.dropna(subset=["date"]).sort_values("date").iloc[-1].to_dict() if snap["date"].notna().any() else {}
    current_latest = current.iloc[-1].to_dict() if not current.empty else {}
    meta = {
        "agreement_pct": agreement,
        "dates_compared": len(merged),
        "latest_old_persisted_date": date_text(old_latest.get("date")),
        "latest_old_persisted_posture": old_latest.get(old_col, ""),
        "latest_current_posture_date": current_latest.get("date", ""),
        "latest_current_posture": current_latest.get("posture", ""),
        "latest_snapshot_posture_date": date_text(snap_latest.get("date")),
        "latest_snapshot_posture": snap_latest.get("posture", ""),
    }
    if not merged.empty:
        merged["date"] = merged["date"].map(date_text)
    return merged, meta


def run_lengths(values: pd.Series) -> List[int]:
    clean = values.dropna().astype(str).tolist()
    if not clean:
        return []
    lengths: List[int] = []
    current = clean[0]
    count = 1
    for value in clean[1:]:
        if value == current:
            count += 1
        else:
            lengths.append(count)
            current = value
            count = 1
    lengths.append(count)
    return lengths


def stability_audit(snapshot: pd.DataFrame, feature_meta: Dict[str, Any], retrain_ran: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    if snapshot.empty or not retrain_ran:
        rows = [
            {"check": "hmm_snapshot_retrain", "status": "BLOCK", "value": retrain_ran, "reason": "Retrain did not complete."},
        ]
        return rows, {"stability_status": "BLOCK", "switch_count": 0, "average_regime_duration_days": 0.0}

    postures = snapshot["posture"].astype(str)
    switch_count = int((postures != postures.shift(1)).sum() - 1)
    lengths = run_lengths(postures)
    avg_duration = round(float(np.mean(lengths)), 4) if lengths else 0.0
    short_runs = int(sum(1 for length in lengths if length < 5))
    posture_counts = postures.value_counts(normalize=True)
    max_concentration = round(float(posture_counts.max()) * 100.0, 4) if not posture_counts.empty else 0.0
    latest_feature_date = feature_meta.get("latest_feature_date", "")
    feature_rows = int(feature_meta.get("feature_rows", 0) or 0)

    status = "PASS"
    reasons: List[str] = []
    if feature_rows < 756:
        status = "BLOCK"
        reasons.append("Training sample is shorter than 756 rows.")
    if avg_duration and avg_duration < 10:
        status = "WATCH" if status != "BLOCK" else status
        reasons.append("Average posture duration is under 10 trading days.")
    if max_concentration > 95:
        status = "WATCH" if status != "BLOCK" else status
        reasons.append("Posture concentration is above 95%.")

    rows = [
        {"check": "latest_snapshot_data_date", "status": "PASS" if latest_feature_date else "BLOCK", "value": latest_feature_date, "reason": ""},
        {"check": "feature_rows", "status": "PASS" if feature_rows >= 756 else "BLOCK", "value": feature_rows, "reason": "Minimum train window is 756 rows."},
        {"check": "posture_switch_count", "status": "PASS", "value": switch_count, "reason": ""},
        {"check": "average_regime_duration_days", "status": "PASS" if avg_duration >= 10 else "WATCH", "value": avg_duration, "reason": "Short average duration can indicate whipsaw."},
        {"check": "short_runs_lt5d", "status": "PASS" if short_runs <= 20 else "WATCH", "value": short_runs, "reason": "Many short runs may indicate regime flipping."},
        {"check": "max_posture_concentration_pct", "status": "PASS" if max_concentration <= 95 else "WATCH", "value": max_concentration, "reason": "High concentration may indicate stale or degenerate state mapping."},
        {"check": "overall_stability_status", "status": status, "value": status, "reason": "; ".join(reasons)},
    ]
    meta = {
        "stability_status": status,
        "switch_count": switch_count,
        "average_regime_duration_days": avg_duration,
        "short_runs_lt5d": short_runs,
        "max_posture_concentration_pct": max_concentration,
    }
    return rows, meta


def action_rows(status: str, feature_meta: Dict[str, Any], error: str = "") -> List[Dict[str, Any]]:
    return [
        {
            "action": "load_snapshot_nifty",
            "status": "PASS" if feature_meta.get("latest_snapshot_data_date") else "BLOCK",
            "detail": f"latest_snapshot_data_date={feature_meta.get('latest_snapshot_data_date', '')}",
        },
        {
            "action": "build_snapshot_hmm_features",
            "status": "PASS" if feature_meta.get("feature_rows", 0) else "BLOCK",
            "detail": f"feature_rows={feature_meta.get('feature_rows', 0)}; nan_rows_removed={feature_meta.get('nan_rows_removed', '')}",
        },
        {
            "action": "run_hmm_3_train_expanding_retrain",
            "status": "PASS" if status == "HMM_RETRAIN_RAN" else "BLOCK",
            "detail": status if not error else f"{status}: {error}",
        },
        {
            "action": "write_research_only_posture",
            "status": "PASS" if status == "HMM_RETRAIN_RAN" else "BLOCK",
            "detail": "Outputs restricted to reports/hmm_snapshot_retrain/.",
        },
    ]


def build_readiness(
    feature_meta: Dict[str, Any],
    retrain_ran: bool,
    posture_emitted: bool,
    comparison_meta: Dict[str, Any],
    stability_meta: Dict[str, Any],
    retrain_status: str,
) -> List[Dict[str, Any]]:
    stability_status = stability_meta.get("stability_status", "BLOCK")
    if not retrain_ran:
        label = "SHADOW_ADVISOR_ONLY_RETRAIN_BLOCKED"
        exact_next = "FIX_HMM_FEATURE_CONTRACT" if "FEATURE" in retrain_status else "KEEP_HMM_PERSISTED_SHADOW_ONLY"
    elif stability_status == "PASS":
        label = "FRESH_RETRAINED_SHADOW_ADVISOR"
        exact_next = "RECERTIFY_V0_8_WITH_HMM_SNAPSHOT_RETRAIN"
    elif stability_status == "WATCH":
        label = "SHADOW_ADVISOR_ONLY_STABILITY_WATCH"
        exact_next = "RECERTIFY_V0_8_WITH_HMM_SNAPSHOT_RETRAIN"
    else:
        label = "SHADOW_ADVISOR_ONLY_RETRAIN_BLOCKED"
        exact_next = "KEEP_HMM_PERSISTED_SHADOW_ONLY"

    return [
        {
            "hmm_snapshot_features_built": bool(feature_meta.get("feature_rows", 0)),
            "hmm_snapshot_retrain_ran": retrain_ran,
            "hmm_snapshot_posture_emitted": posture_emitted,
            "latest_snapshot_data_date": feature_meta.get("latest_snapshot_data_date", ""),
            "latest_snapshot_feature_date": feature_meta.get("latest_feature_date", ""),
            "old_vs_new_posture_agreement_pct": comparison_meta.get("agreement_pct", np.nan),
            "posture_switch_count": stability_meta.get("switch_count", 0),
            "average_regime_duration_days": stability_meta.get("average_regime_duration_days", 0.0),
            "stability_status": stability_status,
            "recommended_hmm_label": label,
            "hmm_blocker_status": "HMM_REQUIRES_RETRAIN_WRAPPER_REDUCED_TO_SHADOW_RECERTIFICATION" if retrain_ran else "HMM_REQUIRES_RETRAIN_WRAPPER_UNCHANGED",
            "hard_gate_allowed": False,
            "soft_scaler_allowed": False,
            "soft_scaler_note": "Fresh posture is shadow advisor evidence only; no scaler authority granted by this wrapper.",
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
            "exact_next_task": exact_next,
            "hard_warning": HARD_WARNING,
            "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        }
    ]


def markdown_table(rows: List[Dict[str, Any]], columns: List[str]) -> str:
    if not rows:
        return "_No rows._"
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in columns) + " |")
    return "\n".join(lines)


def build_report(
    readiness: Dict[str, Any],
    latest_posture: Dict[str, Any],
    comparison_meta: Dict[str, Any],
    stability_rows: List[Dict[str, Any]],
    actions: List[Dict[str, Any]],
    retrain_error: str,
) -> str:
    return f"""# HMM Snapshot Retrain Wrapper

Research-only HMM retrain/refresh wrapper. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- HMM snapshot features built: `{readiness.get('hmm_snapshot_features_built')}`
- HMM snapshot retrain ran: `{readiness.get('hmm_snapshot_retrain_ran')}`
- Fresh posture emitted: `{readiness.get('hmm_snapshot_posture_emitted')}`
- Latest snapshot data date: `{readiness.get('latest_snapshot_data_date')}`
- Latest HMM posture date: `{latest_posture.get('date', '')}`
- Latest HMM posture: `{latest_posture.get('posture', '')}`
- Latest semantic state: `{latest_posture.get('semantic_label', '')}`
- Old vs new posture agreement: `{readiness.get('old_vs_new_posture_agreement_pct')}`%
- Stability status: `{readiness.get('stability_status')}`
- Recommended HMM label: `{readiness.get('recommended_hmm_label')}`
- HMM blocker status: `{readiness.get('hmm_blocker_status')}`
- Hard gate allowed: `False`
- Soft scaler allowed: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{readiness.get('exact_next_task')}`

## Retrain Actions
{markdown_table(actions, ["action", "status", "detail"])}

## Comparison Vs Existing Persisted Posture
- Dates compared: `{comparison_meta.get('dates_compared')}`
- Agreement rate: `{comparison_meta.get('agreement_pct')}`%
- Latest old persisted posture: `{comparison_meta.get('latest_old_persisted_posture')}` on `{comparison_meta.get('latest_old_persisted_date')}`
- Latest current posture file: `{comparison_meta.get('latest_current_posture')}` on `{comparison_meta.get('latest_current_posture_date')}`
- Latest snapshot retrain posture: `{comparison_meta.get('latest_snapshot_posture')}` on `{comparison_meta.get('latest_snapshot_posture_date')}`

## Stability Audit
{markdown_table(stability_rows, ["check", "status", "value", "reason"])}

## HMM Blocker Interpretation
The wrapper reduces the `HMM_REQUIRES_RETRAIN_WRAPPER` blocker only for shadow research if retrain completed and posture was emitted. It does not promote HMM to a hard gate, does not grant scaler authority, and does not authorize tiny paper or production routing.

## Retrain Error
`{retrain_error or 'None'}`

## Hard Warning
{HARD_WARNING}

Generated: {readiness.get('generated_at')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    inventory = build_source_inventory()
    contract = feature_contract()
    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(FEATURE_CONTRACT_OUT, contract)

    feature_meta: Dict[str, Any] = {}
    retrain_status = "HMM_RETRAIN_BLOCKED_FEATURE_CONTRACT_UNKNOWN"
    retrain_error = ""
    posture_out = pd.DataFrame()
    retrain_ran = False

    try:
        features, feature_meta = build_snapshot_features()
        if features.empty:
            retrain_status = "HMM_RETRAIN_BLOCKED_FEATURE_CONTRACT_UNKNOWN"
            retrain_error = "Snapshot feature frame is empty."
        else:
            _states, posture, retrain_status = run_snapshot_hmm(features)
            posture_out = format_posture(posture)
            retrain_ran = retrain_status == "HMM_RETRAIN_RAN"
    except ImportError as exc:
        retrain_status = "HMM_RETRAIN_BLOCKED_MISSING_DEPENDENCIES"
        retrain_error = f"{type(exc).__name__}: {exc}"
    except Exception as exc:
        trace = traceback.format_exc(limit=2)
        message = f"{type(exc).__name__}: {exc}"
        if "side" in message.lower() or "write" in message.lower():
            retrain_status = "HMM_RETRAIN_BLOCKED_SIDE_EFFECT_RISK"
        elif "feature" in message.lower() or "column" in message.lower():
            retrain_status = "HMM_RETRAIN_BLOCKED_FEATURE_CONTRACT_UNKNOWN"
        else:
            retrain_status = "HMM_RETRAIN_BLOCKED_MISSING_MODEL_CONTRACT"
        retrain_error = f"{message}; {trace}".replace("\n", " ")

    if posture_out.empty:
        write_csv(POSTURE_OUT, [], [
            "date",
            "hmm_state",
            "semantic_label",
            "posture",
            "posture_scaler",
            "old_pool_a_allocation",
            "defensive_sleeve_allocation",
            "recovery_score",
            "recovery_strength",
            "train_window_start",
            "train_window_end",
            "source",
        ])
    else:
        posture_out.to_csv(POSTURE_OUT, index=False)

    comparison_df, comparison_meta = compare_posture(posture_out)
    if comparison_df.empty:
        write_csv(POSTURE_COMPARISON_OUT, [], ["date", "old_persisted_posture", "snapshot_posture", "semantic_label", "posture_agrees"])
    else:
        comparison_df.to_csv(POSTURE_COMPARISON_OUT, index=False)

    stability_rows, stability_meta = stability_audit(posture_out, feature_meta, retrain_ran)
    actions = action_rows(retrain_status, feature_meta, retrain_error)
    readiness_rows = build_readiness(
        feature_meta,
        retrain_ran,
        not posture_out.empty,
        comparison_meta,
        stability_meta,
        retrain_status,
    )

    write_csv(RETRAIN_ACTIONS_OUT, actions)
    write_csv(STABILITY_OUT, stability_rows)
    write_csv(READINESS_OUT, readiness_rows)

    latest_posture = posture_out.iloc[-1].to_dict() if not posture_out.empty else {}
    report = build_report(readiness_rows[0], latest_posture, comparison_meta, stability_rows, actions, retrain_error)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")

    for path in [
        SOURCE_INVENTORY_OUT,
        FEATURE_CONTRACT_OUT,
        RETRAIN_ACTIONS_OUT,
        POSTURE_OUT,
        POSTURE_COMPARISON_OUT,
        STABILITY_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
