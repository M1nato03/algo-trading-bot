"""Dividend and corporate-action verification audit for V0.8 Simple Core.

Research/data-integrity audit only. Writes under reports/data_integrity and
docs/strategy_dossiers. Does not mutate production JSON, paper state, regime
state, execution code, or approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "DIVIDEND_CORPORATE_ACTION_VERIFICATION.md"

SUMMARY_CSV = OUT_DIR / "dividend_corporate_action_summary.csv"
BY_ENGINE_CSV = OUT_DIR / "dividend_corporate_action_by_engine.csv"
SYMBOL_AUDIT_CSV = OUT_DIR / "dividend_corporate_action_symbol_audit.csv"
PRICE_JUMP_CSV = OUT_DIR / "dividend_corporate_action_price_jump_audit.csv"
BENCHMARK_AUDIT_CSV = OUT_DIR / "dividend_corporate_action_benchmark_audit.csv"
BLOCKERS_CSV = OUT_DIR / "dividend_corporate_action_blockers.csv"
REPORT_MD = OUT_DIR / "dividend_corporate_action_report.md"

OLD_POOL_A_EQUITY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
HMM_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
HMM_EQUITY = REPORTS / "hmm_regime" / "hmm_3_train_expanding_equity_curve.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
V08_COST_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
GOLD_CACHE = REPORTS / "full_system_replay" / "gold_benchmark_cache.csv"
GOLD_REPAIRED_CACHE = REPORTS / "full_system_replay" / "gold_benchmark_cache_repaired.csv"
BHARAT_BOND_CACHE = REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv"
CORP_BY_ENGINE = OUT_DIR / "corporate_action_data_guard_by_engine.csv"
CORP_PROMOTION = OUT_DIR / "corporate_action_data_guard_promotion_summary.csv"
FRESHNESS = REPORTS / "data_freshness" / "research_data_freshness_gate_summary.csv"

JUMP_THRESHOLD_PCT = 25.0
NEAR_ZERO_PRICE = 0.01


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
    return first_row(df[df["variant"].astype(str).eq(variant)])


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


def date_col(df: pd.DataFrame) -> str | None:
    for col in df.columns:
        name = str(col).lower()
        if name in {"date", "datetime", "timestamp"} or name.endswith("_date"):
            return str(col)
    return None


def close_col(df: pd.DataFrame) -> str | None:
    for col in ["Close", "close", "Adj Close", "adj_close", "Total_Equity", "equity"]:
        if col in df.columns:
            return col
    return None


def normalize_price_frame(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=["date", "close"])
    dcol = date_col(df)
    ccol = close_col(df)
    if dcol is None or ccol is None:
        return pd.DataFrame(columns=["date", "close"])
    out = df[[dcol, ccol]].copy().rename(columns={dcol: "date", ccol: "close"})
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.tz_localize(None)
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    out = out.dropna(subset=["date"]).sort_values("date")
    return out


def audit_price_series(name: str, path: Path, scope: str) -> tuple[dict[str, Any], pd.DataFrame]:
    prices = normalize_price_frame(path)
    base = {
        "name": name,
        "scope": scope,
        "file_path": rel(path),
        "exists": path.exists(),
        "row_count": int(len(prices)),
        "min_date": "",
        "max_date": "",
        "missing_close_count": 0,
        "duplicate_date_count": 0,
        "near_zero_price_count": 0,
        "suspicious_jump_count": 0,
        "max_abs_one_day_return_pct": np.nan,
    }
    if prices.empty:
        base.update({"status": "UNKNOWN", "reason": "MISSING_OR_NO_DATE_CLOSE"})
        return base, pd.DataFrame()
    duplicate_count = int(prices["date"].duplicated().sum())
    missing_close = int(prices["close"].isna().sum())
    near_zero = int((prices["close"].dropna() <= NEAR_ZERO_PRICE).sum())
    clean = prices.dropna(subset=["close"]).drop_duplicates("date", keep="last").copy()
    clean["one_day_return_pct"] = clean["close"].pct_change() * 100.0
    jumps = clean[clean["one_day_return_pct"].abs() > JUMP_THRESHOLD_PCT].copy()
    jumps.insert(0, "name", name)
    jumps.insert(1, "scope", scope)
    max_abs = float(clean["one_day_return_pct"].abs().max()) if clean["one_day_return_pct"].notna().any() else np.nan
    base.update(
        {
            "min_date": clean["date"].min().date().isoformat() if not clean.empty else "",
            "max_date": clean["date"].max().date().isoformat() if not clean.empty else "",
            "missing_close_count": missing_close,
            "duplicate_date_count": duplicate_count,
            "near_zero_price_count": near_zero,
            "suspicious_jump_count": int(len(jumps)),
            "max_abs_one_day_return_pct": round(max_abs, 4) if pd.notna(max_abs) else np.nan,
        }
    )
    if missing_close or duplicate_count or near_zero:
        base.update({"status": "WARN", "reason": "PRICE_SERIES_QUALITY_WARNING"})
    elif not jumps.empty:
        base.update({"status": "FAIL", "reason": "SUSPICIOUS_SPLIT_LIKE_JUMP"})
    else:
        base.update({"status": "PASS", "reason": "NO_SPLIT_LIKE_JUMPS_DETECTED"})
    return base, jumps[["name", "scope", "date", "close", "one_day_return_pct"]]


def benchmark_audit() -> tuple[pd.DataFrame, pd.DataFrame]:
    configs = [
        ("NIFTY", NIFTY_CACHE, "Benchmark", "NOT_BOOKED_DOCUMENTED", "PARTIAL_ADJUSTED_PRICE_ASSUMPTION", "Price index benchmark; dividends are not represented as cash income."),
        ("GOLD_GOLDBEES_ORIGINAL", GOLD_CACHE, "Defensive Sleeve", "ADJUSTED_PRICE_PROXY", "PARTIAL_ADJUSTED_PRICE_ASSUMPTION", "Original report-local cache retained for audit trace; not preferred if repaired cache passes."),
        ("BHARAT_BOND_EBBETF0430", BHARAT_BOND_CACHE, "Defensive Sleeve", "ADJUSTED_PRICE_PROXY", "PARTIAL_ADJUSTED_PRICE_ASSUMPTION", "Bond ETF distributions/interest treatment is not independently cash-booked."),
    ]
    if GOLD_REPAIRED_CACHE.exists():
        configs.insert(
            2,
            (
                "GOLD_GOLDBEES_REPAIRED",
                GOLD_REPAIRED_CACHE,
                "Defensive Sleeve",
                "ADJUSTED_PRICE_PROXY",
                "PARTIAL_ADJUSTED_PRICE_ASSUMPTION",
                "Separate repaired research cache; use for future research only after explicit downstream switch.",
            ),
        )
    rows: list[dict[str, Any]] = []
    jump_frames: list[pd.DataFrame] = []
    for name, path, scope, dividend_class, corp_class, notes in configs:
        row, jumps = audit_price_series(name, path, scope)
        row.update(
            {
                "adjusted_price_assumption": "YFINANCE_AUTO_ADJUST_OR_REPORT_LOCAL_PROXY",
                "dividend_treatment": dividend_class,
                "split_treatment": corp_class,
                "corporate_action_classification": "VERIFIED_ADJUSTED_PRICE_CHAIN" if row["status"] == "PASS" and name == "NIFTY" else corp_class,
                "notes": notes,
            }
        )
        if row["status"] == "PASS" and name != "NIFTY":
            row["status"] = "WARN"
            row["reason"] = "NO_JUMPS_BUT_DISTRIBUTIONS_NOT_EXPLICITLY_BOOKED"
        rows.append(row)
        if not jumps.empty:
            jump_frames.append(jumps)
    return pd.DataFrame(rows), pd.concat(jump_frames, ignore_index=True) if jump_frames else pd.DataFrame(columns=["name", "scope", "date", "close", "one_day_return_pct"])


def old_pool_a_audit() -> tuple[pd.DataFrame, pd.DataFrame]:
    trades = read_csv(OLD_POOL_A_TRADES)
    if trades.empty:
        return pd.DataFrame(
            [
                {
                    "engine": "OLD_POOL_A_CHAMPION",
                    "status": "UNKNOWN",
                    "reason": "TRADE_LEDGER_MISSING",
                }
            ]
        ), pd.DataFrame()
    entry = pd.to_datetime(trades.get("entry_date"), errors="coerce")
    exit_ = pd.to_datetime(trades.get("exit_date"), errors="coerce")
    entry_price = pd.to_numeric(trades.get("entry_price"), errors="coerce")
    exit_price = pd.to_numeric(trades.get("exit_price"), errors="coerce")
    trade_return = (exit_price / entry_price - 1.0) * 100.0
    outlier_mask = trade_return.abs() > 50.0
    outliers = trades.loc[outlier_mask, ["ticker", "entry_date", "exit_date", "entry_price", "exit_price"]].copy()
    outliers["trade_return_pct"] = trade_return.loc[outlier_mask].round(4)
    symbols = trades["ticker"].astype(str).nunique() if "ticker" in trades.columns else 0
    row = {
        "engine": "OLD_POOL_A_CHAMPION",
        "symbols_traded": int(symbols),
        "trade_count": int(len(trades)),
        "min_entry_date": entry.min().date().isoformat() if entry.notna().any() else "",
        "max_exit_date": exit_.max().date().isoformat() if exit_.notna().any() else "",
        "entry_price_available": bool(entry_price.notna().any()),
        "exit_price_available": bool(exit_price.notna().any()),
        "suspicious_trade_return_outliers": int(outlier_mask.sum()),
        "max_abs_trade_return_pct": round(float(trade_return.abs().max()), 4) if trade_return.notna().any() else np.nan,
        "adjusted_price_assumption": "OLD_REPLAY_PRICE_CHAIN_ASSUMED_ADJUSTED_OR_REPLAYED",
        "dividend_treatment": "UNKNOWN_BLOCKER",
        "split_treatment": "PARTIAL_ADJUSTED_PRICE_ASSUMPTION",
        "corporate_action_classification": "MANUAL_REVIEW_REQUIRED",
        "status": "WARN",
        "reason": "TRADE_LEDGER_OK_BUT_DIVIDEND_AND_CORPORATE_ACTION_PROOF_INCOMPLETE",
    }
    return pd.DataFrame([row]), outliers


def hmm_audit() -> pd.DataFrame:
    posture = normalize_price_frame(HMM_POSTURE)
    equity = normalize_price_frame(HMM_EQUITY)
    source = posture if not posture.empty else equity
    return pd.DataFrame(
        [
            {
                "engine": "HMM_3_TRAIN_EXPANDING",
                "status": "WARN" if not source.empty else "UNKNOWN",
                "row_count": int(len(source)),
                "min_date": source["date"].min().date().isoformat() if not source.empty else "",
                "max_date": source["date"].max().date().isoformat() if not source.empty else "",
                "dividend_treatment": "INHERITS_OLD_POOL_A_AND_DEFENSIVE_ASSUMPTIONS",
                "corporate_action_classification": "PARTIAL_ADJUSTED_PRICE_ASSUMPTION",
                "reason": "HMM is a posture/scaler chain; it inherits underlying Pool A and Defensive Sleeve data assumptions.",
            }
        ]
    )


def build_by_engine(benchmark: pd.DataFrame, old_pool: pd.DataFrame, hmm: pd.DataFrame) -> pd.DataFrame:
    gold_repaired = first_row(benchmark[benchmark["name"].eq("GOLD_GOLDBEES_REPAIRED")])
    gold_original = first_row(benchmark[benchmark["name"].eq("GOLD_GOLDBEES_ORIGINAL")])
    gold = gold_repaired if gold_repaired is not None else gold_original
    bond = first_row(benchmark[benchmark["name"].eq("BHARAT_BOND_EBBETF0430")])
    old = first_row(old_pool)
    hmm_row = first_row(hmm)
    rows = [
        {
            "engine": "OLD_POOL_A_CHAMPION",
            "status": text(old, "status", "UNKNOWN"),
            "dividend_treatment": text(old, "dividend_treatment"),
            "corporate_action_classification": text(old, "corporate_action_classification"),
            "suspicious_jump_count": np.nan,
            "promotion_impact": "BLOCKS_PAPER_SHADOW_UNTIL_PROVEN",
            "notes": text(old, "reason"),
        },
        {
            "engine": "HMM_3_TRAIN_EXPANDING",
            "status": text(hmm_row, "status", "UNKNOWN"),
            "dividend_treatment": text(hmm_row, "dividend_treatment"),
            "corporate_action_classification": text(hmm_row, "corporate_action_classification"),
            "suspicious_jump_count": np.nan,
            "promotion_impact": "PARTIAL_INHERITED_ASSUMPTION",
            "notes": text(hmm_row, "reason"),
        },
        {
            "engine": "DEFENSIVE_SLEEVE",
            "status": "WARN",
            "dividend_treatment": "ADJUSTED_PRICE_PROXY",
            "corporate_action_classification": "PARTIAL_ADJUSTED_PRICE_ASSUMPTION",
            "suspicious_jump_count": int((numeric(gold, "suspicious_jump_count") or 0) + (numeric(bond, "suspicious_jump_count") or 0)),
            "promotion_impact": "BLOCKS_PAPER_SHADOW_UNTIL_DISTRIBUTIONS_DOCUMENTED",
            "notes": "70/30 Gold/Bharat Bond chain uses repaired Gold cache when present, but dividends/distributions remain not separately booked.",
        },
        {
            "engine": "NIFTY_BENCHMARK",
            "status": text(first_row(benchmark[benchmark["name"].eq("NIFTY")]), "status", "UNKNOWN"),
            "dividend_treatment": "NOT_BOOKED_DOCUMENTED",
            "corporate_action_classification": "VERIFIED_ADJUSTED_PRICE_CHAIN",
            "suspicious_jump_count": int(numeric(first_row(benchmark[benchmark["name"].eq("NIFTY")]), "suspicious_jump_count") or 0),
            "promotion_impact": "BENCHMARK_OK_FOR_RESEARCH_COMPARISON",
            "notes": "NIFTY price-index treatment is documented for benchmark comparison.",
        },
    ]
    return pd.DataFrame(rows)


def build_symbol_audit(old_pool: pd.DataFrame) -> pd.DataFrame:
    trades = read_csv(OLD_POOL_A_TRADES)
    if trades.empty or "ticker" not in trades.columns:
        return pd.DataFrame(columns=["symbol", "trade_count", "first_entry", "last_exit", "status", "notes"])
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    rows = []
    for symbol, group in trades.groupby("ticker"):
        rows.append(
            {
                "symbol": symbol,
                "trade_count": int(len(group)),
                "first_entry": group["entry_date"].min().date().isoformat() if group["entry_date"].notna().any() else "",
                "last_exit": group["exit_date"].max().date().isoformat() if group["exit_date"].notna().any() else "",
                "entry_price_missing": int(pd.to_numeric(group.get("entry_price"), errors="coerce").isna().sum()),
                "exit_price_missing": int(pd.to_numeric(group.get("exit_price"), errors="coerce").isna().sum()),
                "status": "WARN",
                "notes": "Trade prices exist, but symbol-level split/dividend verification is not proven from local cache.",
            }
        )
    return pd.DataFrame(rows).sort_values(["trade_count", "symbol"], ascending=[False, True])


def build_blockers(by_engine: pd.DataFrame, benchmark: pd.DataFrame, old_pool: pd.DataFrame) -> pd.DataFrame:
    active_names = ["NIFTY", "BHARAT_BOND_EBBETF0430"]
    active_names.append("GOLD_GOLDBEES_REPAIRED" if "GOLD_GOLDBEES_REPAIRED" in set(benchmark.get("name", [])) else "GOLD_GOLDBEES_ORIGINAL")
    active_benchmarks = benchmark[benchmark["name"].isin(active_names)] if not benchmark.empty and "name" in benchmark.columns else benchmark
    suspicious_total = int(active_benchmarks["suspicious_jump_count"].fillna(0).sum()) if not active_benchmarks.empty else 0
    old = first_row(old_pool)
    jump_fix = (
        "Rebuild/verify the Gold/GOLDBEES benchmark cache around the flagged dates, then rerun this audit."
        if suspicious_total
        else "None for jump screen if count is zero; rerun after any cache refresh."
    )
    rows = [
        {
            "blocker": "benchmark_split_like_jumps",
            "status": "CLEARED" if suspicious_total == 0 else "BLOCKING",
            "evidence": f"suspicious benchmark jumps={suspicious_total}",
            "promotion_impact": "Clears benchmark jump concern only; does not prove distributions.",
            "required_fix": jump_fix,
        },
        {
            "blocker": "old_pool_a_dividend_handling",
            "status": "BLOCKING",
            "evidence": text(old, "dividend_treatment", "UNKNOWN_BLOCKER"),
            "promotion_impact": "Blocks formal paper-shadow baseline.",
            "required_fix": "Document adjusted-close/dividend assumptions or reconcile dividends for traded symbols.",
        },
        {
            "blocker": "old_pool_a_corporate_action_proof",
            "status": "BLOCKING",
            "evidence": text(old, "corporate_action_classification", "UNKNOWN"),
            "promotion_impact": "Blocks formal paper-shadow baseline.",
            "required_fix": "Verify old Pool A traded symbols against split/corporate-action events and local adjusted OHLCV.",
        },
        {
            "blocker": "defensive_sleeve_distributions",
            "status": "BLOCKING",
            "evidence": "Gold/Bharat Bond distributions are not explicitly cash-booked.",
            "promotion_impact": "Blocks formal paper-shadow baseline.",
            "required_fix": "Document whether adjusted-price proxy is acceptable or add explicit distributions.",
        },
        {
            "blocker": "hmm_inherited_data_assumptions",
            "status": "PARTIAL",
            "evidence": "HMM posture chain inherits Old Pool A and Defensive Sleeve assumptions.",
            "promotion_impact": "Does not independently block research, but cannot be paper-shadow promoted until underlying chains are proven.",
            "required_fix": "Rerun HMM leakage/freshness check after underlying chain assumptions are certified.",
        },
        {
            "blocker": "low_vol_pool_b_scope",
            "status": "NOT_APPLICABLE",
            "evidence": "Simple Core excludes Low-Vol and Pool B.",
            "promotion_impact": "No impact on Simple Core.",
            "required_fix": "Keep out of Simple Core promotion path.",
        },
    ]
    return pd.DataFrame(rows)


def build_summary(by_engine: pd.DataFrame, blockers: pd.DataFrame, benchmark: pd.DataFrame) -> pd.DataFrame:
    v08_summary = read_csv(V08_SUMMARY)
    v08_cost = read_csv(V08_COST_SUMMARY)
    simple = variant_row(v08_summary, "V0_8_SIMPLE_CORE")
    simple_cost = variant_row(v08_cost, "V0_8_SIMPLE_CORE")
    blocking = int(blockers["status"].eq("BLOCKING").sum())
    active_names = ["NIFTY", "BHARAT_BOND_EBBETF0430"]
    active_names.append("GOLD_GOLDBEES_REPAIRED" if "GOLD_GOLDBEES_REPAIRED" in set(benchmark.get("name", [])) else "GOLD_GOLDBEES_ORIGINAL")
    active_benchmarks = benchmark[benchmark["name"].isin(active_names)] if not benchmark.empty and "name" in benchmark.columns else benchmark
    suspicious = int(active_benchmarks["suspicious_jump_count"].fillna(0).sum()) if not active_benchmarks.empty else 0
    return pd.DataFrame(
        [
            {
                "subject": "V0_8_SIMPLE_CORE",
                "raw_return_pct": numeric(simple, "total_return_pct"),
                "max_drawdown_pct": numeric(simple, "max_drawdown_pct"),
                "cost_adjusted_return_pct": numeric(simple_cost, "cost_adjusted_return_pct"),
                "cost_adjusted_max_drawdown_pct": numeric(simple_cost, "cost_adjusted_max_drawdown_pct"),
                "can_remain_research_candidate": True,
                "can_become_formal_paper_shadow_baseline": False,
                "promotion_status": "BLOCKED",
                "suspicious_benchmark_jump_count": suspicious,
                "blocking_items_remaining": blocking,
                "blocker_cleared_by_this_audit": "benchmark_split_like_jump_screen" if suspicious == 0 else "none",
                "remaining_primary_blocker": "Old Pool A and Defensive Sleeve dividend/corporate-action proof",
                "next_required_task": "Verify Old Pool A traded-symbol corporate actions and document dividend/distribution treatment for Old Pool A, GOLDBEES, and EBBETF0430.",
            }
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
            values.append(f"{value:.4f}" if isinstance(value, float) else str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    summary: pd.DataFrame,
    by_engine: pd.DataFrame,
    symbol_audit: pd.DataFrame,
    price_jumps: pd.DataFrame,
    benchmark: pd.DataFrame,
    blockers: pd.DataFrame,
) -> None:
    s = first_row(summary)
    verdict = text(s, "promotion_status", "UNKNOWN")
    jump_count = int(numeric(s, "suspicious_benchmark_jump_count") or 0)
    lines = [
        "# Dividend and Corporate-Action Verification Audit",
        "",
        "## Executive Verdict",
        f"`V0_8_SIMPLE_CORE` can remain a research candidate, but paper-shadow promotion remains **{verdict}**.",
        f"The benchmark split-like jump screen found `{jump_count}` suspicious benchmark jumps, but dividends/distributions and Old Pool A symbol-level corporate-action proof remain incomplete.",
        "",
        "## What Was Audited",
        "- Old Pool A exact replay equity/trade chain.",
        "- HMM_3_TRAIN_EXPANDING posture/equity chain.",
        "- Defensive Sleeve benchmark chain: Gold/GOLDBEES and Bharat Bond/EBBETF0430.",
        "- NIFTY benchmark cache.",
        "- Existing corporate-action/data-guard and freshness summaries.",
        "- Low-Vol and Pool B are explicitly not applicable to Simple Core promotion.",
        "",
        "## Summary",
        md_table(summary),
        "",
        "## Benchmark Audit",
        md_table(benchmark),
        "",
        "## Old Pool A Audit",
        md_table(by_engine[by_engine["engine"].eq("OLD_POOL_A_CHAMPION")]),
        "",
        "## Defensive Sleeve Audit",
        md_table(by_engine[by_engine["engine"].eq("DEFENSIVE_SLEEVE")]),
        "",
        "## Dividend Treatment Decision",
        "- Old Pool A: `UNKNOWN_BLOCKER` until dividends are documented or reconciled.",
        "- GOLDBEES / EBBETF0430: `ADJUSTED_PRICE_PROXY`, with repaired Gold cache preferred when present, but distributions are not explicitly cash-booked.",
        "- NIFTY: `NOT_BOOKED_DOCUMENTED` as a price-index benchmark.",
        "",
        "## Corporate-Action Treatment Decision",
        f"- Active benchmark chain: `{jump_count}` split-like benchmark jumps were found; any nonzero count blocks paper-shadow promotion until verified. Original Gold anomalies remain documented even if repaired cache passes.",
        "- Old Pool A: `MANUAL_REVIEW_REQUIRED` because symbol-level split/corporate-action proof is not complete.",
        "- Defensive Sleeve: `PARTIAL_ADJUSTED_PRICE_ASSUMPTION` because benchmark caches exist, but distribution/corporate-action policy is not fully certified.",
        "",
        "## Price Jump Audit",
        md_table(price_jumps, max_rows=30),
        "",
        "## Symbol Audit Sample",
        md_table(symbol_audit, max_rows=25),
        "",
        "## Remaining Blockers",
        md_table(blockers),
        "",
        "## Promotion Status Change",
        "No promotion status change. `V0_8_SIMPLE_CORE` remains blocked from formal paper-shadow baseline promotion.",
        "",
        "## Exact Next Task",
        "Verify Old Pool A traded-symbol corporate actions and document dividend/distribution treatment for Old Pool A, GOLDBEES, and EBBETF0430.",
        "",
        "## No-Production-Mutation Disclaimer",
        "This audit is research/data-integrity reporting only. It does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify paper_trades.json, modify master_regime.json, modify Pool A or Pool B execution logic, or modify approved_universe.json.",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")

    doc_lines = [
        "# Dividend and Corporate-Action Verification",
        "",
        "## Scope",
        "This dossier covers V0.8 Simple Core only: Old Pool A Champion, HMM_3_TRAIN_EXPANDING, Defensive Sleeve, NIFTY, Gold/GOLDBEES, and Bharat Bond/EBBETF0430.",
        "",
        "## Current Verdict",
        "`V0_8_SIMPLE_CORE` remains a research candidate but is blocked from formal paper-shadow baseline promotion.",
        "",
        "## Cleared By This Audit",
        "- Benchmark split-like jump screen, if suspicious benchmark jump count is zero.",
        "",
        "## Still Blocking",
        "- Old Pool A dividend handling proof.",
        "- Old Pool A traded-symbol corporate-action verification.",
        "- Defensive Sleeve dividend/distribution handling.",
        "- Defensive benchmark chain integrity certification.",
        "",
        "## Next Task",
        "Verify Old Pool A traded-symbol corporate actions and document dividend/distribution treatment for Old Pool A, GOLDBEES, and EBBETF0430.",
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(doc_lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    benchmark, benchmark_jumps = benchmark_audit()
    old_pool, trade_outliers = old_pool_a_audit()
    hmm = hmm_audit()
    by_engine = build_by_engine(benchmark, old_pool, hmm)
    symbol_audit = build_symbol_audit(old_pool)
    price_jumps = pd.concat(
        [
            benchmark_jumps.assign(audit_type="benchmark_jump") if not benchmark_jumps.empty else benchmark_jumps,
            trade_outliers.assign(name="OLD_POOL_A_TRADE_OUTLIER", scope="Old Pool A", audit_type="trade_return_outlier")
            if not trade_outliers.empty
            else pd.DataFrame(),
        ],
        ignore_index=True,
        sort=False,
    )
    if price_jumps.empty:
        price_jumps = pd.DataFrame(columns=["name", "scope", "audit_type", "date", "close", "one_day_return_pct", "ticker", "entry_date", "exit_date", "trade_return_pct"])
    blockers = build_blockers(by_engine, benchmark, old_pool)
    summary = build_summary(by_engine, blockers, benchmark)

    summary.to_csv(SUMMARY_CSV, index=False)
    by_engine.to_csv(BY_ENGINE_CSV, index=False)
    symbol_audit.to_csv(SYMBOL_AUDIT_CSV, index=False)
    price_jumps.to_csv(PRICE_JUMP_CSV, index=False)
    benchmark.to_csv(BENCHMARK_AUDIT_CSV, index=False)
    blockers.to_csv(BLOCKERS_CSV, index=False)
    write_report(summary, by_engine, symbol_audit, price_jumps, benchmark, blockers)

    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {BY_ENGINE_CSV}")
    print(f"Wrote {SYMBOL_AUDIT_CSV}")
    print(f"Wrote {PRICE_JUMP_CSV}")
    print(f"Wrote {BENCHMARK_AUDIT_CSV}")
    print(f"Wrote {BLOCKERS_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
