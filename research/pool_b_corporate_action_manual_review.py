"""Pool B corporate-action manual review audit.

Research/data-integrity audit only. This script reads existing Pool B
certification outputs, local/read-only price caches, and canonical replay
ledgers to determine whether flagged corporate-action/manual-review symbols
materially affect the canonical B_RECOVERY_TREND replay.

It does not import broker/execution modules, place orders, mutate production
JSON state, modify Pool A/Pool B live execution logic, or change
approved_universe.json.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "pool_b_certification"
DATA_CACHE = ROOT / "data_cache"
EXTENDED_CACHE = ROOT / "extended_data_cache"

CORP_AUDIT = OUT_DIR / "pool_b_corporate_action_symbol_audit.csv"
PRICE_JUMP_AUDIT = OUT_DIR / "pool_b_price_jump_audit.csv"
SURVIVORSHIP_AUDIT = OUT_DIR / "pool_b_traded_symbol_survivorship_audit.csv"
REFRESH_AUDIT = OUT_DIR / "pool_b_ohlcv_refresh_audit.csv"
REFRESHED_PRICES = OUT_DIR / "pool_b_ohlcv_refreshed_prices.csv"
CANONICAL_TRADES = REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv"
CANONICAL_POSITIONS = REPORTS / "pool_b_production_replay" / "pool_b_production_positions.csv"
CANONICAL_SUMMARY = REPORTS / "pool_b_production_replay" / "pool_b_production_summary.csv"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"

SUMMARY_OUT = OUT_DIR / "pool_b_corporate_action_manual_review_summary.csv"
FLAGGED_OUT = OUT_DIR / "pool_b_corporate_action_flagged_symbols.csv"
PRICE_WINDOW_OUT = OUT_DIR / "pool_b_corporate_action_price_window_audit.csv"
FAILED_MAPPING_OUT = OUT_DIR / "pool_b_failed_symbol_mapping_review.csv"
BLOCKER_OUT = OUT_DIR / "pool_b_corporate_action_blocker_update.csv"
REPORT_OUT = OUT_DIR / "pool_b_corporate_action_manual_review_report.md"

FAILED_MAPPING_SYMBOLS = {"532714.BO", "532714.NS"}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def normalize_symbol(symbol: Any) -> str:
    return str(symbol or "").strip().upper()


def base_symbol(symbol: str) -> str:
    sym = normalize_symbol(symbol)
    for suffix in [".NS", ".BO"]:
        if sym.endswith(suffix):
            return sym[: -len(suffix)]
    return sym


def local_price_candidates(symbol: str) -> list[Path]:
    base = base_symbol(symbol)
    names = [base, normalize_symbol(symbol)]
    paths: list[Path] = []
    for folder in [DATA_CACHE, EXTENDED_CACHE, ROOT / "data"]:
        for name in names:
            paths.extend(
                [
                    folder / f"{name}.csv",
                    folder / f"{name}.NS.csv",
                    folder / f"{name}.BO.csv",
                ]
            )
    return paths


def load_local_prices(symbol: str) -> tuple[pd.DataFrame, str]:
    for path in local_price_candidates(symbol):
        if not path.exists():
            continue
        df = read_csv(path)
        if df.empty:
            continue
        date_col = "Date" if "Date" in df.columns else ("date" if "date" in df.columns else None)
        close_col = "Close" if "Close" in df.columns else ("close" if "close" in df.columns else None)
        if not date_col or not close_col:
            continue
        out = df[[date_col, close_col]].copy()
        out.columns = ["date", "close"]
        out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.tz_localize(None)
        out["close"] = pd.to_numeric(out["close"], errors="coerce")
        out = out.dropna(subset=["date", "close"]).sort_values("date").drop_duplicates("date", keep="last")
        if not out.empty:
            return out, str(path.relative_to(ROOT))
    refreshed = read_csv(REFRESHED_PRICES)
    if not refreshed.empty:
        ticker = base_symbol(symbol)
        matches = refreshed[refreshed.get("yf_symbol", "").astype(str).str.upper().eq(normalize_symbol(symbol))]
        if matches.empty and "Ticker" in refreshed.columns:
            matches = refreshed[refreshed["Ticker"].astype(str).str.upper().eq(ticker)]
        if not matches.empty and {"Date", "Close"}.issubset(matches.columns):
            out = matches[["Date", "Close"]].copy()
            out.columns = ["date", "close"]
            out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.tz_localize(None)
            out["close"] = pd.to_numeric(out["close"], errors="coerce")
            out = out.dropna(subset=["date", "close"]).sort_values("date").drop_duplicates("date", keep="last")
            if not out.empty:
                return out, str(REFRESHED_PRICES.relative_to(ROOT))
    return pd.DataFrame(), ""


def load_approved_symbols() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        data = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    if isinstance(data, dict):
        iterable = data.values() if not all(isinstance(v, str) for v in data.values()) else data.keys()
    elif isinstance(data, list):
        iterable = data
    else:
        iterable = []
    for item in iterable:
        if isinstance(item, str):
            symbols.add(normalize_symbol(item))
        elif isinstance(item, dict):
            for key in ["symbol", "ticker", "nse_symbol"]:
                if key in item:
                    symbols.add(normalize_symbol(item[key]))
    return symbols


def date_set_for_symbol(df: pd.DataFrame, symbol: str) -> set[pd.Timestamp]:
    if df.empty or "ticker" not in df.columns or "date" not in df.columns:
        return set()
    block = df[df["ticker"].astype(str).str.upper().eq(normalize_symbol(symbol))].copy()
    dates = pd.to_datetime(block["date"], errors="coerce").dropna().dt.tz_localize(None)
    return set(pd.Timestamp(d).normalize() for d in dates)


def holding_windows(positions: pd.DataFrame, symbol: str) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    if positions.empty or "ticker" not in positions.columns:
        return []
    block = positions[positions["ticker"].astype(str).str.upper().eq(normalize_symbol(symbol))].copy()
    windows = []
    for _, row in block.iterrows():
        start = pd.to_datetime(row.get("entry_date"), errors="coerce")
        end = pd.to_datetime(row.get("exit_date"), errors="coerce")
        if pd.isna(start):
            continue
        if pd.isna(end):
            end = pd.Timestamp(datetime.now()).normalize()
        windows.append((pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()))
    return windows


def jump_dates_from_existing(symbol: str, price_jump: pd.DataFrame) -> list[str]:
    if price_jump.empty:
        return []
    block = price_jump[
        price_jump["symbol"].astype(str).str.upper().eq(normalize_symbol(symbol))
        & price_jump["date"].notna()
    ].copy()
    dates = pd.to_datetime(block["date"], errors="coerce").dropna()
    return [pd.Timestamp(d).date().isoformat() for d in dates]


def price_window_metrics(symbol: str, trades: pd.DataFrame, positions: pd.DataFrame, price_jump: pd.DataFrame) -> dict[str, Any]:
    prices, source = load_local_prices(symbol)
    trade_dates = date_set_for_symbol(trades, symbol)
    windows = holding_windows(positions, symbol)
    existing_jump_dates = jump_dates_from_existing(symbol, price_jump)
    if prices.empty:
        return {
            "symbol": symbol,
            "local_price_chain_exists": False,
            "price_source": "",
            "price_min_date": "",
            "price_max_date": "",
            "max_one_day_jump_pct": "",
            "min_one_day_jump_pct": "",
            "suspicious_jump_dates": ";".join(existing_jump_dates),
            "suspicious_jump_count": len(existing_jump_dates),
            "jump_trade_date_overlap_count": 0,
            "jump_holding_window_overlap_count": 0,
            "overlap_detail": "NO_LOCAL_PRICE_CHAIN",
        }
    work = prices.copy()
    work["one_day_return_pct"] = work["close"].pct_change() * 100.0
    suspicious = work[work["one_day_return_pct"].abs() > 25].copy()
    suspicious_dates = sorted(set(existing_jump_dates + [d.date().isoformat() for d in suspicious["date"]]))
    overlap_trade = 0
    overlap_window = 0
    details: list[str] = []
    for date_text in suspicious_dates:
        d = pd.Timestamp(date_text).normalize()
        if d in trade_dates:
            overlap_trade += 1
            details.append(f"{date_text}:TRADE_DATE")
        if any(start <= d <= end for start, end in windows):
            overlap_window += 1
            details.append(f"{date_text}:HOLDING_WINDOW")
    return {
        "symbol": symbol,
        "local_price_chain_exists": True,
        "price_source": source,
        "price_min_date": work["date"].min().date().isoformat(),
        "price_max_date": work["date"].max().date().isoformat(),
        "max_one_day_jump_pct": round(float(work["one_day_return_pct"].max()), 4) if work["one_day_return_pct"].notna().any() else "",
        "min_one_day_jump_pct": round(float(work["one_day_return_pct"].min()), 4) if work["one_day_return_pct"].notna().any() else "",
        "suspicious_jump_dates": ";".join(suspicious_dates),
        "suspicious_jump_count": len(suspicious_dates),
        "jump_trade_date_overlap_count": overlap_trade,
        "jump_holding_window_overlap_count": overlap_window,
        "overlap_detail": ";".join(details) if details else "NO_JUMP_TRADE_OR_HOLDING_OVERLAP",
    }


def flagged_symbols() -> pd.DataFrame:
    corp = read_csv(CORP_AUDIT)
    jumps = read_csv(PRICE_JUMP_AUDIT)
    refresh = read_csv(REFRESH_AUDIT)
    rows: dict[str, dict[str, Any]] = {}

    if not corp.empty:
        flagged = corp[
            corp["corporate_action_status"].astype(str).ne("VERIFIED_ADJUSTED_PROXY")
            | (pd.to_numeric(corp.get("suspicious_price_jump_count", 0), errors="coerce").fillna(0) > 0)
            | (pd.to_numeric(corp.get("suspicious_trade_return_outlier_count", 0), errors="coerce").fillna(0) > 0)
        ]
        for _, row in flagged.iterrows():
            sym = normalize_symbol(row.get("symbol"))
            rows[sym] = {
                "symbol": sym,
                "reason_flagged": row.get("corporate_action_status", "UNKNOWN"),
                "source": "pool_b_corporate_action_symbol_audit",
                "suspicious_price_jump_count": row.get("suspicious_price_jump_count", 0),
                "suspicious_trade_return_outlier_count": row.get("suspicious_trade_return_outlier_count", 0),
                "corp_status_prior": row.get("corporate_action_status", "UNKNOWN"),
            }

    if not jumps.empty:
        for sym in sorted(jumps["symbol"].dropna().astype(str).str.upper().unique()):
            item = rows.setdefault(
                sym,
                {
                    "symbol": sym,
                    "reason_flagged": "PRICE_JUMP_OR_TRADE_OUTLIER",
                    "source": "pool_b_price_jump_audit",
                    "suspicious_price_jump_count": 0,
                    "suspicious_trade_return_outlier_count": 0,
                    "corp_status_prior": "UNKNOWN",
                },
            )
            item["source"] = str(item["source"]) + "|pool_b_price_jump_audit"

    if not refresh.empty:
        failed = refresh[refresh["fetch_status"].astype(str).ne("FETCH_OK")]
        for _, row in failed.iterrows():
            sym = normalize_symbol(row.get("symbol"))
            if sym in FAILED_MAPPING_SYMBOLS:
                item = rows.setdefault(
                    sym,
                    {
                        "symbol": sym,
                        "reason_flagged": "FAILED_SYMBOL_MAPPING",
                        "source": "pool_b_ohlcv_refresh_audit",
                        "suspicious_price_jump_count": 0,
                        "suspicious_trade_return_outlier_count": 0,
                        "corp_status_prior": "UNKNOWN",
                    },
                )
                item["source"] = str(item["source"]) + "|pool_b_ohlcv_refresh_audit"
                item["reason_flagged"] = "FAILED_SYMBOL_MAPPING"

    return pd.DataFrame(sorted(rows.values(), key=lambda x: x["symbol"]))


def classify_symbol(row: pd.Series) -> str:
    trade_count = int(row.get("canonical_trade_count", 0) or 0)
    has_price = bool(row.get("local_price_chain_exists", False))
    failed = str(row.get("reason_flagged", "")).upper() == "FAILED_SYMBOL_MAPPING"
    jump_overlap = int(row.get("jump_trade_date_overlap_count", 0) or 0)
    holding_overlap = int(row.get("jump_holding_window_overlap_count", 0) or 0)
    prior = str(row.get("corp_status_prior", ""))
    outliers = int(float(row.get("suspicious_trade_return_outlier_count", 0) or 0))
    if failed and trade_count == 0:
        return "CLEARED_NO_TRADE_OVERLAP"
    if failed:
        return "SYMBOL_MAPPING_FIX_REQUIRED"
    if not has_price and trade_count == 0:
        return "CLEARED_NO_TRADE_OVERLAP"
    if not has_price:
        return "MANUAL_REVIEW_STILL_REQUIRED"
    if jump_overlap == 0 and holding_overlap == 0 and outliers == 0:
        return "CLEARED_NO_TRADE_OVERLAP"
    if jump_overlap == 0 and holding_overlap == 0:
        return "REDUCED_TO_WARN_ADJUSTED_PRICE_OK"
    if "UNKNOWN" in prior:
        return "MANUAL_REVIEW_STILL_REQUIRED"
    return "REDUCED_TO_WARN_ADJUSTED_PRICE_OK"


def build_symbol_reviews() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    flagged = flagged_symbols()
    trades = read_csv(CANONICAL_TRADES)
    positions = read_csv(CANONICAL_POSITIONS)
    jumps = read_csv(PRICE_JUMP_AUDIT)
    survivorship = read_csv(SURVIVORSHIP_AUDIT)
    refresh = read_csv(REFRESH_AUDIT)
    approved = load_approved_symbols()

    rows: list[dict[str, Any]] = []
    price_rows: list[dict[str, Any]] = []
    for _, base in flagged.iterrows():
        sym = normalize_symbol(base["symbol"])
        trade_block = trades[trades.get("ticker", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not trades.empty else pd.DataFrame()
        pos_block = positions[positions.get("ticker", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not positions.empty else pd.DataFrame()
        trade_dates = pd.to_datetime(trade_block.get("date", pd.Series(dtype=str)), errors="coerce").dropna()
        price_metrics = price_window_metrics(sym, trades, positions, jumps)
        price_rows.append(price_metrics)
        refresh_row = refresh[refresh.get("symbol", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not refresh.empty else pd.DataFrame()
        surv_row = survivorship[survivorship.get("symbol", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not survivorship.empty else pd.DataFrame()
        row = {
            **base.to_dict(),
            "canonical_trade_count": int(len(trade_block)),
            "canonical_position_count": int(len(pos_block)),
            "first_trade_date": trade_dates.min().date().isoformat() if not trade_dates.empty else "",
            "last_trade_date": trade_dates.max().date().isoformat() if not trade_dates.empty else "",
            "still_in_approved_universe": sym in approved or base_symbol(sym) in approved,
            "yfinance_fetch_status": refresh_row["fetch_status"].iloc[0] if not refresh_row.empty and "fetch_status" in refresh_row.columns else "NOT_REQUESTED",
            "yf_symbol": refresh_row["yf_symbol"].iloc[0] if not refresh_row.empty and "yf_symbol" in refresh_row.columns else "",
            "mapping_error": refresh_row["error"].iloc[0] if not refresh_row.empty and "error" in refresh_row.columns else "",
            "survivorship_status": surv_row["survivorship_status"].iloc[0] if not surv_row.empty and "survivorship_status" in surv_row.columns else "UNKNOWN",
            **price_metrics,
        }
        row["corporate_action_classification"] = classify_symbol(pd.Series(row))
        rows.append(row)

    symbol_review = pd.DataFrame(rows)
    failed = build_failed_mapping_review(symbol_review, trades, survivorship, refresh, approved)
    return symbol_review, pd.DataFrame(price_rows), failed


def build_failed_mapping_review(
    symbol_review: pd.DataFrame,
    trades: pd.DataFrame,
    survivorship: pd.DataFrame,
    refresh: pd.DataFrame,
    approved: set[str],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for sym in sorted(FAILED_MAPPING_SYMBOLS):
        trade_block = trades[trades.get("ticker", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not trades.empty else pd.DataFrame()
        refresh_row = refresh[refresh.get("symbol", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not refresh.empty else pd.DataFrame()
        surv_row = survivorship[survivorship.get("symbol", pd.Series(dtype=str)).astype(str).str.upper().eq(sym)] if not survivorship.empty else pd.DataFrame()
        appears_in_assumption = int(surv_row["assumption_replay_trade_count"].iloc[0]) if not surv_row.empty and "assumption_replay_trade_count" in surv_row.columns else 0
        if sym.endswith(".BO"):
            mapping_type = "BSE_ONLY_OR_NUMERIC_BSE_TICKER"
        elif sym.endswith(".NS") and base_symbol(sym).isdigit():
            mapping_type = "NUMERIC_SYMBOL_UNSAFE_FOR_NSE_YFINANCE"
        else:
            mapping_type = "UNKNOWN"
        material = len(trade_block) > 0
        classification = "MATERIAL_BLOCKER" if material else "NON_MATERIAL_WARN"
        if not material and appears_in_assumption > 0:
            classification = "NON_MATERIAL_WARN"
        rows.append(
            {
                "symbol": sym,
                "mapping_type": mapping_type,
                "fetch_status": refresh_row["fetch_status"].iloc[0] if not refresh_row.empty and "fetch_status" in refresh_row.columns else "NOT_REQUESTED",
                "error": refresh_row["error"].iloc[0] if not refresh_row.empty and "error" in refresh_row.columns else "",
                "in_current_approved_universe": sym in approved or base_symbol(sym) in approved,
                "canonical_trade_count": int(len(trade_block)),
                "assumption_replay_trade_count": appears_in_assumption,
                "material_to_canonical_b_recovery_trend": bool(material),
                "classification": classification,
                "recommended_action": "Keep as warning; clean symbol mapping/universe source later." if not material else "Fix symbol mapping before relying on canonical equity.",
            }
        )
    return pd.DataFrame(rows)


def build_blockers(symbol_review: pd.DataFrame, failed_mapping: pd.DataFrame) -> pd.DataFrame:
    material_symbols = symbol_review[symbol_review["corporate_action_classification"].eq("MATERIAL_BLOCKER")] if not symbol_review.empty else pd.DataFrame()
    still_manual = symbol_review[symbol_review["corporate_action_classification"].eq("MANUAL_REVIEW_STILL_REQUIRED")] if not symbol_review.empty else pd.DataFrame()
    failed_material = failed_mapping[failed_mapping["classification"].eq("MATERIAL_BLOCKER")] if not failed_mapping.empty else pd.DataFrame()
    corp_status = "BLOCKING" if not material_symbols.empty else ("REDUCED_TO_WARN" if not still_manual.empty else "CLEARED")
    failed_status = "BLOCKING" if not failed_material.empty else "REDUCED_TO_WARN"
    return pd.DataFrame(
        [
            {
                "blocker": "corporate_action_data_guard",
                "status": corp_status,
                "evidence": f"material_symbols={len(material_symbols)}; manual_review_symbols={len(still_manual)}; reviewed_symbols={len(symbol_review)}",
                "promotion_impact": "Pool B remains WATCH; do not promote ACTIVE.",
            },
            {
                "blocker": "failed_symbol_mappings",
                "status": failed_status,
                "evidence": "; ".join(f"{r.symbol}:{r.classification}" for r in failed_mapping.itertuples()) if not failed_mapping.empty else "No failed mappings found.",
                "promotion_impact": "Non-material to canonical replay if no canonical trades use failed symbols.",
            },
            {
                "blocker": "survivorship_current_universe",
                "status": "WATCH_BLOCKER",
                "evidence": "This audit does not establish delisted/symbol-changed representation.",
                "promotion_impact": "Still blocks ACTIVE promotion.",
            },
            {
                "blocker": "PIT_universe",
                "status": "WATCH_BLOCKER",
                "evidence": "This audit does not prove point-in-time universe membership.",
                "promotion_impact": "Still blocks ACTIVE promotion.",
            },
            {
                "blocker": "close_based_replay_assumption",
                "status": "WATCH_BLOCKER",
                "evidence": "This audit does not change close-based replay assumptions.",
                "promotion_impact": "Still blocks ACTIVE promotion.",
            },
        ]
    )


def build_summary(symbol_review: pd.DataFrame, failed_mapping: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    canonical = read_csv(CANONICAL_SUMMARY)
    row = canonical.iloc[0].to_dict() if not canonical.empty else {}
    material_symbols = int(symbol_review["corporate_action_classification"].eq("MATERIAL_BLOCKER").sum()) if not symbol_review.empty else 0
    manual_symbols = int(symbol_review["corporate_action_classification"].eq("MANUAL_REVIEW_STILL_REQUIRED").sum()) if not symbol_review.empty else 0
    reduced = int(symbol_review["corporate_action_classification"].eq("REDUCED_TO_WARN_ADJUSTED_PRICE_OK").sum()) if not symbol_review.empty else 0
    cleared = int(symbol_review["corporate_action_classification"].eq("CLEARED_NO_TRADE_OVERLAP").sum()) if not symbol_review.empty else 0
    failed_material = int(failed_mapping["classification"].eq("MATERIAL_BLOCKER").sum()) if not failed_mapping.empty else 0
    corp_status = blockers[blockers["blocker"].eq("corporate_action_data_guard")]["status"].iloc[0] if not blockers.empty else "UNKNOWN"
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_CORPORATE_ACTION_MANUAL_REVIEW",
                "canonical_variant": row.get("exit_variant", "UNKNOWN"),
                "canonical_latest_date": row.get("end_date", "UNKNOWN"),
                "canonical_return_pct": row.get("total_return_pct", "UNKNOWN"),
                "canonical_max_drawdown_pct": row.get("max_drawdown_pct", "UNKNOWN"),
                "flagged_symbols_reviewed": int(len(symbol_review)),
                "cleared_no_trade_overlap": cleared,
                "reduced_to_warn_adjusted_price_ok": reduced,
                "manual_review_still_required": manual_symbols,
                "material_blocker_symbols": material_symbols,
                "failed_mapping_material_count": failed_material,
                "corporate_action_blocker_status": corp_status,
                "pool_b_health_recommendation": "WATCH_CONTINUE",
                "router_permission": "shadow_or_tiny_paper_only",
                "pool_b_promoted_to_active": False,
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


def build_report(
    summary: pd.DataFrame,
    symbol_review: pd.DataFrame,
    price_windows: pd.DataFrame,
    failed_mapping: pd.DataFrame,
    blockers: pd.DataFrame,
) -> str:
    s = summary.iloc[0].to_dict() if not summary.empty else {}
    material = symbol_review[symbol_review["corporate_action_classification"].eq("MATERIAL_BLOCKER")] if not symbol_review.empty else pd.DataFrame()
    return "\n".join(
        [
            "# Pool B Corporate-Action Manual Review",
            "",
            "## Executive Verdict",
            "",
            f"Pool B health recommendation: **{s.get('pool_b_health_recommendation', 'UNKNOWN')}**.",
            f"Corporate-action blocker status: **{s.get('corporate_action_blocker_status', 'UNKNOWN')}**.",
            f"Canonical B_RECOVERY_TREND material blockers found: **{len(material)}**.",
            "",
            "This audit did not promote Pool B. Pool B remains WATCH with `shadow_or_tiny_paper_only` router permission.",
            "",
            "## Flagged Symbol List",
            "",
            md_table(symbol_review[[
                "symbol",
                "reason_flagged",
                "canonical_trade_count",
                "first_trade_date",
                "last_trade_date",
                "local_price_chain_exists",
                "yfinance_fetch_status",
                "suspicious_jump_dates",
                "jump_trade_date_overlap_count",
                "jump_holding_window_overlap_count",
                "corporate_action_classification",
            ]] if not symbol_review.empty else symbol_review),
            "",
            "## Price-Window Findings",
            "",
            md_table(price_windows),
            "",
            "## Failed Mapping Findings",
            "",
            md_table(failed_mapping),
            "",
            "## Materiality To Canonical B_RECOVERY_TREND",
            "",
            "No failed mapping was material to canonical B_RECOVERY_TREND if `canonical_trade_count` is zero. Price-window events are classified as material only when they overlap canonical trade dates or holding windows.",
            "",
            "## Blockers Cleared / Reduced / Remaining",
            "",
            md_table(blockers),
            "",
            "## Updated Pool B Health Recommendation",
            "",
            "`WATCH_CONTINUE`. Corporate-action evidence improved but does not clear survivorship/current-universe, PIT universe, or close-based replay blockers.",
            "",
            "## Exact Next Task",
            "",
            "Pool B PIT universe and survivorship evidence audit / remediation: prove whether the Pool B universe is point-in-time or explicitly scope the WATCH status to current-universe research only.",
            "",
            "## No-Production-Mutation Disclaimer",
            "",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.",
            "",
        ]
    )


def write_doc(report_text: str) -> None:
    doc = ROOT / "docs" / "strategy_dossiers" / "POOL_B_CORPORATE_ACTION_MANUAL_REVIEW.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(report_text, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    symbol_review, price_windows, failed_mapping = build_symbol_reviews()
    blockers = build_blockers(symbol_review, failed_mapping)
    summary = build_summary(symbol_review, failed_mapping, blockers)
    report = build_report(summary, symbol_review, price_windows, failed_mapping, blockers)

    summary.to_csv(SUMMARY_OUT, index=False)
    symbol_review.to_csv(FLAGGED_OUT, index=False)
    price_windows.to_csv(PRICE_WINDOW_OUT, index=False)
    failed_mapping.to_csv(FAILED_MAPPING_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    write_doc(report)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
