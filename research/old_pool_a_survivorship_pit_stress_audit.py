"""Old Pool A survivorship/PIT stress audit.

Research/data-integrity audit only. This script stress-tests the Old Pool A
Champion replay against survivorship/current-universe fragility assumptions.
It does not enable trading, call broker/execution modules, mutate production
JSON state, modify runtime state, or edit approved_universe.json.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_SURVIVORSHIP_PIT_STRESS_AUDIT.md"

TRADES = ARCHIVE / "walk_forward_trades.csv"
EQUITY = ARCHIVE / "walk_forward_equity.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"
FORENSICS_JSON = OUT_DIR / "old_pool_a_survivorship_symbol_audit.json"
FORENSICS_CSV = OUT_DIR / "old_pool_a_survivorship_symbol_audit.csv"
OLD_WF_AUDIT = ROOT / "docs" / "strategy_dossiers" / "OLD_WALK_FORWARD_EDGE_AUDIT.md"
PRESERVATION_PLAN = ROOT / "docs" / "strategy_dossiers" / "POOL_A_CHAMPION_PRESERVATION_PLAN.md"

REPORT_MD = OUT_DIR / "old_pool_a_survivorship_pit_stress_report.md"
SYMBOL_CONTRIB_OUT = OUT_DIR / "old_pool_a_symbol_contribution_audit.csv"
TOP_WINNER_OUT = OUT_DIR / "old_pool_a_top_winner_removal_stress.csv"
RANDOM_OUT = OUT_DIR / "old_pool_a_random_symbol_removal_stress.csv"
HAIRCUT_OUT = OUT_DIR / "old_pool_a_return_haircut_stress.csv"
PIT_EVIDENCE_OUT = OUT_DIR / "old_pool_a_pit_evidence_feasibility.csv"
BLOCKER_OUT = OUT_DIR / "old_pool_a_survivorship_pit_blocker_update.csv"
SUMMARY_OUT = OUT_DIR / "old_pool_a_survivorship_pit_stress_summary.csv"

RANDOM_SEED = 42
RANDOM_ITERATIONS = 500
INITIAL_CAPITAL = 1_000_000.0

PROVISIONAL_BENCHMARK_CONTINUE = "PROVISIONAL_BENCHMARK_CONTINUE"
PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS = "PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS"
RESEARCH_ONLY_DOWNGRADE = "RESEARCH_ONLY_DOWNGRADE"
BLOCKED_FOR_PROMOTION = "BLOCKED_FOR_PROMOTION"
RESEARCH_ONLY_NOT_PROMOTABLE = "RESEARCH_ONLY_NOT_PROMOTABLE"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size <= 2:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def norm_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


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
                symbols.add(norm_symbol(item))
            elif isinstance(item, dict):
                for key in ("symbol", "Symbol", "ticker", "Ticker", "yfinance_symbol"):
                    if item.get(key):
                        symbols.add(norm_symbol(item[key]))
                        break
    return {symbol for symbol in symbols if symbol}


def load_trades() -> pd.DataFrame:
    trades = read_csv(TRADES)
    if trades.empty:
        raise RuntimeError(f"Missing Old Pool A trades: {TRADES}")
    trades = trades.copy()
    trades["symbol"] = trades["ticker"].map(norm_symbol)
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce").dt.tz_localize(None)
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce").dt.tz_localize(None)
    trades["entry_price"] = pd.to_numeric(trades["entry_price"], errors="coerce")
    trades["exit_price"] = pd.to_numeric(trades["exit_price"], errors="coerce")
    trades["net_pnl"] = pd.to_numeric(trades["net_pnl"], errors="coerce").fillna(0.0)
    trades["trade_return_pct"] = (trades["exit_price"] / trades["entry_price"] - 1.0) * 100.0
    return trades.dropna(subset=["symbol", "exit_date"])


def load_equity() -> pd.DataFrame:
    equity = read_csv(EQUITY)
    if equity.empty:
        raise RuntimeError(f"Missing Old Pool A equity: {EQUITY}")
    equity = equity.copy()
    equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce").dt.tz_localize(None)
    equity["Total_Equity"] = pd.to_numeric(equity["Total_Equity"], errors="coerce")
    return equity.dropna(subset=["Date", "Total_Equity"]).sort_values("Date").drop_duplicates("Date", keep="last")


def max_drawdown_pct(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return float("nan")
    return float((clean / clean.cummax() - 1.0).min() * 100.0)


def return_pct(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr_pct(series: pd.Series, dates: pd.Series | pd.Index) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    start = pd.Timestamp(dates.iloc[0] if isinstance(dates, pd.Series) else dates[0])
    end = pd.Timestamp(dates.iloc[-1] if isinstance(dates, pd.Series) else dates[-1])
    years = max((end - start).days / 365.25, 1e-9)
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def benchmark_metrics(equity: pd.DataFrame) -> dict[str, Any]:
    bench = read_csv(NIFTY_CACHE)
    if bench.empty or not {"Date", "Close"}.issubset(bench.columns):
        return {
            "benchmark_available": False,
            "benchmark_return_pct": float("nan"),
            "benchmark_cagr_pct": float("nan"),
            "benchmark_max_drawdown_pct": float("nan"),
            "benchmark_source": "UNAVAILABLE",
        }
    bench = bench.copy()
    bench["Date"] = pd.to_datetime(bench["Date"], errors="coerce").dt.tz_localize(None)
    bench["Close"] = pd.to_numeric(bench["Close"], errors="coerce")
    start = equity["Date"].min()
    end = equity["Date"].max()
    bench = bench[(bench["Date"] >= start) & (bench["Date"] <= end)].dropna(subset=["Date", "Close"]).sort_values("Date")
    return {
        "benchmark_available": len(bench) > 1,
        "benchmark_return_pct": round(return_pct(bench["Close"]), 2),
        "benchmark_cagr_pct": round(cagr_pct(bench["Close"], bench["Date"]), 2),
        "benchmark_max_drawdown_pct": round(max_drawdown_pct(bench["Close"]), 2),
        "benchmark_source": rel(NIFTY_CACHE),
    }


def build_symbol_contribution() -> pd.DataFrame:
    trades = load_trades()
    approved = load_approved_symbols()
    forensics = read_csv(FORENSICS_CSV)
    rows: list[dict[str, Any]] = []
    for symbol, group in trades.groupby("symbol"):
        returns = pd.to_numeric(group["trade_return_pct"], errors="coerce")
        pnl = pd.to_numeric(group["net_pnl"], errors="coerce").fillna(0.0)
        forensic_row = forensics[forensics.get("symbol", pd.Series(dtype=str)).astype(str).eq(symbol)] if not forensics.empty else pd.DataFrame()
        evidence_status = str(forensic_row.iloc[0].get("status", "UNKNOWN")) if not forensic_row.empty else "UNKNOWN"
        issue_type = str(forensic_row.iloc[0].get("issue_type", "UNKNOWN")) if not forensic_row.empty else "UNKNOWN"
        rows.append(
            {
                "symbol": symbol,
                "trade_count": int(len(group)),
                "total_contribution": round(float(pnl.sum()), 2),
                "contribution_method": "EXACT_NET_PNL_FROM_TRADE_LEDGER",
                "contribution_to_initial_capital_pct": round(float(pnl.sum()) / INITIAL_CAPITAL * 100.0, 4),
                "avg_return_pct": round(float(returns.mean()), 4),
                "win_rate_pct": round(float((pnl > 0).mean() * 100.0), 2),
                "best_trade_pct": round(float(returns.max()), 4),
                "worst_trade_pct": round(float(returns.min()), 4),
                "survivor_current_universe_status": "CURRENT_APPROVED_UNIVERSE_MEMBER" if symbol in approved else "NOT_CURRENT_APPROVED_OR_UNKNOWN",
                "delisted_symbol_change_evidence_status": evidence_status,
                "delisted_symbol_change_issue_type": issue_type,
                "risk_label": "SURVIVORSHIP_NEEDS_CONFIRMATION" if symbol in approved else "NON_CURRENT_SYMBOL_NEEDS_MAPPING",
            }
        )
    return pd.DataFrame(rows).sort_values("total_contribution", ascending=False)


def adjusted_equity_for_removed(eq: pd.DataFrame, trades: pd.DataFrame, removed: set[str]) -> pd.Series:
    base = eq.set_index("Date")["Total_Equity"].copy()
    if not removed:
        return base
    removed_trades = trades[trades["symbol"].isin(removed)].copy()
    if removed_trades.empty:
        return base
    daily_pnl = removed_trades.groupby("exit_date")["net_pnl"].sum()
    cumulative = daily_pnl.reindex(base.index, fill_value=0.0).cumsum()
    return (base - cumulative).clip(lower=1.0)


def stress_result(eq: pd.DataFrame, trades: pd.DataFrame, removed_symbols: list[str], bench: dict[str, Any]) -> dict[str, Any]:
    adjusted = adjusted_equity_for_removed(eq, trades, set(removed_symbols))
    ret = return_pct(adjusted)
    dd = max_drawdown_pct(adjusted)
    cagr = cagr_pct(adjusted, adjusted.index)
    return {
        "removed_symbols": ",".join(removed_symbols),
        "removed_symbol_count": len(removed_symbols),
        "approx_remaining_return_pct": round(ret, 2),
        "return_degradation_pct_points": round(return_pct(eq["Total_Equity"]) - ret, 2),
        "approx_cagr_pct": round(cagr, 2),
        "approx_max_drawdown_pct": round(dd, 2),
        "beats_benchmark_return": bool(ret > bench["benchmark_return_pct"]) if bench.get("benchmark_available") else "UNKNOWN",
        "beats_benchmark_cagr": bool(cagr > bench["benchmark_cagr_pct"]) if bench.get("benchmark_available") else "UNKNOWN",
        "meaningful_under_approximation": bool(ret > 0),
        "method": "APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE",
    }


def build_top_winner_stress(symbols: pd.DataFrame) -> pd.DataFrame:
    eq = load_equity()
    trades = load_trades()
    bench = benchmark_metrics(eq)
    rows: list[dict[str, Any]] = []
    positive = symbols[symbols["total_contribution"] > 0].sort_values("total_contribution", ascending=False)
    counts = [1, 3, 5, 10, max(1, int(round(len(symbols) * 0.20)))]
    labels = ["REMOVE_TOP_1", "REMOVE_TOP_3", "REMOVE_TOP_5", "REMOVE_TOP_10", "REMOVE_TOP_20_PCT"]
    base_ret = return_pct(eq["Total_Equity"])
    for label, count in zip(labels, counts):
        removed = positive.head(count)["symbol"].tolist()
        result = stress_result(eq, trades, removed, bench)
        result.update(
            {
                "scenario": label,
                "base_return_pct": round(base_ret, 2),
                "benchmark_return_pct": bench["benchmark_return_pct"],
                "benchmark_cagr_pct": bench["benchmark_cagr_pct"],
            }
        )
        rows.append(result)
    return pd.DataFrame(rows)


def build_random_stress(symbols: pd.DataFrame) -> pd.DataFrame:
    eq = load_equity()
    trades = load_trades()
    universe = symbols["symbol"].dropna().astype(str).tolist()
    rng = np.random.default_rng(RANDOM_SEED)
    rows: list[dict[str, Any]] = []
    base_ret = return_pct(eq["Total_Equity"])
    for pct in [5, 10, 20, 30]:
        remove_n = max(1, int(round(len(universe) * pct / 100.0)))
        returns: list[float] = []
        degradations: list[float] = []
        for _ in range(RANDOM_ITERATIONS):
            removed = list(rng.choice(universe, size=remove_n, replace=False))
            adjusted = adjusted_equity_for_removed(eq, trades, set(removed))
            ret = return_pct(adjusted)
            returns.append(ret)
            degradations.append(base_ret - ret)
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
                "median_degradation_pct_points": round(float(np.nanmedian(degradations)), 2),
                "worst_degradation_pct_points": round(float(np.nanmax(degradations)), 2),
                "method": "APPROX_NO_REDEPLOYMENT_REMOVE_SYMBOL_NET_PNL_ON_EXIT_DATE",
            }
        )
    return pd.DataFrame(rows)


def build_haircut_stress() -> pd.DataFrame:
    eq = load_equity()
    bench = benchmark_metrics(eq)
    base_ret = return_pct(eq["Total_Equity"])
    base_cagr = cagr_pct(eq["Total_Equity"], eq["Date"])
    base_dd = max_drawdown_pct(eq["Total_Equity"])
    break_even = None
    if bench.get("benchmark_available") and base_ret > 0:
        break_even = max(0.0, min(100.0, (1.0 - bench["benchmark_return_pct"] / base_ret) * 100.0))
    rows: list[dict[str, Any]] = []
    for haircut in [10, 20, 30, 40, 50]:
        remaining_ret = base_ret * (1.0 - haircut / 100.0)
        ending_equity = INITIAL_CAPITAL * (1.0 + remaining_ret / 100.0)
        synthetic = pd.Series([INITIAL_CAPITAL, ending_equity])
        dates = pd.Series([eq["Date"].iloc[0], eq["Date"].iloc[-1]])
        remaining_cagr = cagr_pct(synthetic, dates)
        rows.append(
            {
                "haircut_pct": haircut,
                "base_return_pct": round(base_ret, 2),
                "haircut_remaining_return_pct": round(remaining_ret, 2),
                "base_cagr_pct": round(base_cagr, 2),
                "haircut_remaining_cagr_pct": round(remaining_cagr, 2),
                "base_max_drawdown_pct": round(base_dd, 2),
                "benchmark_return_pct": bench["benchmark_return_pct"],
                "benchmark_cagr_pct": bench["benchmark_cagr_pct"],
                "benchmark_max_drawdown_pct": bench["benchmark_max_drawdown_pct"],
                "beats_nifty_return_after_haircut": bool(remaining_ret > bench["benchmark_return_pct"]) if bench.get("benchmark_available") else "UNKNOWN",
                "beats_nifty_cagr_after_haircut": bool(remaining_cagr > bench["benchmark_cagr_pct"]) if bench.get("benchmark_available") else "UNKNOWN",
                "drawdown_advantage_survives": bool(base_dd > bench["benchmark_max_drawdown_pct"]) if bench.get("benchmark_available") else "UNKNOWN",
                "break_even_haircut_pct_vs_nifty_return": round(break_even, 2) if break_even is not None else "UNKNOWN",
                "method": "RETURN_ONLY_HAIRCUT",
            }
        )
    return pd.DataFrame(rows)


def build_pit_evidence_feasibility() -> pd.DataFrame:
    ignored = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}
    keywords = ("universe", "symbol", "mapping", "survivorship", "pit", "point", "constituent", "nifty", "approved")
    candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in ignored]
        current = Path(dirpath)
        for filename in filenames:
            rel_lower = str((current / filename).relative_to(ROOT)).lower()
            if any(keyword in rel_lower for keyword in keywords):
                candidates.append(current / filename)
    explicit = [
        ARCHIVE / "walk_forward_oos_signals.parquet",
        ARCHIVE / "nifty50_master_history.parquet",
        ARCHIVE / "universe_metadata.json",
        ROOT / "universe_sync.py",
        FORENSICS_JSON,
        FORENSICS_CSV,
        OLD_WF_AUDIT,
        PRESERVATION_PLAN,
    ]
    rows: list[dict[str, Any]] = []
    partial_found = False
    pit_found = False
    for path in sorted(set(candidates + explicit), key=lambda p: str(p.relative_to(ROOT)).lower()):
        exists = path.exists()
        name = path.name.lower()
        rel_path = rel(path)
        verdict = "NO_PIT_EVIDENCE_FOUND"
        evidence_type = "MISSING"
        note = ""
        if exists:
            if "walk_forward_oos_signals" in name:
                verdict = "PARTIAL_EVIDENCE_FOUND"
                evidence_type = "ARCHIVED_DATED_SIGNAL_FILE"
                note = "Dated signal rows exist, but parent master history is static approved-universe filtered."
                partial_found = True
            elif "old_pool_a_survivorship_symbol_audit" in name:
                verdict = "PARTIAL_EVIDENCE_FOUND"
                evidence_type = "FORENSIC_AUDIT"
                note = "Forensic audit exists and classifies PIT as unsafe, not cleared."
                partial_found = True
            elif "universe_metadata" in name or "nifty50_master_history" in name:
                verdict = "PARTIAL_EVIDENCE_FOUND"
                evidence_type = "STATIC_OR_METADATA_HISTORY"
                note = "Useful metadata/history, not date-by-date constituent membership proof."
                partial_found = True
            elif "approved_universe" in name:
                evidence_type = "CURRENT_UNIVERSE_FILE"
                note = "Current universe file is not PIT evidence."
            elif any(term in name for term in ["map", "symbol", "survivorship", "universe"]):
                verdict = "PARTIAL_EVIDENCE_FOUND"
                evidence_type = "SUPPORTING_FILE"
                note = "Supporting file found, but not proof of complete historical membership."
                partial_found = True
        rows.append(
            {
                "file_path": rel_path,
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
            "note": "No complete date-by-date historical universe membership source was found for Old Pool A.",
        }
    )
    return pd.DataFrame(rows)


def old_pool_a_stress_promotion_status(
    *,
    pit_evidence_verdict: str,
    survivorship_blocker_status: str,
    stress_resilient: bool,
    static_universe_filtered: bool = True,
    symbol_change_resolved: bool = False,
    adjusted_ohlcv_resolved: bool = False,
    close_execution_realism_addressed: bool = False,
) -> dict[str, Any]:
    blockers: list[str] = []
    if pit_evidence_verdict != "PIT_EVIDENCE_FOUND":
        blockers.append("missing_pit_universe_evidence")
    if survivorship_blocker_status != "CLEARED":
        blockers.append("survivorship_not_cleared")
    if static_universe_filtered:
        blockers.append("static_approved_universe_filtered_history")
    if not symbol_change_resolved:
        blockers.append("symbol_change_delisted_unresolved")
    if not adjusted_ohlcv_resolved:
        blockers.append("adjusted_ohlcv_corporate_action_proxy")
    if not close_execution_realism_addressed:
        blockers.append("close_execution_realism_not_addressed")

    if not blockers:
        return {
            "decision": PROVISIONAL_BENCHMARK_CONTINUE,
            "promotable": True,
            "research_only_not_promotable": False,
            "blockers": [],
        }
    decision = PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS if stress_resilient else RESEARCH_ONLY_DOWNGRADE
    return {
        "decision": decision,
        "promotable": False,
        "research_only_not_promotable": True,
        "blockers": blockers,
    }


def build_blocker_update(top: pd.DataFrame, randoms: pd.DataFrame, pit: pd.DataFrame) -> pd.DataFrame:
    top10 = top[top["scenario"].eq("REMOVE_TOP_10")]
    top10_return = float(top10["approx_remaining_return_pct"].iloc[0]) if not top10.empty else float("nan")
    random30 = randoms[randoms["scenario"].eq("RANDOM_REMOVE_30_PCT_SYMBOLS")]
    random30_worst = float(random30["worst_remaining_return_pct"].iloc[0]) if not random30.empty else float("nan")
    pit_overall = pit[pit["file_path"].eq("OVERALL")]["pit_evidence_verdict"].iloc[0] if not pit.empty else "UNKNOWN"
    resilient = bool(top10_return > 0 and random30_worst > 0)
    survivorship_status = "WATCH_BLOCKER" if resilient else "BLOCKING"
    pit_status = "WATCH_BLOCKER" if pit_overall == "PARTIAL_EVIDENCE_FOUND" else "BLOCKING"
    return pd.DataFrame(
        [
            {
                "blocker": "survivorship_current_universe_risk",
                "status": survivorship_status,
                "evidence": f"remove_top10_return={top10_return:.2f}; random30_worst_return={random30_worst:.2f}",
                "promotion_impact": "Stress resilience can support provisional benchmark use, not production promotion.",
            },
            {
                "blocker": "PIT_universe_evidence",
                "status": pit_status,
                "evidence": f"pit_evidence={pit_overall}; forensic verdict remains POINT_IN_TIME_UNSAFE.",
                "promotion_impact": "Missing PIT evidence cannot become CLEARED.",
            },
            {
                "blocker": "symbol_change_delisted_representation",
                "status": "BLOCKING",
                "evidence": "No traded non-current/delisted representation or complete symbol lineage map was found.",
                "promotion_impact": "Blocks production-grade promotion.",
            },
            {
                "blocker": "adjusted_ohlcv_corporate_action_assumption",
                "status": "WATCH_BLOCKER",
                "evidence": "Forensic audit found adjusted OHLCV/corporate-action proxy, not full cashflow/action replay.",
                "promotion_impact": "Keep as research/provisional benchmark only.",
            },
            {
                "blocker": "close_fill_execution_realism",
                "status": "WATCH_BLOCKER",
                "evidence": "Old simulator uses same-day close entries/time exits and stop/target daily-bar touches.",
                "promotion_impact": "Needs 3:20 PM/next-open execution realism report.",
            },
            {
                "blocker": "benchmark_comparison_validity",
                "status": "REDUCED_TO_WARN",
                "evidence": "NIFTY benchmark cache exists for comparison, but benchmark comparison does not cure universe bias.",
                "promotion_impact": "Benchmark remains useful for provisional comparison.",
            },
        ]
    )


def build_summary(top: pd.DataFrame, randoms: pd.DataFrame, haircuts: pd.DataFrame, pit: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    eq = load_equity()
    bench = benchmark_metrics(eq)
    top10 = top[top["scenario"].eq("REMOVE_TOP_10")].iloc[0].to_dict()
    random30 = randoms[randoms["scenario"].eq("RANDOM_REMOVE_30_PCT_SYMBOLS")].iloc[0].to_dict()
    pit_overall = pit[pit["file_path"].eq("OVERALL")]["pit_evidence_verdict"].iloc[0]
    survivorship_status = blockers[blockers["blocker"].eq("survivorship_current_universe_risk")]["status"].iloc[0]
    stress_resilient = bool(top10["approx_remaining_return_pct"] > 0 and random30["worst_remaining_return_pct"] > 0)
    decision = old_pool_a_stress_promotion_status(
        pit_evidence_verdict=pit_overall,
        survivorship_blocker_status=survivorship_status,
        stress_resilient=stress_resilient,
    )
    return pd.DataFrame(
        [
            {
                "subject": "OLD_POOL_A_SURVIVORSHIP_PIT_STRESS_AUDIT",
                "base_return_pct": round(return_pct(eq["Total_Equity"]), 2),
                "base_cagr_pct": round(cagr_pct(eq["Total_Equity"], eq["Date"]), 2),
                "base_max_drawdown_pct": round(max_drawdown_pct(eq["Total_Equity"]), 2),
                "benchmark_return_pct": bench["benchmark_return_pct"],
                "benchmark_cagr_pct": bench["benchmark_cagr_pct"],
                "benchmark_max_drawdown_pct": bench["benchmark_max_drawdown_pct"],
                "top10_removed_return_pct": top10["approx_remaining_return_pct"],
                "random30_worst_return_pct": random30["worst_remaining_return_pct"],
                "pit_evidence_verdict": pit_overall,
                "survivorship_blocker_status": survivorship_status,
                "updated_old_pool_a_benchmark_recommendation": decision["decision"],
                "old_pool_a_research_only_not_promotable": bool(decision["research_only_not_promotable"]),
                "old_pool_a_promoted": False,
                "remaining_blockers": "|".join(decision["blockers"]),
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
        lines.append("| " + " | ".join(str(row.get(col, "")).replace("\n", " ") for col in cols) + " |")
    return "\n".join(lines)


def build_report(summary: pd.DataFrame, symbols: pd.DataFrame, top: pd.DataFrame, randoms: pd.DataFrame, haircuts: pd.DataFrame, pit: pd.DataFrame, blockers: pd.DataFrame) -> str:
    s = summary.iloc[0].to_dict()
    return "\n".join(
        [
            "# Old Pool A Survivorship/PIT Stress Audit",
            "",
            "Audit/report only. No live trading, broker/execution calls, production JSON mutation, `paper_trades.json`, `master_regime.json`, Pool A/Pool B execution edits, or `approved_universe.json` edits were performed.",
            "",
            "## Executive Verdict",
            f"- Updated Old Pool A benchmark recommendation: **{s['updated_old_pool_a_benchmark_recommendation']}**",
            f"- PIT evidence verdict: **{s['pit_evidence_verdict']}**",
            f"- Survivorship blocker status: **{s['survivorship_blocker_status']}**",
            f"- Research-only / not promotable: **{s['old_pool_a_research_only_not_promotable']}**",
            "",
            "Old Pool A remains useful as a provisional benchmark, but stress resilience does not clear PIT/survivorship blockers.",
            "",
            "## Universe Source",
            "`archive/build_master_dataset.py -> archive/nifty50_master_history.parquet -> archive/walk_forward_oos_signals.parquet -> archive/walk_forward_portfolio_sim.py`.",
            "",
            "The parent master history is static-approved-universe filtered, so this stress audit quantifies fragility; it does not cleanse the data.",
            "",
            "## PIT Evidence Found Or Not",
            md_table(pit, max_rows=80),
            "",
            "## Symbol Concentration Findings",
            md_table(symbols.head(30)),
            "",
            "## Top-Winner Removal Stress",
            md_table(top),
            "",
            "## Random Symbol Removal Stress",
            md_table(randoms),
            "",
            "## Return Haircut Stress",
            md_table(haircuts),
            "",
            "## Updated Blocker Status",
            md_table(blockers),
            "",
            "## Impact on Central Data-Integrity Checklist",
            "- Previous Old Pool A central checklist status: `FAIL / RESEARCH_ONLY_NOT_PROMOTABLE`.",
            f"- New stress recommendation: `{s['updated_old_pool_a_benchmark_recommendation']}`.",
            "- Blocker change: concentration fragility is quantified, but PIT/current-universe/symbol-lineage blockers remain.",
            f"- Old Pool A remains `RESEARCH_ONLY_NOT_PROMOTABLE`: `{s['old_pool_a_research_only_not_promotable']}`.",
            "- Exact remaining evidence needed: dated historical universe membership, delisted/renamed/merged symbol map, corporate-action/dividend proof, and close/near-close execution realism.",
            "",
            "## Exact Next Task",
            "Build or source date-by-date historical universe membership and symbol-change mapping evidence for Old Pool A, then rerun this stress audit and the central data-integrity checklist.",
            "",
            "## No-Production-Mutation Disclaimer",
            "No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, no `master_regime.json`, and no `approved_universe.json` was modified.",
            "",
        ]
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    symbols = build_symbol_contribution()
    top = build_top_winner_stress(symbols)
    randoms = build_random_stress(symbols)
    haircuts = build_haircut_stress()
    pit = build_pit_evidence_feasibility()
    blockers = build_blocker_update(top, randoms, pit)
    summary = build_summary(top, randoms, haircuts, pit, blockers)
    report = build_report(summary, symbols, top, randoms, haircuts, pit, blockers)

    symbols.to_csv(SYMBOL_CONTRIB_OUT, index=False)
    top.to_csv(TOP_WINNER_OUT, index=False)
    randoms.to_csv(RANDOM_OUT, index=False)
    haircuts.to_csv(HAIRCUT_OUT, index=False)
    pit.to_csv(PIT_EVIDENCE_OUT, index=False)
    blockers.to_csv(BLOCKER_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_MD.write_text(report, encoding="utf-8")
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
