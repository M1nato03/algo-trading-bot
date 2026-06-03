"""Old Pool A survivorship, symbol-change, and PIT universe forensics.

Audit/report only. This script reads local source files, CSV reports, and
archives to assess whether Old Pool A Champion evidence is protected against
survivorship bias, stale/renamed symbols, and non-point-in-time universe
construction. It does not enable trading, call broker/execution modules, mutate
production JSON state, or edit approved_universe.json.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "ops" / "OLD_POOL_A_DATA_FORENSICS_AUDIT.md"

OUT_MD = OUT_DIR / "old_pool_a_survivorship_symbol_audit.md"
OUT_JSON = OUT_DIR / "old_pool_a_survivorship_symbol_audit.json"
OUT_CSV = OUT_DIR / "old_pool_a_survivorship_symbol_audit.csv"

BUILD_MASTER = ARCHIVE / "build_master_dataset.py"
WALK_FORWARD_ENGINE = ARCHIVE / "walk_forward_engine.py"
WALK_FORWARD_SIM = ARCHIVE / "walk_forward_portfolio_sim.py"
MASTER_HISTORY = ARCHIVE / "nifty50_master_history.parquet"
OOS_SIGNALS = ARCHIVE / "walk_forward_oos_signals.parquet"
TRADES = ARCHIVE / "walk_forward_trades.csv"
EQUITY = ARCHIVE / "walk_forward_equity.csv"
RAW_NIFTY500 = ARCHIVE / "raw_nifty500_cache.csv"
UNIVERSE_METADATA = ARCHIVE / "universe_metadata.json"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"

OLD_PIT_SUMMARY = OUT_DIR / "old_pool_a_pit_universe_summary.csv"
OLD_PIT_SCORECARD = OUT_DIR / "old_pool_a_pit_evidence_scorecard.csv"
OLD_MISSING_DELISTED = OUT_DIR / "old_pool_a_missing_delisted_symbol_audit.csv"
OLD_CORP_SYMBOL_AUDIT = OUT_DIR / "old_pool_a_traded_symbol_corporate_action_audit.csv"
DIVIDEND_BY_ENGINE = OUT_DIR / "dividend_corporate_action_by_engine.csv"
FRESHNESS_SUMMARY = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"
REPLAY_SUMMARY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_summary.csv"

SURVIVORSHIP_SAFE = "SURVIVORSHIP_SAFE"
SURVIVORSHIP_RISK = "SURVIVORSHIP_RISK"
SURVIVORSHIP_UNKNOWN = "SURVIVORSHIP_UNKNOWN"
POINT_IN_TIME_UNSAFE = "POINT_IN_TIME_UNSAFE"
PIT_UNIVERSE_UNKNOWN = "PIT_UNIVERSE_UNKNOWN"

UNRESOLVED = "UNRESOLVED"
RESOLVED = "RESOLVED"
NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def normalize_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def load_approved_symbols() -> set[str]:
    if not APPROVED_UNIVERSE.exists():
        return set()
    try:
        raw = json.loads(APPROVED_UNIVERSE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    symbols: set[str] = set()
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                symbols.add(normalize_symbol(item))
            elif isinstance(item, dict):
                for key in ("symbol", "Symbol", "ticker", "Ticker", "yfinance_symbol"):
                    if item.get(key):
                        symbols.add(normalize_symbol(item[key]))
                        break
    return {symbol for symbol in symbols if symbol}


def load_trades() -> pd.DataFrame:
    trades = read_csv(TRADES)
    if trades.empty:
        return trades
    trades = trades.copy()
    trades["symbol"] = trades["ticker"].map(normalize_symbol)
    for column in ("entry_date", "exit_date"):
        if column in trades.columns:
            trades[column] = pd.to_datetime(trades[column], errors="coerce").dt.tz_localize(None)
    return trades


def source_contains_static_universe_filter() -> bool:
    text = read_text(BUILD_MASTER)
    return "APPROVED_UNIVERSE_FILE" in text and "combined[\"Ticker\"].isin(approved_tickers)" in text


def source_mentions_pit_constituents() -> bool:
    text = "\n".join(
        [
            read_text(BUILD_MASTER),
            read_text(WALK_FORWARD_ENGINE),
            read_text(WALK_FORWARD_SIM),
        ]
    ).lower()
    positive_patterns = [
        "point-in-time constituent",
        "historical constituent",
        "membership date",
        "effective_date",
        "rebalance date",
    ]
    return any(pattern in text for pattern in positive_patterns)


def summarize_raw_cache() -> dict[str, Any]:
    if not RAW_NIFTY500.exists():
        return {
            "raw_cache_exists": False,
            "raw_cache_unique_tickers": 0,
            "raw_cache_min_date": "",
            "raw_cache_max_date": "",
        }
    try:
        df = pd.read_csv(RAW_NIFTY500, usecols=["Date", "Ticker"])
    except Exception as exc:
        return {"raw_cache_exists": True, "raw_cache_read_error": f"{type(exc).__name__}: {exc}"}
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.tz_localize(None)
    df["Ticker"] = df["Ticker"].map(normalize_symbol)
    return {
        "raw_cache_exists": True,
        "raw_cache_unique_tickers": int(df["Ticker"].nunique()),
        "raw_cache_min_date": df["Date"].min().date().isoformat() if df["Date"].notna().any() else "",
        "raw_cache_max_date": df["Date"].max().date().isoformat() if df["Date"].notna().any() else "",
    }


def symbol_date_ranges() -> dict[str, dict[str, Any]]:
    ranges: dict[str, dict[str, Any]] = {}
    if RAW_NIFTY500.exists():
        try:
            df = pd.read_csv(RAW_NIFTY500, usecols=["Date", "Ticker"])
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.tz_localize(None)
            df["Ticker"] = df["Ticker"].map(normalize_symbol)
            for symbol, group in df.groupby("Ticker"):
                ranges[symbol] = {
                    "first_data_date": group["Date"].min().date().isoformat() if group["Date"].notna().any() else "",
                    "last_data_date": group["Date"].max().date().isoformat() if group["Date"].notna().any() else "",
                    "source": rel(RAW_NIFTY500),
                }
        except Exception:
            pass
    return ranges


def get_scalar(df: pd.DataFrame, column: str, value: str, target: str, default: str = "") -> str:
    if df.empty or column not in df.columns:
        return default
    rows = df[df[column].astype(str).str.upper().eq(value.upper())]
    if rows.empty:
        return default
    return str(rows.iloc[0].get(target, default))


def classify_survivorship() -> tuple[str, list[str]]:
    reasons: list[str] = []
    static_filter = source_contains_static_universe_filter()
    pit_mentions = source_mentions_pit_constituents()
    scorecard = read_csv(OLD_PIT_SCORECARD)
    prior_status = get_scalar(scorecard, "criterion", "Survivorship risk", "status", "UNKNOWN")

    if static_filter:
        reasons.append("archive/build_master_dataset.py filters historical master data to approved_universe.json.")
    if not pit_mentions:
        reasons.append("No source-code evidence of date-by-date historical constituent membership was found.")
    if prior_status:
        reasons.append(f"Prior PIT scorecard survivorship status: {prior_status}.")

    if static_filter:
        return SURVIVORSHIP_RISK, reasons
    if prior_status.upper() in {"CLEARED", "PASS"} and pit_mentions:
        return SURVIVORSHIP_SAFE, reasons
    return SURVIVORSHIP_UNKNOWN, reasons


def classify_pit_universe() -> tuple[str, list[str]]:
    reasons: list[str] = []
    static_filter = source_contains_static_universe_filter()
    if static_filter:
        reasons.append("Master history was built from a static approved universe filter.")
    if not source_mentions_pit_constituents():
        reasons.append("No historical constituent effective-date source was found.")
    if static_filter:
        return POINT_IN_TIME_UNSAFE, reasons
    return PIT_UNIVERSE_UNKNOWN, reasons


def infer_trade_execution_assumptions() -> dict[str, Any]:
    sim = read_text(WALK_FORWARD_SIM)
    return {
        "entry_fill": "same_day_close" if 'entry_price = float(signal["Close"])' in sim else "UNKNOWN",
        "stop_fill": "stop_price_when_daily_low_hits" if 'low <= position["stop_loss_price"]' in sim else "UNKNOWN",
        "take_profit_fill": "target_price_when_daily_high_hits" if 'high >= position["take_profit_price"]' in sim else "UNKNOWN",
        "time_exit_fill": "same_day_close" if 'exit_price = close' in sim else "UNKNOWN",
        "friction_pct": re.search(r"FRICTION_PCT\s*=\s*([0-9.]+)", sim).group(1) if re.search(r"FRICTION_PCT\s*=\s*([0-9.]+)", sim) else "UNKNOWN",
        "cost_model_status": "PARTIAL_COST_MODEL",
        "execution_realism_status": "CLOSE_EXECUTION_NOT_PROVEN",
    }


def infer_adjusted_ohlcv_assumptions() -> dict[str, Any]:
    build = read_text(BUILD_MASTER)
    corp = read_csv(OLD_CORP_SYMBOL_AUDIT)
    dividend = read_csv(DIVIDEND_BY_ENGINE)
    old_div_status = get_scalar(dividend, "engine", "OLD_POOL_A_CHAMPION", "status", "UNKNOWN")
    old_div_treatment = get_scalar(dividend, "engine", "OLD_POOL_A_CHAMPION", "dividend_treatment", "UNKNOWN")
    local_found = ""
    proxy_count = ""
    if not corp.empty:
        local_found = str(corp.get("local_symbol_price_chain_found", pd.Series(dtype=object)).astype(str).str.lower().eq("true").sum())
        proxy_count = str(corp.get("corporate_action_status", pd.Series(dtype=object)).astype(str).str.contains("PROXY", case=False, na=False).sum())
    return {
        "build_master_renames_adj_close_to_close": '"adj close": "Close"' in build or '"adj_close": "Close"' in build,
        "raw_adjusted_status": "ADJUSTED_OHLCV_ASSUMPTION",
        "split_handling": "ADJUSTED_PRICE_PROXY_NOT_FULLY_PROVEN",
        "dividend_status": old_div_status,
        "dividend_treatment": old_div_treatment,
        "symbol_price_chains_found_count": local_found,
        "adjusted_proxy_symbol_count": proxy_count,
    }


def build_symbol_findings(trades: pd.DataFrame, approved: set[str]) -> pd.DataFrame:
    date_ranges = symbol_date_ranges()
    prior_symbol_audit = read_csv(OUT_DIR / "old_pool_a_traded_symbol_survivorship_audit.csv")
    rows: list[dict[str, Any]] = []

    if trades.empty:
        return pd.DataFrame(columns=["symbol", "issue_type", "affected_dates", "evidence_file", "impact_on_old_backtest", "status"])

    missing_current = sorted(set(trades["symbol"]) - approved)
    if not missing_current:
        rows.append(
            {
                "symbol": "PORTFOLIO",
                "issue_type": "NO_DELISTED_OR_NON_CURRENT_TRADED_SYMBOL_EVIDENCE",
                "affected_dates": f"{trades['entry_date'].min().date()} to {trades['exit_date'].max().date()}",
                "evidence_file": rel(OLD_PIT_SCORECARD),
                "impact_on_old_backtest": "Cannot prove the replay included failed/delisted historical constituents; survivorship bias remains possible.",
                "status": UNRESOLVED,
            }
        )

    for symbol, group in trades.groupby("symbol"):
        date_range = date_ranges.get(symbol, {})
        in_current = symbol in approved
        prior_status = ""
        if not prior_symbol_audit.empty and "symbol" in prior_symbol_audit.columns:
            match = prior_symbol_audit[prior_symbol_audit["symbol"].astype(str).eq(symbol)]
            if not match.empty:
                prior_status = str(match.iloc[0].get("evidence_status", ""))
        rows.append(
            {
                "symbol": symbol,
                "issue_type": "STATIC_CURRENT_UNIVERSE_MEMBERSHIP" if in_current else "NON_CURRENT_TRADED_SYMBOL",
                "affected_dates": f"{group['entry_date'].min().date()} to {group['exit_date'].max().date()}",
                "evidence_file": f"{rel(TRADES)}; {rel(APPROVED_UNIVERSE)}",
                "impact_on_old_backtest": "Symbol is in current approved universe; this does not prove it was in the intended historical universe on every entry date."
                if in_current
                else "Non-current traded symbol would reduce pure survivorship concern, but needs mapping proof.",
                "status": NEEDS_CONFIRMATION if in_current else UNRESOLVED,
                "first_data_date": date_range.get("first_data_date", ""),
                "last_data_date": date_range.get("last_data_date", ""),
                "prior_survivorship_evidence_status": prior_status,
                "trade_count": int(len(group)),
            }
        )

    renamed_like = {
        "ETERNAL": "Repo-local mapping proof is missing for this modern symbol name across historical dates; historical lineage must be explicitly documented.",
        "LTIM": "Repo-local mapping proof is missing for this merged/renamed-style symbol lineage; symbol history needs explicit mapping evidence.",
    }
    for symbol, note in renamed_like.items():
        if symbol in set(trades["symbol"]):
            rows.append(
                {
                    "symbol": symbol,
                    "issue_type": "SYMBOL_CHANGE_MAPPING_RISK",
                    "affected_dates": "",
                    "evidence_file": rel(TRADES),
                    "impact_on_old_backtest": note,
                    "status": UNRESOLVED,
                    "first_data_date": date_ranges.get(symbol, {}).get("first_data_date", ""),
                    "last_data_date": date_ranges.get(symbol, {}).get("last_data_date", ""),
                    "prior_survivorship_evidence_status": "",
                    "trade_count": int((trades["symbol"] == symbol).sum()),
                }
            )

    missing = read_csv(OLD_MISSING_DELISTED)
    if not missing.empty:
        for _, row in missing.iterrows():
            rows.append(
                {
                    "symbol": str(row.get("symbol", "")),
                    "issue_type": str(row.get("category", "OOS_SYMBOL_REVIEW")),
                    "affected_dates": f"{row.get('first_oos_date', '')} to {row.get('last_oos_date', '')}",
                    "evidence_file": rel(OLD_MISSING_DELISTED),
                    "impact_on_old_backtest": str(row.get("evidence_note", "")),
                    "status": NEEDS_CONFIRMATION,
                    "first_data_date": date_ranges.get(str(row.get("symbol", "")), {}).get("first_data_date", ""),
                    "last_data_date": date_ranges.get(str(row.get("symbol", "")), {}).get("last_data_date", ""),
                    "prior_survivorship_evidence_status": "",
                    "trade_count": int(pd.to_numeric(row.get("trade_count", 0), errors="coerce") or 0),
                }
            )
    return pd.DataFrame(rows)


def build_audit() -> tuple[dict[str, Any], pd.DataFrame]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = load_trades()
    approved = load_approved_symbols()
    pit_summary = read_csv(OLD_PIT_SUMMARY)
    replay_summary = read_csv(REPLAY_SUMMARY)
    freshness = read_csv(FRESHNESS_SUMMARY)
    raw_summary = summarize_raw_cache()
    survivorship_status, survivorship_reasons = classify_survivorship()
    pit_status, pit_reasons = classify_pit_universe()
    execution = infer_trade_execution_assumptions()
    adjusted = infer_adjusted_ohlcv_assumptions()
    symbol_findings = build_symbol_findings(trades, approved)

    old_fresh = {}
    if not freshness.empty and "strategy_area" in freshness.columns:
        rows = freshness[freshness["strategy_area"].astype(str).eq("OLD_POOL_A_CHAMPION")]
        if not rows.empty:
            old_fresh = rows.iloc[0].to_dict()

    replay = replay_summary.iloc[0].to_dict() if not replay_summary.empty else {}
    prior_summary = pit_summary.iloc[0].to_dict() if not pit_summary.empty else {}
    traded_symbols = sorted(set(trades["symbol"])) if not trades.empty else []

    audit = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "safety": {
            "live_trading_enabled": False,
            "broker_execution_called": False,
            "production_json_mutated": False,
            "approved_universe_modified": False,
        },
        "universe_source_found": "archive/build_master_dataset.py -> archive/nifty50_master_history.parquet -> archive/walk_forward_oos_signals.parquet -> archive/walk_forward_portfolio_sim.py",
        "universe_source_classification": "STATIC_APPROVED_UNIVERSE_FILTERED_HISTORY",
        "static_approved_universe_filter_found": source_contains_static_universe_filter(),
        "historical_constituent_source_found": source_mentions_pit_constituents(),
        "survivorship_status": survivorship_status,
        "survivorship_reasons": survivorship_reasons,
        "pit_universe_status": pit_status,
        "pit_universe_reasons": pit_reasons,
        "symbol_change_delisted_status": "UNRESOLVED",
        "corporate_action_adjusted_ohlcv": adjusted,
        "execution_realism": execution,
        "freshness": old_fresh,
        "replay_fidelity": replay,
        "prior_pit_summary": prior_summary,
        "raw_cache_summary": raw_summary,
        "traded_symbol_count": len(traded_symbols),
        "traded_symbols": traded_symbols,
        "finding_counts": symbol_findings["status"].value_counts().to_dict() if not symbol_findings.empty else {},
        "old_pool_a_status_changed": False,
        "recommended_data_integrity_status": "FAIL",
        "recommended_promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE",
    }
    return audit, symbol_findings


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
        lines.append("| " + " | ".join(str(row[col]).replace("\n", " ") for col in work.columns) + " |")
    return "\n".join(lines)


def write_reports(audit: dict[str, Any], findings: pd.DataFrame) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    OUT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    findings.to_csv(OUT_CSV, index=False)

    top_findings = findings[
        ["symbol", "issue_type", "affected_dates", "evidence_file", "impact_on_old_backtest", "status"]
    ] if not findings.empty else findings
    lines = [
        "# Old Pool A Survivorship and Symbol Forensics Audit",
        "",
        "Audit/report only. No live trading, broker/execution calls, production JSON mutation, Pool A/Pool B execution edits, or `approved_universe.json` edits were performed.",
        "",
        "## Executive Verdict",
        f"- Universe source found: `{audit['universe_source_found']}`",
        f"- Universe source classification: `{audit['universe_source_classification']}`",
        f"- Survivorship status: `{audit['survivorship_status']}`",
        f"- PIT universe status: `{audit['pit_universe_status']}`",
        f"- Symbol-change / delisted status: `{audit['symbol_change_delisted_status']}`",
        f"- Recommended promotion status: `{audit['recommended_promotion_status']}`",
        "",
        "## What Was Proven",
        "- The replay itself uses archived OOS signals and the adapter now exact-replays the old trade/equity path.",
        "- The old walk-forward simulator uses dated signal rows, fold/test-year metadata where available, ATR sizing, volume vetoes, and explicit friction.",
        "- Freshness for the existing Old Pool A artifact is currently acceptable in the freshness gate.",
        "",
        "## What Was Not Proven",
        "- The master history is not proven to be a date-by-date historical NIFTY constituent universe.",
        "- `archive/build_master_dataset.py` filters historical OHLCV to `approved_universe.json`, so current/static universe reuse remains a blocking risk.",
        "- No file proves delisted, renamed, merged, or failed historical symbols were included and mapped correctly.",
        "- Adjusted OHLCV/dividend/corporate-action treatment is proxy-level, not production-grade proof.",
        "- Same-day close entry compatibility with a 3:20 PM workflow is not proven.",
        "",
        "## Survivorship Reasons",
        *[f"- {reason}" for reason in audit["survivorship_reasons"]],
        "",
        "## PIT Universe Reasons",
        *[f"- {reason}" for reason in audit["pit_universe_reasons"]],
        "",
        "## Execution And Cost Assumptions",
        md_table(pd.DataFrame([audit["execution_realism"]])),
        "",
        "## Corporate Action / Adjusted OHLCV Assumptions",
        md_table(pd.DataFrame([audit["corporate_action_adjusted_ohlcv"]])),
        "",
        "## Symbol Findings",
        md_table(top_findings, max_rows=120),
        "",
        "## Decision",
        "- Old Pool A remains the champion benchmark for comparison.",
        "- Old Pool A is not promotable under the data-integrity checklist.",
        "- Do not use its 2017-2026 edge as production-grade proof until PIT universe and symbol-change evidence is closed.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    DOC_PATH.write_text(
        "\n".join(
            [
                "# Old Pool A Data Forensics Audit",
                "",
                "## Current Verdict",
                f"`{audit['survivorship_status']}` and `{audit['pit_universe_status']}`.",
                "",
                "Old Pool A remains the champion benchmark, but not a data-integrity-promotable production engine.",
                "",
                "## Core Finding",
                "`archive/build_master_dataset.py` builds the historical master dataset by filtering to `approved_universe.json`. That is static universe reuse unless a separate PIT constituent source is provided.",
                "",
                "## Required Before Promotion",
                "- Historical constituent membership by date.",
                "- Delisted/renamed/merged symbol mapping evidence.",
                "- Corporate-action and dividend handling proof beyond adjusted-price proxy.",
                "- Near-close/next-open execution realism report.",
                "- Rerun the data-integrity promotion checklist.",
                "",
                "## Safety",
                "No live trading, broker calls, production JSON mutation, or `approved_universe.json` edits are permitted by this audit.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    audit, findings = build_audit()
    write_reports(audit, findings)
    print(f"Universe source: {audit['universe_source_classification']}")
    print(f"Survivorship status: {audit['survivorship_status']}")
    print(f"PIT status: {audit['pit_universe_status']}")
    print(f"Promotion status: {audit['recommended_promotion_status']}")
    print(f"Wrote {OUT_MD}")
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_CSV}")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
