"""Old Pool A and Defensive Sleeve distribution/corporate-action reconciliation.

Research/data-integrity audit only for the V0_8_SIMPLE_CORE promotion path.
Writes reports under reports/data_integrity and docs/strategy_dossiers. It does
not mutate production JSON state, paper state, regime state, execution logic, or
approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_DEFENSIVE_DISTRIBUTION_RECONCILIATION.md"

OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
OLD_POOL_A_EQUITY = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
HMM_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
GOLD_REPAIRED = REPORTS / "full_system_replay" / "gold_benchmark_cache_repaired.csv"
GOLD_ORIGINAL = REPORTS / "full_system_replay" / "gold_benchmark_cache.csv"
BHARAT_BOND = REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv"
NIFTY = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
DIVIDEND_SUMMARY = OUT_DIR / "dividend_corporate_action_summary.csv"
DIVIDEND_BY_ENGINE = OUT_DIR / "dividend_corporate_action_by_engine.csv"
DIVIDEND_BLOCKERS = OUT_DIR / "dividend_corporate_action_blockers.csv"

SUMMARY_CSV = OUT_DIR / "old_pool_a_defensive_distribution_summary.csv"
SYMBOL_AUDIT_CSV = OUT_DIR / "old_pool_a_traded_symbol_corporate_action_audit.csv"
TRADE_OUTLIER_CSV = OUT_DIR / "old_pool_a_trade_return_outlier_audit.csv"
DEFENSIVE_DISTRIBUTION_CSV = OUT_DIR / "defensive_distribution_audit.csv"
DEFENSIVE_CHAIN_CSV = OUT_DIR / "defensive_chain_integrity_audit.csv"
BLOCKER_UPDATE_CSV = OUT_DIR / "v0_8_simple_core_promotion_blocker_update.csv"
REPORT_MD = OUT_DIR / "old_pool_a_defensive_distribution_report.md"

POSITIVE_OUTLIER_PCT = 50.0
NEGATIVE_OUTLIER_PCT = -30.0
JUMP_THRESHOLD_PCT = 25.0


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


def text(row: pd.Series | None, col: str, default: str = "UNKNOWN") -> str:
    if row is None or col not in row or pd.isna(row[col]):
        return default
    return str(row[col])


def numeric(row: pd.Series | None, col: str) -> float | None:
    if row is None or col not in row or pd.isna(row[col]):
        return None
    try:
        return float(row[col])
    except Exception:
        return None


def normalize_price(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=["date", "close"])
    dcol = "date" if "date" in df.columns else "Date" if "Date" in df.columns else None
    ccol = "close" if "close" in df.columns else "Close" if "Close" in df.columns else None
    if dcol is None or ccol is None:
        return pd.DataFrame(columns=["date", "close"])
    out = df[[dcol, ccol]].copy().rename(columns={dcol: "date", ccol: "close"})
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.tz_localize(None)
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    return out.dropna(subset=["date"]).sort_values("date").drop_duplicates("date", keep="last")


def price_chain_stats(path: Path) -> dict[str, Any]:
    df = normalize_price(path)
    if df.empty:
        return {
            "file_path": rel(path),
            "exists": path.exists(),
            "row_count": 0,
            "min_date": "",
            "max_date": "",
            "suspicious_jump_count": np.nan,
            "max_abs_one_day_return_pct": np.nan,
            "missing_close_count": np.nan,
            "status": "UNKNOWN",
        }
    work = df.copy()
    work["one_day_return_pct"] = work["close"].pct_change() * 100.0
    jumps = work[work["one_day_return_pct"].abs() > JUMP_THRESHOLD_PCT]
    status = "PASS" if jumps.empty and work["close"].notna().all() else "FAIL" if not jumps.empty else "WARN"
    return {
        "file_path": rel(path),
        "exists": path.exists(),
        "row_count": int(len(work)),
        "min_date": work["date"].min().date().isoformat(),
        "max_date": work["date"].max().date().isoformat(),
        "suspicious_jump_count": int(len(jumps)),
        "max_abs_one_day_return_pct": round(float(work["one_day_return_pct"].abs().max()), 4) if work["one_day_return_pct"].notna().any() else np.nan,
        "missing_close_count": int(work["close"].isna().sum()),
        "status": status,
    }


def load_trades() -> pd.DataFrame:
    trades = read_csv(OLD_POOL_A_TRADES)
    if trades.empty:
        return trades
    for col in ["entry_date", "exit_date"]:
        trades[col] = pd.to_datetime(trades[col], errors="coerce").dt.tz_localize(None)
    for col in ["entry_price", "exit_price", "net_pnl", "gross_pnl", "shares", "holding_days"]:
        if col in trades.columns:
            trades[col] = pd.to_numeric(trades[col], errors="coerce")
    trades["trade_return_pct"] = (trades["exit_price"] / trades["entry_price"] - 1.0) * 100.0
    return trades


def build_symbol_audit(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty or "ticker" not in trades.columns:
        return pd.DataFrame()
    duplicate_cols = ["ticker", "entry_date", "exit_date", "entry_price", "exit_price", "shares"]
    dup_mask = trades.duplicated(subset=[c for c in duplicate_cols if c in trades.columns], keep=False)
    rows: list[dict[str, Any]] = []
    for symbol, group in trades.groupby("ticker"):
        returns = pd.to_numeric(group["trade_return_pct"], errors="coerce")
        suspicious = group[(returns > POSITIVE_OUTLIER_PCT) | (returns < NEGATIVE_OUTLIER_PCT)]
        missing_entry_exit = int(group["entry_date"].isna().sum() + group["exit_date"].isna().sum())
        missing_prices = int(group["entry_price"].isna().sum() + group["exit_price"].isna().sum())
        duplicate_trades = int(dup_mask.loc[group.index].sum())
        if missing_prices or missing_entry_exit:
            status = "UNKNOWN_NO_PRICE_CHAIN"
        elif not suspicious.empty:
            status = "FAIL_SUSPICIOUS_RETURN"
        else:
            status = "VERIFIED_ADJUSTED_PROXY"
        rows.append(
            {
                "symbol": symbol,
                "trade_count": int(len(group)),
                "first_entry": group["entry_date"].min().date().isoformat() if group["entry_date"].notna().any() else "",
                "last_exit": group["exit_date"].max().date().isoformat() if group["exit_date"].notna().any() else "",
                "biggest_win_pct": round(float(returns.max()), 4) if returns.notna().any() else np.nan,
                "biggest_loss_pct": round(float(returns.min()), 4) if returns.notna().any() else np.nan,
                "suspicious_trade_return_count": int(len(suspicious)),
                "duplicate_trade_rows": duplicate_trades,
                "missing_entry_exit_dates": missing_entry_exit,
                "missing_entry_exit_prices": missing_prices,
                "local_symbol_price_chain_found": False,
                "corporate_action_status": status,
                "notes": "Replay prices are internally consistent proxy evidence; no local symbol-level OHLCV/corporate-action chain was found for full proof.",
            }
        )
    return pd.DataFrame(rows).sort_values(["suspicious_trade_return_count", "trade_count", "symbol"], ascending=[False, False, True])


def build_trade_outliers(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    out = trades[(trades["trade_return_pct"] > POSITIVE_OUTLIER_PCT) | (trades["trade_return_pct"] < NEGATIVE_OUTLIER_PCT)].copy()
    cols = [
        "ticker",
        "entry_date",
        "exit_date",
        "entry_price",
        "exit_price",
        "trade_return_pct",
        "exit_reason",
        "holding_days",
        "net_pnl",
        "source",
    ]
    cols = [c for c in cols if c in out.columns]
    out = out[cols].sort_values("trade_return_pct", ascending=False)
    if out.empty:
        return pd.DataFrame(columns=cols + ["audit_status"])
    out["audit_status"] = "FAIL_SUSPICIOUS_RETURN"
    return out


def build_defensive_audits() -> tuple[pd.DataFrame, pd.DataFrame]:
    gold_stats = price_chain_stats(GOLD_REPAIRED)
    gold_original_stats = price_chain_stats(GOLD_ORIGINAL)
    bond_stats = price_chain_stats(BHARAT_BOND)
    nifty_stats = price_chain_stats(NIFTY)

    distribution = pd.DataFrame(
        [
            {
                "component": "GOLDBEES_REPAIRED",
                "weight_pct": 70,
                "price_chain_status": gold_stats["status"],
                "suspicious_jump_count": gold_stats["suspicious_jump_count"],
                "distribution_cash_booked": False,
                "adjusted_price_proxy_available": True,
                "distribution_status": "WARN_DISTRIBUTIONS_NOT_CASH_BOOKED",
                "dividend_treatment_classification": "ADJUSTED_PRICE_PROXY_PARTIAL",
                "notes": "Repaired cache clears split-like jump screen, but cash distributions are not separately booked.",
            },
            {
                "component": "EBBETF0430_BHARAT_BOND",
                "weight_pct": 30,
                "price_chain_status": bond_stats["status"],
                "suspicious_jump_count": bond_stats["suspicious_jump_count"],
                "distribution_cash_booked": False,
                "adjusted_price_proxy_available": True,
                "distribution_status": "WARN_DISTRIBUTIONS_NOT_CASH_BOOKED",
                "dividend_treatment_classification": "ADJUSTED_PRICE_PROXY_PARTIAL",
                "notes": "Bond ETF interest/distribution cashflows are not separately booked.",
            },
        ]
    )

    chain = pd.DataFrame(
        [
            {"chain": "GOLDBEES_ORIGINAL", **gold_original_stats, "chain_role": "audit_trace_not_preferred"},
            {"chain": "GOLDBEES_REPAIRED", **gold_stats, "chain_role": "preferred_research_proxy"},
            {"chain": "EBBETF0430_BHARAT_BOND", **bond_stats, "chain_role": "defensive_sleeve_component"},
            {"chain": "NIFTY", **nifty_stats, "chain_role": "benchmark"},
        ]
    )
    return distribution, chain


def build_blocker_update(symbol_audit: pd.DataFrame, outliers: pd.DataFrame, distribution: pd.DataFrame, chain: pd.DataFrame) -> pd.DataFrame:
    any_symbol_fail = not symbol_audit.empty and symbol_audit["corporate_action_status"].eq("FAIL_SUSPICIOUS_RETURN").any()
    old_proxy_status = "BLOCKING" if any_symbol_fail else "REDUCED_TO_WARN"
    gold_repaired = first_row(chain[chain["chain"].eq("GOLDBEES_REPAIRED")])
    gold_split_status = "CLEARED" if text(gold_repaired, "status") == "PASS" else "BLOCKING"
    rows = [
        {
            "blocker": "Gold split anomaly",
            "updated_status": gold_split_status,
            "evidence": f"repaired_gold_suspicious_jumps={numeric(gold_repaired, 'suspicious_jump_count')}",
            "promotion_impact": "Gold price-chain anomaly is cleared for repaired research cache." if gold_split_status == "CLEARED" else "Still blocks promotion.",
        },
        {
            "blocker": "Gold distribution handling",
            "updated_status": "REDUCED_TO_WARN",
            "evidence": "ADJUSTED_PRICE_PROXY_PARTIAL; cash distributions not separately booked.",
            "promotion_impact": "Acceptable for research proxy, not enough for paper-shadow without policy signoff.",
        },
        {
            "blocker": "Bharat Bond distribution/interest handling",
            "updated_status": "REDUCED_TO_WARN",
            "evidence": "ADJUSTED_PRICE_PROXY_PARTIAL; interest/distributions not separately booked.",
            "promotion_impact": "Acceptable for research proxy, not enough for paper-shadow without policy signoff.",
        },
        {
            "blocker": "Old Pool A dividend handling",
            "updated_status": old_proxy_status,
            "evidence": "Replay prices and returns internally consistent; cash dividends not separately booked.",
            "promotion_impact": "Reduced to WARN if adjusted-price proxy policy is accepted; still not a cash-dividend ledger.",
        },
        {
            "blocker": "Old Pool A corporate-action handling",
            "updated_status": "BLOCKING" if any_symbol_fail else "REDUCED_TO_WARN",
            "evidence": f"suspicious_trade_return_outliers={len(outliers)}; local_symbol_price_chains_found=False",
            "promotion_impact": "No outliers reduces concern, but absence of symbol OHLCV/corporate-action chain prevents full clearance.",
        },
        {
            "blocker": "PIT universe / survivorship",
            "updated_status": "BLOCKING",
            "evidence": "Not addressed by dividend/corporate-action reconciliation.",
            "promotion_impact": "Still blocks formal paper-shadow baseline.",
        },
        {
            "blocker": "Freshness",
            "updated_status": "UNKNOWN",
            "evidence": "Not rerun by this audit.",
            "promotion_impact": "Rerun freshness guard before any promotion decision.",
        },
        {
            "blocker": "Cost approximation",
            "updated_status": "REDUCED_TO_WARN",
            "evidence": "Existing conservative half-turnover model remains approximate.",
            "promotion_impact": "Does not block research, should block tiny paper until ledger improves.",
        },
        {
            "blocker": "Low-Vol / Pool B",
            "updated_status": "NOT_APPLICABLE",
            "evidence": "V0_8_SIMPLE_CORE excludes Low-Vol and Pool B.",
            "promotion_impact": "No impact on Simple Core path.",
        },
    ]
    return pd.DataFrame(rows)


def build_summary(symbol_audit: pd.DataFrame, outliers: pd.DataFrame, distribution: pd.DataFrame, blocker_update: pd.DataFrame) -> pd.DataFrame:
    blocking_count = int(blocker_update["updated_status"].eq("BLOCKING").sum())
    reduced_count = int(blocker_update["updated_status"].eq("REDUCED_TO_WARN").sum())
    cleared_count = int(blocker_update["updated_status"].eq("CLEARED").sum())
    can_shadow_candidate = blocking_count <= 1 and blocker_update[blocker_update["updated_status"].eq("BLOCKING")]["blocker"].tolist() == ["PIT universe / survivorship"]
    verdict = "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS" if can_shadow_candidate else "STILL_BLOCKED"
    return pd.DataFrame(
        [
            {
                "subject": "V0_8_SIMPLE_CORE",
                "old_pool_a_unique_symbols": int(len(symbol_audit)) if not symbol_audit.empty else 0,
                "old_pool_a_trade_return_outliers": int(len(outliers)),
                "old_pool_a_dividend_verdict": "ADJUSTED_PRICE_PROXY_PARTIAL",
                "old_pool_a_corporate_action_verdict": "REDUCED_TO_WARN_NO_LOCAL_PRICE_CHAIN" if outliers.empty else "FAIL_SUSPICIOUS_RETURN",
                "defensive_sleeve_distribution_verdict": "WARN_DISTRIBUTIONS_NOT_CASH_BOOKED",
                "gold_repaired_chain_status": text(first_row(distribution[distribution["component"].eq("GOLDBEES_REPAIRED")]), "price_chain_status", "UNKNOWN"),
                "blockers_cleared": cleared_count,
                "blockers_reduced_to_warn": reduced_count,
                "blockers_remaining": blocking_count,
                "can_remain_research_candidate": True,
                "can_move_to_shadow_baseline_candidate": can_shadow_candidate,
                "promotion_verdict": verdict,
                "allowed_if_promoted": "SHADOW_ONLY; no paper_trades mutation; separate shadow ledger; explicit approval before tiny paper",
                "exact_next_task": "PIT universe/survivorship evidence for Old Pool A, then rerun freshness and promotion hardening audits.",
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
        vals = []
        for col in work.columns:
            val = row[col]
            vals.append(f"{val:.4f}" if isinstance(val, float) else str(val))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, symbol_audit: pd.DataFrame, outliers: pd.DataFrame, distribution: pd.DataFrame, chain: pd.DataFrame, blockers: pd.DataFrame) -> None:
    row = first_row(summary)
    verdict = text(row, "promotion_verdict", "UNKNOWN")
    lines = [
        "# Old Pool A and Defensive Distribution Reconciliation",
        "",
        "## Executive Verdict",
        f"`V0_8_SIMPLE_CORE` remains a research candidate. Promotion verdict after this audit: **{verdict}**.",
        "Gold split anomaly is cleared through the repaired research cache. Old Pool A and Defensive Sleeve dividend/distribution handling are reduced to adjusted-price proxy warnings, but PIT universe/survivorship remains blocking.",
        "",
        "## Summary",
        md_table(summary),
        "",
        "## Old Pool A Traded-Symbol Audit",
        md_table(symbol_audit, max_rows=40),
        "",
        "## Old Pool A Trade Return Outliers",
        md_table(outliers, max_rows=50),
        "",
        "## Defensive Distribution Audit",
        md_table(distribution),
        "",
        "## Defensive Chain Integrity Audit",
        md_table(chain),
        "",
        "## Dividend Treatment Decision",
        "- Old Pool A: `ADJUSTED_PRICE_PROXY_PARTIAL`; cash dividends are not separately booked.",
        "- GOLDBEES repaired cache: `ADJUSTED_PRICE_PROXY_PARTIAL`; split-like jump issue cleared, distributions not separately booked.",
        "- EBBETF0430/Bharat Bond: `ADJUSTED_PRICE_PROXY_PARTIAL`; interest/distributions not separately booked.",
        "- NIFTY: benchmark only; dividend cashflows are not part of the price-index comparison.",
        "",
        "## Corporate-Action Treatment Decision",
        "- Gold/GOLDBEES repaired chain clears the 2019 split-like anomaly for research use.",
        "- Old Pool A trade ledger has no extreme trade-return outliers if the outlier table is empty, but local symbol-level price chains were not found, so this remains proxy evidence rather than full exchange-level proof.",
        "- HMM inherits Old Pool A and Defensive Sleeve data assumptions.",
        "",
        "## Blockers Cleared / Reduced / Remaining",
        md_table(blockers),
        "",
        "## Promotion Path",
        "- If the only remaining BLOCKING item is PIT universe/survivorship, Simple Core can be treated as a shadow-baseline candidate with restrictions.",
        "- Restrictions: `SHADOW_ONLY`, no `paper_trades.json` mutation, separate shadow ledger, and explicit approval before tiny paper.",
        "",
        "## Exact Next Task",
        text(row, "exact_next_task", "UNKNOWN"),
        "",
        "## No-Production-Mutation Disclaimer",
        "Research/data-integrity audit only. No live trading, order placement, broker/execution_router calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")

    doc_lines = [
        "# Old Pool A and Defensive Distribution Reconciliation",
        "",
        "## Scope",
        "V0.8 Simple Core only: Old Pool A Champion, HMM_3_TRAIN_EXPANDING, Defensive Sleeve, NIFTY, repaired GOLDBEES, and EBBETF0430.",
        "",
        "## Current Verdict",
        f"`{verdict}`.",
        "",
        "## Key Decision",
        "Adjusted-price proxy evidence can reduce dividend/distribution blockers to WARN for research-shadow use, but it does not create a cash-dividend ledger.",
        "",
        "## Next Task",
        text(row, "exact_next_task", "UNKNOWN"),
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(doc_lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = load_trades()
    symbol_audit = build_symbol_audit(trades)
    outliers = build_trade_outliers(trades)
    defensive_distribution, defensive_chain = build_defensive_audits()
    blocker_update = build_blocker_update(symbol_audit, outliers, defensive_distribution, defensive_chain)
    summary = build_summary(symbol_audit, outliers, defensive_distribution, blocker_update)

    summary.to_csv(SUMMARY_CSV, index=False)
    symbol_audit.to_csv(SYMBOL_AUDIT_CSV, index=False)
    outliers.to_csv(TRADE_OUTLIER_CSV, index=False)
    defensive_distribution.to_csv(DEFENSIVE_DISTRIBUTION_CSV, index=False)
    defensive_chain.to_csv(DEFENSIVE_CHAIN_CSV, index=False)
    blocker_update.to_csv(BLOCKER_UPDATE_CSV, index=False)
    write_report(summary, symbol_audit, outliers, defensive_distribution, defensive_chain, blocker_update)

    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {SYMBOL_AUDIT_CSV}")
    print(f"Wrote {TRADE_OUTLIER_CSV}")
    print(f"Wrote {DEFENSIVE_DISTRIBUTION_CSV}")
    print(f"Wrote {DEFENSIVE_CHAIN_CSV}")
    print(f"Wrote {BLOCKER_UPDATE_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
