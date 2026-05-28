"""Refresh current HMM posture for recovery-state audit.

Research/reporting only. This script does not enable live trading, place
orders, call broker/execution modules, mutate production JSON state, modify
paper_trades.json, modify master_regime.json, modify Pool A/Pool B execution,
or edit approved_universe.json.
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"
POOL_A_DIR = REPORTS / "pool_a_activation"

HMM_FEATURES = OUT_DIR / "hmm_regime_features.csv"
PERSISTED_POSTURE = OUT_DIR / "hmm_3_train_expanding_daily_posture.csv"
MASTER_REGIME = ROOT / "master_regime.json"
NIFTY_BASE_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
POOL_A_BENCHMARK_CACHE = POOL_A_DIR / "pool_a_shadow_benchmark_cache.csv"
POOL_A_SHADOW_DAILY = POOL_A_DIR / "pool_a_shadow_vs_defensive_daily.csv"
POOL_A_CANDIDATES = POOL_A_DIR / "pool_a_shadow_candidate_performance.csv"

OUT_CURRENT = OUT_DIR / "hmm_current_posture.csv"
OUT_AUDIT = OUT_DIR / "hmm_current_posture_audit.csv"
OUT_READINESS = OUT_DIR / "hmm_recovery_state_readiness.csv"
OUT_REPORT = OUT_DIR / "hmm_current_posture_report.md"

VARIANT = "HMM_3_TRAIN_EXPANDING"


def _ensure_research_path() -> None:
    if str(RESEARCH) not in sys.path:
        sys.path.insert(0, str(RESEARCH))


def import_module(name: str) -> Any:
    _ensure_research_path()
    return importlib.import_module(name)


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


def date_text(value: Any) -> str:
    try:
        ts = pd.Timestamp(value).tz_localize(None)
    except Exception:
        return ""
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def to_float(value: Any, default: float = np.nan) -> float:
    try:
        out = float(value)
    except Exception:
        return default
    return out if math.isfinite(out) else default


def trading_day_lag(old_date: str | None, new_date: str | None) -> int | None:
    if not old_date or not new_date:
        return None
    try:
        start = np.datetime64(pd.Timestamp(old_date).date(), "D")
        end = np.datetime64(pd.Timestamp(new_date).date(), "D")
    except Exception:
        return None
    if end <= start:
        return 0
    return int(np.busday_count(start, end))


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("")
    headers = [str(col) for col in view.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in view.columns) + " |")
    return "\n".join(lines)


def load_nifty_close_history() -> pd.DataFrame:
    base = read_csv(NIFTY_BASE_CACHE)
    if base.empty or "Date" not in base.columns or "Close" not in base.columns:
        raise FileNotFoundError(f"Missing base NIFTY cache: {NIFTY_BASE_CACHE}")
    base = base[["Date", "Close"]].copy()

    shadow = read_csv(POOL_A_BENCHMARK_CACHE)
    if not shadow.empty and {"symbol", "date", "close"}.issubset(shadow.columns):
        nifty = shadow[shadow["symbol"].astype(str).str.upper().eq("NIFTY")].copy()
        if not nifty.empty:
            nifty = nifty.rename(columns={"date": "Date", "close": "Close"})[["Date", "Close"]]
            base = pd.concat([base, nifty], ignore_index=True, sort=False)

    base["Date"] = pd.to_datetime(base["Date"], errors="coerce").dt.tz_localize(None)
    base["Close"] = pd.to_numeric(base["Close"], errors="coerce")
    base = base.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date", keep="last")
    return base.reset_index(drop=True)


def build_refreshed_features() -> pd.DataFrame:
    hmm_base = import_module("hmm_regime_detector_experiment")
    nifty = load_nifty_close_history()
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
    valid = nifty.dropna(subset=hmm_base.FEATURE_COLS).copy()
    valid["sector_churn_available"] = False
    valid["india_vix_available"] = False
    return valid.reset_index(drop=True)


def build_recovery_features(features: pd.DataFrame) -> pd.DataFrame:
    calibration = import_module("hmm_state_posture_calibration")
    return calibration.build_recovery_features(features)


def rerun_current_hmm(features: pd.DataFrame, recovery: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    persistence = import_module("hmm_train_expanding_persistence")
    tuning = persistence._import_tuning_module()
    states, _metrics, _transitions = persistence.run_hmm_train_expanding(features)
    if states.empty:
        raise RuntimeError("HMM_3_TRAIN_EXPANDING produced no current state rows.")
    base = tuning.build_base_frame(states, recovery)
    posture = tuning.make_variant_frame(base, persistence.VARIANT, persistence.VARIANT, persistence.FAMILY, tuning.base_calibrated_posture)
    posture["date"] = pd.to_datetime(posture["date"], errors="coerce").dt.tz_localize(None)
    posture = posture.dropna(subset=["date"]).sort_values("date")
    return states, posture


def latest_persisted_posture() -> dict[str, Any]:
    old = read_csv(PERSISTED_POSTURE)
    if old.empty or "date" not in old.columns:
        return {}
    old["date"] = pd.to_datetime(old["date"], errors="coerce").dt.tz_localize(None)
    old = old.dropna(subset=["date"]).sort_values("date")
    if old.empty:
        return {}
    row = old.iloc[-1].to_dict()
    row["date"] = date_text(row.get("date"))
    return row


def pool_a_shadow_evidence() -> dict[str, Any]:
    daily = read_csv(POOL_A_SHADOW_DAILY)
    candidates = read_csv(POOL_A_CANDIDATES)
    out: dict[str, Any] = {
        "shadow_data_available": False,
        "shadow_latest_date": "",
        "shadow_target_return_pct": np.nan,
        "nifty_return_pct": np.nan,
        "defensive_sleeve_return_pct": np.nan,
        "shadow_excess_vs_nifty_pct": np.nan,
        "shadow_excess_vs_defensive_pct": np.nan,
        "top5_positive_count": np.nan,
        "candidate_count": np.nan,
    }
    if not daily.empty and "date" in daily.columns:
        daily["date"] = pd.to_datetime(daily["date"], errors="coerce").dt.tz_localize(None)
        daily = daily.dropna(subset=["date"]).sort_values("date")
        if not daily.empty:
            row = daily.iloc[-1]
            shadow = to_float(row.get("shadow_target_weight_return_pct"))
            nifty = to_float(row.get("nifty_return_pct"))
            defensive = to_float(row.get("defensive_sleeve_return_pct"))
            out.update(
                {
                    "shadow_data_available": True,
                    "shadow_latest_date": date_text(row.get("date")),
                    "shadow_target_return_pct": round(shadow, 4),
                    "nifty_return_pct": round(nifty, 4),
                    "defensive_sleeve_return_pct": round(defensive, 4),
                    "shadow_excess_vs_nifty_pct": round(shadow - nifty, 4),
                    "shadow_excess_vs_defensive_pct": round(shadow - defensive, 4),
                }
            )
    if not candidates.empty:
        candidates["scanner_rank"] = pd.to_numeric(candidates.get("scanner_rank"), errors="coerce")
        candidates["current_return_pct"] = pd.to_numeric(candidates.get("current_return_pct"), errors="coerce")
        top5 = candidates[candidates["scanner_rank"] <= 5].copy()
        out["candidate_count"] = int(len(candidates))
        out["top5_positive_count"] = int((top5["current_return_pct"] > 0).sum()) if not top5.empty else np.nan
    return out


def master_regime_snapshot() -> dict[str, Any]:
    data = read_json(MASTER_REGIME)
    return {
        "master_regime": data.get("regime"),
        "master_is_bull": data.get("is_bull"),
        "master_is_bear": data.get("is_bear"),
        "master_nifty": data.get("nifty"),
        "master_sma200": data.get("sma200"),
        "master_gap_pct": data.get("gap_pct"),
        "master_timestamp": data.get("timestamp"),
    }


def classify_readiness(latest: dict[str, Any], master: dict[str, Any], shadow: dict[str, Any]) -> tuple[str, str, bool]:
    posture = str(latest.get("posture") or latest.get("allocation_posture") or "")
    semantic = str(latest.get("semantic_label") or latest.get("semantic_state") or "")
    recovery_score = to_float(latest.get("recovery_score"), 0.0)
    master_regime = str(master.get("master_regime") or "UNKNOWN")
    shadow_excess = to_float(shadow.get("shadow_excess_vs_nifty_pct"), np.nan)
    top5_positive = to_float(shadow.get("top5_positive_count"), np.nan)

    if latest.get("data_freshness_status") != "FRESH":
        return "UNKNOWN_DUE_TO_DATA", "Current HMM posture could not be refreshed to the latest local market date.", False
    if posture == "RISK_OFF":
        return "RISK_OFF_CONFIRMED", f"Refreshed HMM remains RISK_OFF with semantic state {semantic}.", False
    if master_regime == "BEAR" and posture in {"DEFENSIVE_TILT", "PARTIAL_RISK"}:
        if np.isfinite(shadow_excess) and shadow_excess > 0 and np.isfinite(top5_positive) and top5_positive >= 3:
            return "RECOVERY_WATCH", "HMM improved away from RISK_OFF, but master regime is still BEAR; shadow evidence is early.", False
        return "BEAR_CONTINUE", "Master regime is still BEAR and shadow breadth is not strong enough.", False
    if posture in {"PARTIAL_RISK", "FULL_RISK"} and recovery_score >= 4 and master_regime != "BEAR":
        return "RECOVERY_PROBATION_CANDIDATE", "HMM posture, recovery score, and master regime are aligned enough for probation review.", True
    if posture in {"DEFENSIVE_TILT", "PARTIAL_RISK"}:
        return "RECOVERY_WATCH", "HMM improved away from RISK_OFF but evidence is not strong enough for probation.", False
    return "UNKNOWN_DUE_TO_DATA", "Unable to classify current posture cleanly.", False


def build_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    old_features = read_csv(HMM_FEATURES)
    old_feature_date = ""
    if not old_features.empty and "Date" in old_features.columns:
        old_feature_date = date_text(pd.to_datetime(old_features["Date"], errors="coerce").max())

    features = build_refreshed_features()
    recovery = build_recovery_features(features)
    states, posture = rerun_current_hmm(features, recovery)
    latest_row = posture.iloc[-1].to_dict()
    latest_date = date_text(latest_row.get("date"))
    latest_feature_date = date_text(features["Date"].max())
    old = latest_persisted_posture()
    lag = trading_day_lag(old.get("date"), latest_date)
    posture_stale = bool(lag is not None and lag > 1)
    freshness_status = "FRESH" if latest_date == latest_feature_date else "STALE_OR_MISMATCH"

    master = master_regime_snapshot()
    shadow = pool_a_shadow_evidence()
    latest = {
        "date": latest_date,
        "hmm_state": int(latest_row.get("hidden_state")) if pd.notna(latest_row.get("hidden_state")) else np.nan,
        "semantic_label": latest_row.get("semantic_state"),
        "posture": latest_row.get("allocation_posture"),
        "posture_scaler": to_float(latest_row.get("old_pool_a_weight")),
        "old_pool_a_allocation": to_float(latest_row.get("old_pool_a_weight")),
        "defensive_sleeve_allocation": to_float(latest_row.get("defensive_weight")),
        "recovery_score": int(to_float(latest_row.get("recovery_confirmation_score"), 0.0)),
        "recovery_strength": latest_row.get("recovery_confirmation_strength"),
        "train_window_start": date_text(latest_row.get("train_start")),
        "train_window_end": date_text(latest_row.get("train_end")),
        "latest_feature_date": latest_feature_date,
        "previous_persisted_hmm_date": old.get("date", ""),
        "previous_persisted_posture": old.get("allocation_posture", ""),
        "previous_to_current_lag_trading_days": lag,
        "data_freshness_status": freshness_status,
        "posture_stale": posture_stale,
        "source_old_feature_latest_date": old_feature_date,
        "source_refreshed_from_pool_a_shadow_cache": True,
        "no_future_training_check": bool(pd.Timestamp(latest_row.get("train_end")) < pd.Timestamp(latest_row.get("date"))),
    }
    current = pd.DataFrame([latest])

    audit_rows = [
        {"audit_item": "hmm_latest", "value": latest["posture"], "detail": f"{latest['semantic_label']} on {latest_date}; recovery_score={latest['recovery_score']}"},
        {"audit_item": "old_persisted_posture", "value": old.get("allocation_posture", ""), "detail": f"{old.get('date', '')}; stale={posture_stale}; lag_trading_days={lag}"},
        {"audit_item": "master_regime", "value": master.get("master_regime"), "detail": f"nifty={master.get('master_nifty')}; sma200={master.get('master_sma200')}; gap_pct={master.get('master_gap_pct')}"},
        {"audit_item": "pool_a_shadow_target_return_pct", "value": shadow.get("shadow_target_return_pct"), "detail": f"date={shadow.get('shadow_latest_date')}; excess_vs_nifty={shadow.get('shadow_excess_vs_nifty_pct')}"},
        {"audit_item": "nifty_return_pct", "value": shadow.get("nifty_return_pct"), "detail": "Pool A shadow tracker benchmark window."},
        {"audit_item": "defensive_sleeve_return_pct", "value": shadow.get("defensive_sleeve_return_pct"), "detail": "Pool A shadow tracker defensive comparison window."},
        {"audit_item": "top5_positive_count", "value": shadow.get("top5_positive_count"), "detail": f"candidate_count={shadow.get('candidate_count')}"},
        {"audit_item": "data_freshness", "value": freshness_status, "detail": f"old_features={old_feature_date}; refreshed_features={latest_feature_date}; latest_hmm={latest_date}"},
        {"audit_item": "production_mutation", "value": "NONE", "detail": "master_regime.json and paper_trades.json were read-only / not modified."},
    ]
    audit = pd.DataFrame(audit_rows)

    status, reason, probation_supported = classify_readiness(latest, master, shadow)
    readiness = pd.DataFrame(
        [
            {
                "date": latest_date,
                "recommended_status": status,
                "reason": reason,
                "recovery_probation_supported": probation_supported,
                "pool_a_shadow_only": True,
                "hmm_posture": latest["posture"],
                "semantic_label": latest["semantic_label"],
                "recovery_score": latest["recovery_score"],
                "master_regime": master.get("master_regime"),
                "shadow_target_return_pct": shadow.get("shadow_target_return_pct"),
                "nifty_return_pct": shadow.get("nifty_return_pct"),
                "defensive_sleeve_return_pct": shadow.get("defensive_sleeve_return_pct"),
                "top5_positive_count": shadow.get("top5_positive_count"),
                "old_risk_off_was_stale": posture_stale,
            }
        ]
    )
    report = build_report(current, audit, readiness, master, shadow)
    return current, audit, readiness, report


def build_report(
    current: pd.DataFrame,
    audit: pd.DataFrame,
    readiness: pd.DataFrame,
    master: dict[str, Any],
    shadow: dict[str, Any],
) -> str:
    row = current.iloc[0].to_dict()
    ready = readiness.iloc[0].to_dict()
    return "\n".join(
        [
            "# HMM Current Posture Refresh",
            "",
            "Research/reporting only. No live trading, order placement, broker/execution calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
            "",
            "## Latest HMM Posture",
            "",
            f"- Date: **{row.get('date')}**",
            f"- HMM state: **{row.get('hmm_state')}**",
            f"- Semantic label: **{row.get('semantic_label')}**",
            f"- Posture: **{row.get('posture')}**",
            f"- Posture scaler / Old Pool A allocation: **{row.get('posture_scaler')}**",
            f"- Defensive sleeve allocation: **{row.get('defensive_sleeve_allocation')}**",
            f"- Recovery score: **{row.get('recovery_score')}** ({row.get('recovery_strength')})",
            f"- Data freshness: **{row.get('data_freshness_status')}**",
            f"- Previous persisted posture: **{row.get('previous_persisted_posture')}** on **{row.get('previous_persisted_hmm_date')}**",
            f"- Previous posture stale: **{row.get('posture_stale')}**",
            "",
            "## Recovery-State Readiness",
            "",
            f"- Recommended status: **{ready.get('recommended_status')}**",
            f"- Recovery probation supported: **{ready.get('recovery_probation_supported')}**",
            f"- Pool A status: **SHADOW_ONLY**",
            f"- Reason: {ready.get('reason')}",
            "",
            "## Comparisons",
            "",
            f"- master_regime.json: `{master.get('master_regime')}`; NIFTY `{master.get('master_nifty')}` vs SMA200 `{master.get('master_sma200')}`, gap `{master.get('master_gap_pct')}%`.",
            f"- Pool A shadow target basket: `{shadow.get('shadow_target_return_pct')}%`.",
            f"- NIFTY over same shadow window: `{shadow.get('nifty_return_pct')}%`.",
            f"- Defensive sleeve over same shadow window: `{shadow.get('defensive_sleeve_return_pct')}%`.",
            f"- Top 5 positive count: `{shadow.get('top5_positive_count')}/5`.",
            "",
            "## Audit Table",
            "",
            markdown_table(audit),
            "",
            "## Blunt Read",
            "",
            blunt_read(str(ready.get("recommended_status")), bool(ready.get("recovery_probation_supported"))),
        ]
    ) + "\n"


def blunt_read(status: str, probation_supported: bool) -> str:
    if status == "RISK_OFF_CONFIRMED":
        return "The old RISK_OFF posture was stale by date, but the refreshed HMM still confirms RISK_OFF. Pool A should remain shadow-only."
    if status == "BEAR_CONTINUE":
        return "HMM is less severe than RISK_OFF, but master regime and shadow breadth are not good enough. Keep Pool A shadow-only."
    if status == "RECOVERY_WATCH":
        return "Recovery is worth watching, but this is not enough for recovery probation. Keep Pool A shadow-only."
    if status == "RECOVERY_PROBATION_CANDIDATE" and probation_supported:
        return "Recovery probation is supported for research review only. It still needs explicit approval before any paper/live mutation."
    return "Data is not clean enough for a recovery call. Keep Pool A shadow-only."


def main() -> None:
    current, audit, readiness, report = build_outputs()
    current.to_csv(OUT_CURRENT, index=False)
    audit.to_csv(OUT_AUDIT, index=False)
    readiness.to_csv(OUT_READINESS, index=False)
    OUT_REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {OUT_CURRENT}")
    print(f"Wrote {OUT_AUDIT}")
    print(f"Wrote {OUT_READINESS}")
    print(f"Wrote {OUT_REPORT}")
    print(readiness.to_string(index=False))
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
