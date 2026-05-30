"""
Pool B PIT universe, survivorship, and corporate-action data-guard audit.

Research/data-integrity only. This script reads existing Pool B replay,
certification, universe, and local OHLCV artifacts and writes audit outputs
under reports/pool_b_certification/. It does not import broker/execution
modules and does not mutate runtime JSON state.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_b_certification"

PROD_REPLAY_DIR = ROOT / "reports" / "pool_b_production_replay"
POOL_B_REPLAY_DIR = ROOT / "reports" / "pool_b_replay"
DATA_FRESHNESS_SUMMARY = ROOT / "reports" / "data_freshness" / "research_data_freshness_gate_summary.csv"
STRATEGY_HEALTH_SNAPSHOT = ROOT / "reports" / "strategy_health" / "strategy_health_snapshot.csv"

APPROVED_UNIVERSE = ROOT / "approved_universe.json"
RAW_CACHE = ROOT / "archive" / "raw_nifty500_cache.csv"
MASTER_PARQUET = ROOT / "archive" / "nifty50_master_history.parquet"

SOURCE_FILES = {
    "production_simulator": ROOT / "research" / "pool_b_production_historical_simulator.py",
    "historical_replay": ROOT / "research" / "pool_b_historical_replay.py",
    "recovery_certification": ROOT / "research" / "pool_b_recovery_certification_audit.py",
    "variant_cap_audit": ROOT / "research" / "pool_b_recovery_variant_cap_audit.py",
    "swing_low_review": ROOT / "research" / "pool_b_swing_low_shadow_review.py",
    "swing_low_stop": ROOT / "research" / "pool_b_swing_low_stop_experiment.py",
    "scanner_reference": ROOT / "pool_b_scanner.py",
    "universe_py": ROOT / "universe.py",
    "dynamic_universe": ROOT / "dynamic_universe.py",
    "universe_sync": ROOT / "universe_sync.py",
}

OUTPUTS = {
    "summary": OUT_DIR / "pool_b_pit_survivorship_summary.csv",
    "universe_inventory": OUT_DIR / "pool_b_universe_source_inventory.csv",
    "symbol_survivorship": OUT_DIR / "pool_b_traded_symbol_survivorship_audit.csv",
    "corporate_symbol": OUT_DIR / "pool_b_corporate_action_symbol_audit.csv",
    "price_jump": OUT_DIR / "pool_b_price_jump_audit.csv",
    "freshness_static": OUT_DIR / "pool_b_freshness_static_classification.csv",
    "blocker_update": OUT_DIR / "pool_b_promotion_blocker_update.csv",
    "report": OUT_DIR / "pool_b_pit_survivorship_data_guard_report.md",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def base_symbol(value: Any) -> str:
    symbol = str(value).strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def ns_symbol(value: Any) -> str:
    symbol = base_symbol(value)
    return f"{symbol}.NS" if symbol else ""


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.tz_localize(None)


def pct_return_from_equity(series: pd.Series) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) < 2 or values.iloc[0] == 0:
        return None
    return float((values.iloc[-1] / values.iloc[0] - 1.0) * 100.0)


def max_drawdown_pct(series: pd.Series) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) < 2:
        return None
    peak = values.cummax()
    dd = values / peak - 1.0
    return float(dd.min() * 100.0)


def first_existing_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    lowered = {str(col).lower(): col for col in df.columns}
    for candidate in candidates:
        col = lowered.get(candidate.lower())
        if col is not None:
            return col
    return None


def load_approved_universe() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        raw = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    if not isinstance(raw, list):
        return set()
    return {ns_symbol(item) for item in raw if ns_symbol(item)}


def load_pool_b_trade_sources() -> dict[str, pd.DataFrame]:
    return {
        "production_trades": read_csv(PROD_REPLAY_DIR / "pool_b_production_trades.csv"),
        "production_positions": read_csv(PROD_REPLAY_DIR / "pool_b_production_positions.csv"),
        "assumption_replay_trades": read_csv(POOL_B_REPLAY_DIR / "pool_b_replay_trades.csv"),
    }


def collect_symbols(sources: dict[str, pd.DataFrame]) -> set[str]:
    symbols: set[str] = set()
    for df in sources.values():
        if df.empty:
            continue
        ticker_col = first_existing_col(df, ["ticker", "symbol"])
        if ticker_col:
            symbols.update(ns_symbol(value) for value in df[ticker_col].dropna())
    return {symbol for symbol in symbols if symbol}


def build_universe_source_inventory() -> tuple[pd.DataFrame, str, str]:
    rows: list[dict[str, Any]] = []
    production_text = read_text(SOURCE_FILES["production_simulator"])
    scanner_text = read_text(SOURCE_FILES["scanner_reference"])

    approved_dependency = "approved_universe.json" in production_text and "load_universe" in production_text
    raw_cache_dependency = "raw_nifty500_cache.csv" in production_text or "RAW_CACHE_FILE" in production_text
    scanner_runtime_current = "approved_universe.json" in scanner_text or "NIFTY 200" in scanner_text

    for key, path in SOURCE_FILES.items():
        text = read_text(path)
        rows.append(
            {
                "source_key": key,
                "file_path": str(path.relative_to(ROOT)) if path.exists() else str(path.relative_to(ROOT)),
                "exists": path.exists(),
                "mentions_approved_universe": "approved_universe.json" in text,
                "mentions_raw_cache": "raw_nifty500_cache" in text or "raw_nifty500_cache.csv" in text,
                "mentions_pit_or_point_in_time": any(term in text.lower() for term in ["point-in-time", "pit", "survivorship"]),
                "role": (
                    "REPLAY_ENGINE"
                    if key == "production_simulator"
                    else "RUNTIME_REFERENCE_ONLY"
                    if key == "scanner_reference"
                    else "AUDIT_OR_SUPPORT"
                ),
            }
        )

    rows.extend(
        [
            {
                "source_key": "approved_universe_json",
                "file_path": "approved_universe.json",
                "exists": APPROVED_UNIVERSE.exists(),
                "mentions_approved_universe": True,
                "mentions_raw_cache": False,
                "mentions_pit_or_point_in_time": False,
                "role": "CURRENT_UNIVERSE_LIST",
            },
            {
                "source_key": "raw_nifty500_cache",
                "file_path": "archive/raw_nifty500_cache.csv",
                "exists": RAW_CACHE.exists(),
                "mentions_approved_universe": False,
                "mentions_raw_cache": True,
                "mentions_pit_or_point_in_time": False,
                "role": "LOCAL_PRICE_ARCHIVE_NOT_MEMBERSHIP_HISTORY",
            },
        ]
    )

    if approved_dependency:
        verdict = "CURRENT_UNIVERSE_DERIVED"
        reason = "Pool B production historical simulator loads the current approved_universe.json; no PIT membership file was found."
    elif "historical signal" in production_text.lower():
        verdict = "PIT_CONFIRMED"
        reason = "Replay source appears to consume historical signal membership."
    else:
        verdict = "UNKNOWN"
        reason = "Universe source could not be proven from inspected files."

    if raw_cache_dependency and scanner_runtime_current:
        reason += " Local OHLCV history is archived, but membership selection is still current-universe-derived."

    return pd.DataFrame(rows), verdict, reason


def load_local_price_cache(symbols: set[str]) -> pd.DataFrame:
    bases = {base_symbol(symbol) for symbol in symbols}
    if not RAW_CACHE.exists():
        return pd.DataFrame()
    try:
        raw = pd.read_csv(RAW_CACHE, usecols=["Date", "Ticker", "Close"])
    except Exception:
        return pd.DataFrame()
    raw["Ticker"] = raw["Ticker"].astype(str).str.upper().map(base_symbol)
    raw = raw[raw["Ticker"].isin(bases)].copy()
    if raw.empty:
        return raw
    raw["date"] = parse_dates(raw["Date"])
    raw["close"] = pd.to_numeric(raw["Close"], errors="coerce")
    raw = raw.dropna(subset=["date"])
    return raw[["date", "Ticker", "close"]].sort_values(["Ticker", "date"])


def build_symbol_audits(
    sources: dict[str, pd.DataFrame],
    symbols: set[str],
    approved: set[str],
    price_cache: pd.DataFrame,
    universe_verdict: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    price_by_symbol: dict[str, pd.DataFrame] = {}
    if not price_cache.empty:
        for ticker, group in price_cache.groupby("Ticker"):
            price_by_symbol[ns_symbol(ticker)] = group.sort_values("date").copy()

    survivorship_rows: list[dict[str, Any]] = []
    corporate_rows: list[dict[str, Any]] = []
    jump_rows: list[dict[str, Any]] = []

    for symbol in sorted(symbols):
        counts: dict[str, int] = {}
        dates: list[pd.Timestamp] = []
        trade_outliers = 0
        worst_trade_return = math.nan
        best_trade_return = math.nan

        for source_name, df in sources.items():
            counts[source_name] = 0
            if df.empty:
                continue
            ticker_col = first_existing_col(df, ["ticker", "symbol"])
            if not ticker_col:
                continue
            sub = df[df[ticker_col].map(ns_symbol) == symbol].copy()
            counts[source_name] = int(len(sub))
            for date_col in ["date", "entry_date", "exit_date"]:
                col = first_existing_col(sub, [date_col])
                if col:
                    dates.extend(parse_dates(sub[col]).dropna().tolist())

            return_col = first_existing_col(sub, ["return_pct", "pnl_pct"])
            if return_col:
                ret = pd.to_numeric(sub[return_col], errors="coerce").dropna()
                if not ret.empty:
                    # assumption replay return_pct is often decimal; production pnl_pct is percentage.
                    if ret.abs().median() <= 2.0:
                        ret_pct = ret * 100.0
                    else:
                        ret_pct = ret
                    trade_outliers += int(((ret_pct > 50.0) | (ret_pct < -30.0)).sum())
                    worst_trade_return = float(min(worst_trade_return, ret_pct.min())) if not math.isnan(worst_trade_return) else float(ret_pct.min())
                    best_trade_return = float(max(best_trade_return, ret_pct.max())) if not math.isnan(best_trade_return) else float(ret_pct.max())

        prices = price_by_symbol.get(symbol, pd.DataFrame())
        has_price_chain = not prices.empty
        price_min = prices["date"].min().date().isoformat() if has_price_chain else ""
        price_max = prices["date"].max().date().isoformat() if has_price_chain else ""
        suspicious_jump_count = 0
        near_zero_count = 0
        duplicate_date_count = 0
        missing_close_count = 0
        max_abs_one_day_return = math.nan

        if has_price_chain:
            prices = prices.sort_values("date").copy()
            prices["daily_return"] = prices["close"].pct_change()
            jump_mask = prices["daily_return"].abs() > 0.25
            suspicious_jump_count = int(jump_mask.sum())
            near_zero_count = int((prices["close"] <= 0.01).sum())
            duplicate_date_count = int(prices["date"].duplicated().sum())
            missing_close_count = int(prices["close"].isna().sum())
            max_abs_one_day_return = float(prices["daily_return"].abs().max() * 100.0) if prices["daily_return"].notna().any() else math.nan
            for _, jump in prices[jump_mask].iterrows():
                jump_rows.append(
                    {
                        "symbol": symbol,
                        "audit_type": "PRICE_JUMP",
                        "date": jump["date"].date().isoformat(),
                        "one_day_return_pct": float(jump["daily_return"] * 100.0),
                        "close": float(jump["close"]) if pd.notna(jump["close"]) else math.nan,
                        "threshold": "ABS_RETURN_GT_25_PCT",
                        "status": "MANUAL_REVIEW_REQUIRED",
                    }
                )

        if trade_outliers:
            jump_rows.append(
                {
                    "symbol": symbol,
                    "audit_type": "TRADE_RETURN_OUTLIER",
                    "date": "",
                    "one_day_return_pct": "",
                    "close": "",
                    "threshold": "TRADE_RETURN_GT_50_OR_LT_MINUS_30_PCT",
                    "status": "MANUAL_REVIEW_REQUIRED",
                }
            )

        in_approved = symbol in approved
        if universe_verdict == "CURRENT_UNIVERSE_DERIVED":
            survivorship_status = "SURVIVORSHIP_RISK_HIGH" if in_approved else "SURVIVORSHIP_RISK_MEDIUM"
        elif not in_approved:
            survivorship_status = "SURVIVORSHIP_RISK_MEDIUM"
        else:
            survivorship_status = "UNKNOWN"

        if not has_price_chain:
            ca_status = "UNKNOWN_NO_PRICE_CHAIN"
        elif suspicious_jump_count or near_zero_count or duplicate_date_count or missing_close_count:
            ca_status = "MANUAL_REVIEW_REQUIRED"
        elif trade_outliers:
            ca_status = "MANUAL_REVIEW_REQUIRED"
        else:
            ca_status = "VERIFIED_ADJUSTED_PROXY"

        first_date = min(dates).date().isoformat() if dates else ""
        last_date = max(dates).date().isoformat() if dates else ""
        survivorship_rows.append(
            {
                "symbol": symbol,
                "first_trade_date": first_date,
                "last_trade_date": last_date,
                "production_trade_count": counts.get("production_trades", 0),
                "production_position_count": counts.get("production_positions", 0),
                "assumption_replay_trade_count": counts.get("assumption_replay_trades", 0),
                "still_in_approved_universe": in_approved,
                "missing_from_approved_universe": not in_approved,
                "has_local_price_chain": has_price_chain,
                "price_min_date": price_min,
                "price_max_date": price_max,
                "apparent_delisted_or_symbol_changed": "UNKNOWN" if not has_price_chain else "NOT_INFERRED",
                "survivorship_status": survivorship_status,
                "evidence_note": (
                    "Current approved universe dependency means traded survivors do not prove delisted representation."
                    if in_approved and universe_verdict == "CURRENT_UNIVERSE_DERIVED"
                    else "Symbol membership evidence is partial."
                ),
            }
        )

        corporate_rows.append(
            {
                "symbol": symbol,
                "has_local_price_chain": has_price_chain,
                "price_min_date": price_min,
                "price_max_date": price_max,
                "suspicious_price_jump_count": suspicious_jump_count,
                "near_zero_price_count": near_zero_count,
                "duplicate_date_count": duplicate_date_count,
                "missing_close_count": missing_close_count,
                "max_abs_one_day_return_pct": max_abs_one_day_return,
                "suspicious_trade_return_outlier_count": trade_outliers,
                "worst_trade_return_pct": worst_trade_return,
                "best_trade_return_pct": best_trade_return,
                "corporate_action_status": ca_status,
                "dividend_treatment": "ADJUSTED_PRICE_PROXY_ASSUMED" if has_price_chain else "UNKNOWN",
            }
        )

    if not jump_rows:
        jump_rows.append(
            {
                "symbol": "ALL_POOL_B_TRADED_SYMBOLS",
                "audit_type": "PRICE_AND_TRADE_RETURN_SCAN",
                "date": "",
                "one_day_return_pct": "",
                "close": "",
                "threshold": "ABS_PRICE_RETURN_GT_25_PCT_OR_TRADE_RETURN_OUTLIER",
                "status": "NO_SUSPICIOUS_EVENTS_FOUND_IN_LOCAL_AUDIT",
            }
        )

    return pd.DataFrame(survivorship_rows), pd.DataFrame(corporate_rows), pd.DataFrame(jump_rows)


def file_max_date(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    date_cols = [col for col in df.columns if "date" in str(col).lower()]
    dates: list[pd.Timestamp] = []
    for col in date_cols:
        parsed = parse_dates(df[col]).dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    if not dates:
        return ""
    return max(dates).date().isoformat()


def file_info(path: Path) -> dict[str, Any]:
    df = read_csv(path)
    return {
        "file_path": str(path.relative_to(ROOT)),
        "exists": path.exists(),
        "row_count": int(len(df)) if not df.empty else 0,
        "max_date": file_max_date(df),
        "modified_time": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds") if path.exists() else "",
    }


def build_freshness_static_classification() -> pd.DataFrame:
    freshness = read_csv(DATA_FRESHNESS_SUMMARY)
    pool_b_gate = ""
    stale_files = ""
    if not freshness.empty and "strategy_area" in freshness.columns:
        row = freshness[freshness["strategy_area"].astype(str) == "POOL_B_RECOVERY"]
        if not row.empty:
            pool_b_gate = str(row.iloc[0].get("freshness_gate", ""))
            stale_files = str(row.iloc[0].get("stale_files", ""))

    candidates = [
        PROD_REPLAY_DIR / "pool_b_production_equity_curve.csv",
        PROD_REPLAY_DIR / "pool_b_production_trades.csv",
        PROD_REPLAY_DIR / "pool_b_production_positions.csv",
        PROD_REPLAY_DIR / "pool_b_production_summary.csv",
        OUT_DIR / "pool_b_recovery_chain_refresh_audit.csv",
        OUT_DIR / "pool_b_recovery_refreshed_summary.csv",
        OUT_DIR / "pool_b_certification_summary.csv",
        OUT_DIR / "pool_b_exit_variant_comparison.csv",
        OUT_DIR / "pool_b_health_cap_sweep.csv",
        OUT_DIR / "pool_b_variant_cap_audit_report.md",
    ]

    rows: list[dict[str, Any]] = []
    for path in candidates:
        info = file_info(path)
        name = path.name
        if "production_trades" in name or "production_positions" in name:
            classification = "STALE_NEEDS_REBUILD"
            decision = "STALE_BECAUSE_CHAIN_NEEDS_REBUILD_FOR_LIVE_LIKE_WATCH_MONITORING"
        elif "production_equity_curve" in name or "production_summary" in name:
            classification = "HISTORICAL_REPLAY_STATIC"
            decision = "ACCEPTABLE_STATIC_REPLAY_EVIDENCE_BUT_NOT_ACTIVE_PROMOTION_EVIDENCE"
        elif "report.md" in name:
            classification = "RESEARCH_STATIC"
            decision = "REPORT_STATIC_NOT_LIVE_DATA"
        else:
            classification = "HISTORICAL_REPLAY_STATIC"
            decision = "ACCEPTABLE_STATIC_RESEARCH_AUDIT_OUTPUT"

        rows.append(
            {
                **info,
                "current_pool_b_freshness_gate": pool_b_gate,
                "current_stale_file_count": stale_files,
                "static_classification": classification,
                "stale_warning_decision": decision,
                "reason": (
                    "Production trade/position ledgers are stale relative to freshness gate."
                    if classification == "STALE_NEEDS_REBUILD"
                    else "Historical certification output is static evidence unless Pool B is being promoted."
                ),
            }
        )

    return pd.DataFrame(rows)


def build_blocker_update(
    universe_verdict: str,
    survivorship_df: pd.DataFrame,
    corporate_df: pd.DataFrame,
    freshness_df: pd.DataFrame,
) -> pd.DataFrame:
    missing_price_chains = int((corporate_df["has_local_price_chain"] == False).sum()) if not corporate_df.empty else 0
    suspicious_symbols = int((corporate_df["corporate_action_status"] == "MANUAL_REVIEW_REQUIRED").sum()) if not corporate_df.empty else 0
    high_survivorship = int((survivorship_df["survivorship_status"] == "SURVIVORSHIP_RISK_HIGH").sum()) if not survivorship_df.empty else 0
    stale_needs_rebuild = int((freshness_df["static_classification"] == "STALE_NEEDS_REBUILD").sum()) if not freshness_df.empty else 0

    if suspicious_symbols or missing_price_chains:
        ca_status = "WATCH_BLOCKER"
        ca_reason = f"{suspicious_symbols} symbols require manual review; {missing_price_chains} symbols lack local price chain."
    else:
        ca_status = "REDUCED_TO_WARN"
        ca_reason = "No local price-jump or trade-return outliers found, but dividend/corporate-action proof remains adjusted-price-proxy based."

    rows = [
        {
            "blocker": "freshness",
            "status": "WATCH_BLOCKER" if stale_needs_rebuild else "REDUCED_TO_WARN",
            "evidence": f"{stale_needs_rebuild} Pool B production trade/position files classified STALE_NEEDS_REBUILD.",
            "promotion_impact": "Blocks ACTIVE promotion; WATCH can continue with warning.",
        },
        {
            "blocker": "corporate_action_data_guard",
            "status": ca_status,
            "evidence": ca_reason,
            "promotion_impact": "Adjusted-price proxy is research-acceptable but not full production-grade proof.",
        },
        {
            "blocker": "survivorship_current_universe",
            "status": "WATCH_BLOCKER" if high_survivorship else "UNKNOWN",
            "evidence": f"{high_survivorship} traded symbols remain current-universe survivors; delisted representation is not proven.",
            "promotion_impact": "Pool B cannot move ACTIVE until non-survivor/delisted coverage is proven or explicitly scoped.",
        },
        {
            "blocker": "pit_universe",
            "status": "WATCH_BLOCKER" if universe_verdict == "CURRENT_UNIVERSE_DERIVED" else "UNKNOWN",
            "evidence": f"Universe source verdict: {universe_verdict}.",
            "promotion_impact": "PIT universe remains unconfirmed.",
        },
        {
            "blocker": "close_based_replay_assumption",
            "status": "WATCH_BLOCKER",
            "evidence": "Pool B production replay documents close-based fills/exits and intraday stop execution not modeled.",
            "promotion_impact": "Requires execution-model or slippage sensitivity before promotion.",
        },
        {
            "blocker": "production_faithful_exit_mode_mismatch",
            "status": "WATCH_BLOCKER",
            "evidence": "B_RECOVERY_TREND is best raw-return research candidate; A_BASELINE remains production-faithful default.",
            "promotion_impact": "Best research mode is not yet production-faithful.",
        },
        {
            "blocker": "swing_low_guard_evidence",
            "status": "WATCH_BLOCKER",
            "evidence": "Swing-low guard remains review/shadow-only.",
            "promotion_impact": "Keep as shadow evidence, not live exit logic.",
        },
        {
            "blocker": "cap_policy_evidence",
            "status": "REDUCED_TO_WARN",
            "evidence": "Variant/cap audit exists; Pool B is not included in V0.8 Simple Core and remains WATCH-capped.",
            "promotion_impact": "Cap policy supports WATCH-only usage, not ACTIVE.",
        },
    ]
    return pd.DataFrame(rows)


def build_summary(
    universe_verdict: str,
    universe_reason: str,
    survivorship_df: pd.DataFrame,
    corporate_df: pd.DataFrame,
    freshness_df: pd.DataFrame,
    blocker_df: pd.DataFrame,
) -> pd.DataFrame:
    refreshed = read_csv(OUT_DIR / "pool_b_recovery_refreshed_summary.csv")
    row = refreshed.iloc[0].to_dict() if not refreshed.empty else {}
    suspicious_symbols = int((corporate_df["corporate_action_status"] == "MANUAL_REVIEW_REQUIRED").sum()) if not corporate_df.empty else 0
    missing_price_chains = int((corporate_df["has_local_price_chain"] == False).sum()) if not corporate_df.empty else 0
    high_survivorship = int((survivorship_df["survivorship_status"] == "SURVIVORSHIP_RISK_HIGH").sum()) if not survivorship_df.empty else 0
    stale_needs_rebuild = int((freshness_df["static_classification"] == "STALE_NEEDS_REBUILD").sum()) if not freshness_df.empty else 0
    active_blockers = int(blocker_df["status"].isin(["BLOCKING", "WATCH_BLOCKER", "UNKNOWN"]).sum()) if not blocker_df.empty else 0

    if universe_verdict == "CURRENT_UNIVERSE_DERIVED":
        survivorship_verdict = "SURVIVORSHIP_CURRENT_UNIVERSE_RISK_NOT_CLEARED"
    else:
        survivorship_verdict = "SURVIVORSHIP_UNKNOWN"

    if suspicious_symbols or missing_price_chains:
        ca_verdict = "MANUAL_REVIEW_REQUIRED"
    else:
        ca_verdict = "REDUCED_TO_WARN_ADJUSTED_PROXY"

    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_RECOVERY",
                "universe_source_verdict": universe_verdict,
                "universe_source_reason": universe_reason,
                "unique_traded_symbols": int(len(survivorship_df)),
                "symbols_in_current_approved_universe": int(survivorship_df["still_in_approved_universe"].sum()) if not survivorship_df.empty else 0,
                "symbols_missing_from_current_approved_universe": int(survivorship_df["missing_from_approved_universe"].sum()) if not survivorship_df.empty else 0,
                "survivorship_verdict": survivorship_verdict,
                "corporate_action_verdict": ca_verdict,
                "symbols_requiring_manual_corporate_action_review": suspicious_symbols,
                "symbols_without_local_price_chain": missing_price_chains,
                "freshness_classification": "STALE_SPLIT_STATIC_REPLAY_AND_REBUILD_REQUIRED" if stale_needs_rebuild else "RESEARCH_STATIC",
                "stale_files_needing_rebuild": stale_needs_rebuild,
                "updated_health_recommendation": "WATCH_WITH_DATA_GUARD_WARNINGS",
                "can_promote_active": "NO",
                "router_permission": row.get("strategy_health_permission", "shadow_or_tiny_paper_only"),
                "known_return_pct": row.get("pool_b_return_pct", ""),
                "known_max_drawdown_pct": row.get("pool_b_max_drawdown_pct", ""),
                "best_research_variant": row.get("best_research_variant_by_return", "B_RECOVERY_TREND"),
                "production_faithful_default": row.get("production_faithful_default", "A_BASELINE"),
                "active_blocker_or_unknown_count": active_blockers,
                "no_production_mutation": True,
            }
        ]
    )


def build_report(
    summary: pd.DataFrame,
    universe_inventory: pd.DataFrame,
    survivorship: pd.DataFrame,
    corporate: pd.DataFrame,
    jumps: pd.DataFrame,
    freshness: pd.DataFrame,
    blockers: pd.DataFrame,
) -> str:
    s = summary.iloc[0].to_dict()
    blocker_lines = "\n".join(
        f"- {row.blocker}: {row.status} - {row.evidence}" for row in blockers.itertuples(index=False)
    )
    top_corporate = corporate.sort_values(
        ["suspicious_price_jump_count", "suspicious_trade_return_outlier_count"], ascending=False
    ).head(10)
    corp_lines = "\n".join(
        f"- {row.symbol}: {row.corporate_action_status}, jumps={row.suspicious_price_jump_count}, trade_outliers={row.suspicious_trade_return_outlier_count}"
        for row in top_corporate.itertuples(index=False)
    )
    freshness_lines = "\n".join(
        f"- {Path(row.file_path).name}: {row.static_classification} / {row.stale_warning_decision}"
        for row in freshness.itertuples(index=False)
    )
    suspicious_event_count = 0 if jumps.empty else int((jumps["status"] == "MANUAL_REVIEW_REQUIRED").sum())

    return f"""# Pool B PIT Survivorship and Data-Guard Audit

## Executive Verdict
Pool B Recovery should remain **WATCH_WITH_DATA_GUARD_WARNINGS**. The audit found that the production-faithful historical simulator is **{s['universe_source_verdict']}**, so PIT universe proof is not cleared. Corporate-action checks are **{s['corporate_action_verdict']}** based on the local OHLCV and trade-return scan, but this remains an adjusted-price proxy rather than full corporate-action proof.

No live trading, order placement, router mutation, runtime JSON mutation, or approved-universe edits were performed.

## Universe Source Verdict
Verdict: **{s['universe_source_verdict']}**

Reason: {s['universe_source_reason']}

The local OHLCV archive is useful price evidence, but it is not proof of historical membership. Because Pool B uses the current approved universe for the production-faithful replay, survivorship/current-universe bias remains a WATCH blocker.

## Survivorship Findings
- Unique traded symbols audited: {s['unique_traded_symbols']}
- Symbols still in current approved universe: {s['symbols_in_current_approved_universe']}
- Symbols missing from current approved universe: {s['symbols_missing_from_current_approved_universe']}
- Survivorship verdict: **{s['survivorship_verdict']}**

All-or-most traded names still appearing in the current approved universe is not a clean bill of health. It means delisted or symbol-changed representation is not proven.

## Corporate-Action Findings
- Corporate-action verdict: **{s['corporate_action_verdict']}**
- Symbols requiring manual review: {s['symbols_requiring_manual_corporate_action_review']}
- Symbols without local price chain: {s['symbols_without_local_price_chain']}
- Suspicious event rows requiring manual review: {suspicious_event_count}

Top corporate-action scan rows:
{corp_lines if corp_lines else "- No rows available."}

## Freshness and Static Classification
Freshness verdict: **{s['freshness_classification']}**

Pool B's stale warning is split into two cases:
- Historical replay/certification outputs can be treated as static research evidence.
- Production trades/positions are stale for live-like WATCH monitoring and need a rebuild before any stronger certification.

{freshness_lines}

## Updated Blockers
{blocker_lines}

## Updated Pool B Health Recommendation
Recommendation: **{s['updated_health_recommendation']}**

Pool B should not be promoted to ACTIVE. `B_RECOVERY_TREND` remains the best raw-return research candidate, while `A_BASELINE` remains the production-faithful default. `C_HYBRID_PARTIAL` remains assumption-based/research-only.

## Exact Next Task
Rebuild the Pool B production trade and position chain through the latest available market date, then rerun this audit and the data freshness guard. That is the highest-leverage next step because it separates genuine stale live-like evidence from static historical certification evidence.

## No-Production-Mutation Disclaimer
This audit is research/data-integrity reporting only. It does not call broker or execution modules, does not run `paper_trader.py`, does not edit `paper_trades.json`, does not edit `master_regime.json`, does not modify Pool A/Pool B live execution logic, and does not modify `approved_universe.json`.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    approved = load_approved_universe()
    trade_sources = load_pool_b_trade_sources()
    symbols = collect_symbols(trade_sources)

    universe_inventory, universe_verdict, universe_reason = build_universe_source_inventory()
    price_cache = load_local_price_cache(symbols)
    survivorship, corporate, jumps = build_symbol_audits(trade_sources, symbols, approved, price_cache, universe_verdict)
    freshness = build_freshness_static_classification()
    blockers = build_blocker_update(universe_verdict, survivorship, corporate, freshness)
    summary = build_summary(universe_verdict, universe_reason, survivorship, corporate, freshness, blockers)
    report = build_report(summary, universe_inventory, survivorship, corporate, jumps, freshness, blockers)

    universe_inventory.to_csv(OUTPUTS["universe_inventory"], index=False)
    survivorship.to_csv(OUTPUTS["symbol_survivorship"], index=False)
    corporate.to_csv(OUTPUTS["corporate_symbol"], index=False)
    jumps.to_csv(OUTPUTS["price_jump"], index=False)
    freshness.to_csv(OUTPUTS["freshness_static"], index=False)
    blockers.to_csv(OUTPUTS["blocker_update"], index=False)
    summary.to_csv(OUTPUTS["summary"], index=False)
    OUTPUTS["report"].write_text(report, encoding="utf-8")

    print(f"Wrote Pool B PIT/survivorship/data-guard audit to {OUT_DIR}")


if __name__ == "__main__":
    main()
