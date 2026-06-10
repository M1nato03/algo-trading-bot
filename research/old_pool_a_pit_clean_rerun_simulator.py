"""Run a research-only PIT-clean sensitivity simulator for Old Pool A.

This is a PIT sensitivity audit only. It does not place orders, call broker or
execution modules, mutate runtime/production JSON state, or modify live
strategy logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import math
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit


ARCHIVE_DIR = ROOT / "archive"
TRADES_PATH = ARCHIVE_DIR / "walk_forward_trades.csv"
EQUITY_PATH = ARCHIVE_DIR / "walk_forward_equity.csv"

OUT_DIR = pit.OUT_DIR
COVERAGE_AUDIT = OUT_DIR / "old_pool_a_pit_coverage_audit.csv"
MISSING_MEMBERSHIP = OUT_DIR / "old_pool_a_pit_missing_membership.csv"
VIOLATION_LEDGER = OUT_DIR / "old_pool_a_pit_violation_ledger.csv"
UNRESOLVED_LEDGER = OUT_DIR / "old_pool_a_pit_unresolved_gap_ledger.csv"
FINAL_STATUS = OUT_DIR / "old_pool_a_pit_final_status_summary.csv"
PIT_MEMBERSHIP = OUT_DIR / "pit_index_membership.csv"
ACCEPTED_LEDGER = OUT_DIR / "old_pool_a_pit_accepted_evidence_ledger.csv"

FILTER_LEDGER_OUT = OUT_DIR / "old_pool_a_pit_clean_trade_filter_ledger.csv"
SYMBOL_POLICY_OUT = OUT_DIR / "old_pool_a_pit_clean_symbol_policy.csv"
SENSITIVITY_OUT = OUT_DIR / "old_pool_a_pit_clean_sensitivity_results.csv"
EQUITY_CURVE_OUT = OUT_DIR / "old_pool_a_pit_clean_equity_curve.csv"
SUMMARY_OUT = OUT_DIR / "old_pool_a_pit_clean_summary.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_pit_clean_rerun_report.md"

VARIANTS = [
    "ORIGINAL_REPORTED",
    "DROP_KNOWN_VIOLATION_ONLY",
    "DROP_HIGH_PRIORITY_UNRESOLVED_AND_VIOLATION",
    "DROP_ALL_UNRESOLVED_AND_VIOLATION",
    "LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY",
]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    return pd.read_csv(path)


def pct(value: float) -> float:
    return round(value * 100.0, 4)


def build_symbol_policy() -> pd.DataFrame:
    coverage = read_csv(COVERAGE_AUDIT).fillna("")
    unresolved = read_csv(UNRESOLVED_LEDGER).fillna("")
    violations = read_csv(VIOLATION_LEDGER).fillna("")
    accepted = read_csv(ACCEPTED_LEDGER).fillna("")
    trades = read_csv(TRADES_PATH).fillna("")

    coverage["symbol"] = coverage["symbol"].map(pit.normalize_symbol)
    unresolved["symbol"] = unresolved["symbol"].map(pit.normalize_symbol)
    violations["symbol"] = violations["symbol"].map(pit.normalize_symbol)
    accepted["symbol"] = accepted["symbol"].map(pit.normalize_symbol)
    trades["symbol"] = trades["ticker"].map(pit.normalize_symbol)

    accepted_symbols = set(accepted["symbol"])
    violation_symbols = set(
        violations.loc[violations["status"] == "LIKELY_REAL_PIT_VIOLATION", "symbol"]
    )
    unresolved_map = {
        row["symbol"]: row.to_dict() for _, row in unresolved.iterrows()
    }
    traded_counts = trades.groupby("symbol").size().to_dict()

    symbols = sorted(set(coverage["symbol"]).union(set(trades["symbol"])))
    rows = []
    for symbol in symbols:
        cov = coverage[coverage["symbol"] == symbol]
        cov_row = cov.iloc[0].to_dict() if not cov.empty else {}
        unresolved_row = unresolved_map.get(symbol, {})

        if symbol in violation_symbols:
            policy = "KNOWN_PIT_VIOLATION"
        elif symbol in accepted_symbols:
            policy = "ACCEPTED_MANUAL_EVIDENCE"
        elif symbol in unresolved_map:
            priority = unresolved_row.get("priority", "")
            if priority == "HIGH":
                policy = "UNRESOLVED_HIGH_PRIORITY"
            elif priority == "MEDIUM":
                policy = "UNRESOLVED_MEDIUM_PRIORITY"
            elif priority == "LOW":
                if int(unresolved_row.get("trade_count", 0) or 0) == 0:
                    policy = "OOS_ONLY_NO_TRADES"
                else:
                    policy = "UNRESOLVED_LOW_PRIORITY"
            else:
                policy = "UNRESOLVED_MEDIUM_PRIORITY"
        else:
            policy = "PIT_COVERED"

        rows.append(
            {
                "symbol": symbol,
                "pit_policy_class": policy,
                "trade_count": int(traded_counts.get(symbol, cov_row.get("trade_count", 0) or 0)),
                "coverage_status": cov_row.get("coverage_status", ""),
                "first_old_pool_a_evidence_date": cov_row.get("first_old_pool_a_evidence_date", ""),
                "last_old_pool_a_evidence_date": cov_row.get("last_old_pool_a_evidence_date", ""),
                "likely_required_evidence": unresolved_row.get("likely_required_evidence", ""),
                "priority": unresolved_row.get("priority", ""),
                "policy_reason": (
                    "Safe accepted manual evidence applied."
                    if policy == "ACCEPTED_MANUAL_EVIDENCE"
                    else "Known or likely PIT timing violation."
                    if policy == "KNOWN_PIT_VIOLATION"
                    else "Unresolved PIT gap from current ledger."
                    if policy.startswith("UNRESOLVED") or policy == "OOS_ONLY_NO_TRADES"
                    else "Covered by current PIT membership evidence."
                ),
            }
        )
    return pd.DataFrame(rows).sort_values(["pit_policy_class", "symbol"]).reset_index(drop=True)


def variant_decision(policy: str, variant: str) -> tuple[str, str]:
    if variant == "ORIGINAL_REPORTED":
        return "KEEP_BASELINE", "Original reported baseline retains all historical trades."

    if policy == "KNOWN_PIT_VIOLATION":
        return "DROP_KNOWN_PIT_VIOLATION", "Known or likely PIT-unsafe trade removed."

    if policy == "PIT_COVERED":
        return "KEEP_BASELINE", "PIT-covered symbol retained."

    if policy == "ACCEPTED_MANUAL_EVIDENCE":
        return "KEEP_ACCEPTED_MANUAL", "Symbol retained via accepted safe manual PIT evidence."

    if policy == "UNRESOLVED_HIGH_PRIORITY":
        if variant in {
            "DROP_HIGH_PRIORITY_UNRESOLVED_AND_VIOLATION",
            "DROP_ALL_UNRESOLVED_AND_VIOLATION",
            "LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY",
        }:
            return "DROP_UNRESOLVED_STRICT", "High-priority unresolved PIT symbol dropped in strict sensitivity."
        return "KEEP_FOR_LOOSE_DIAGNOSTIC_ONLY", "Unresolved symbol retained only for looser diagnostic baseline."

    if policy in {"UNRESOLVED_MEDIUM_PRIORITY", "UNRESOLVED_LOW_PRIORITY"}:
        if variant == "DROP_ALL_UNRESOLVED_AND_VIOLATION":
            return "DROP_UNRESOLVED_STRICT", "All unresolved PIT symbols dropped in strict all-unresolved variant."
        if variant == "LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY":
            return "DROP_UNRESOLVED_STRICT", "Unresolved traded symbols dropped; low-priority OOS-only symbols kept diagnostically."
        return "KEEP_FOR_LOOSE_DIAGNOSTIC_ONLY", "Unresolved symbol retained only for looser diagnostic baseline."

    if policy == "OOS_ONLY_NO_TRADES":
        if variant == "LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY":
            return "KEEP_FOR_LOOSE_DIAGNOSTIC_ONLY", "Low-priority OOS-only symbol kept diagnostically, but it has no trades."
        return "KEEP_FOR_LOOSE_DIAGNOSTIC_ONLY", "OOS-only symbol has no trade impact in this replay."

    return "KEEP_BASELINE", "Default keep."


def build_trade_filter_ledger(symbol_policy: pd.DataFrame) -> pd.DataFrame:
    trades = read_csv(TRADES_PATH).fillna("")
    trades["symbol"] = trades["ticker"].map(pit.normalize_symbol)
    policy_map = symbol_policy.set_index("symbol")["pit_policy_class"].to_dict()

    rows = []
    for _, row in trades.iterrows():
        symbol = row["symbol"]
        policy = policy_map.get(symbol, "PIT_COVERED")
        for variant in VARIANTS:
            decision, reason = variant_decision(policy, variant)
            rows.append(
                {
                    "variant": variant,
                    "symbol": symbol,
                    "trade_date": row["entry_date"],
                    "exit_date": row["exit_date"],
                    "original_action_type": row.get("exit_reason", ""),
                    "original_net_pnl": float(row.get("net_pnl", 0.0) or 0.0),
                    "original_gross_pnl": float(row.get("gross_pnl", 0.0) or 0.0),
                    "pit_policy_class": policy,
                    "filter_decision": decision,
                    "reason": reason,
                }
            )
    return pd.DataFrame(rows)


def kept_trade_mask(df: pd.DataFrame) -> pd.Series:
    return ~df["filter_decision"].isin(["DROP_UNRESOLVED_STRICT", "DROP_KNOWN_PIT_VIOLATION"])


def approximate_curve(trades: pd.DataFrame, start_capital: float, variant: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    sub = trades[trades["variant"] == variant].copy()
    kept = sub[kept_trade_mask(sub)].copy()
    dropped = sub[~kept_trade_mask(sub)].copy()

    grouped = kept.groupby("exit_date", dropna=False)["original_net_pnl"].sum().reset_index()
    grouped["exit_date"] = pd.to_datetime(grouped["exit_date"], errors="coerce")
    grouped = grouped.dropna(subset=["exit_date"]).sort_values("exit_date")
    grouped["cumulative_kept_net_pnl"] = grouped["original_net_pnl"].cumsum()
    grouped["approx_total_equity"] = start_capital + grouped["cumulative_kept_net_pnl"]
    if grouped.empty:
        curve = pd.DataFrame(
            [{"variant": variant, "date": "", "approx_total_equity": start_capital, "cumulative_kept_net_pnl": 0.0}]
        )
        dd = 0.0
    else:
        grouped["running_max"] = grouped["approx_total_equity"].cummax()
        grouped["approx_drawdown_pct"] = (
            (grouped["approx_total_equity"] / grouped["running_max"]) - 1.0
        ) * 100.0
        dd = float(grouped["approx_drawdown_pct"].min())
        curve = grouped.rename(columns={"exit_date": "date"})[
            ["date", "approx_total_equity", "cumulative_kept_net_pnl", "approx_drawdown_pct"]
        ].copy()
        curve["variant"] = variant
        curve = curve[["variant", "date", "approx_total_equity", "cumulative_kept_net_pnl", "approx_drawdown_pct"]]

    kept_net = float(kept["original_net_pnl"].sum())
    dropped_net = float(dropped["original_net_pnl"].sum())
    kept_trades = len(kept)
    dropped_trades = len(dropped)
    kept_symbols = sorted(set(kept["symbol"]))
    dropped_symbols = sorted(set(dropped["symbol"]))
    win_rate = float((kept["original_net_pnl"] > 0).mean()) if kept_trades else math.nan

    return curve, {
        "kept_net_pnl": kept_net,
        "dropped_net_pnl": dropped_net,
        "kept_trades": kept_trades,
        "dropped_trades": dropped_trades,
        "kept_symbols": kept_symbols,
        "dropped_symbols": dropped_symbols,
        "approx_trade_close_max_dd_pct": dd,
        "win_rate": win_rate,
    }


def build_results(symbol_policy: pd.DataFrame, filter_ledger: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    equity = read_csv(EQUITY_PATH).fillna("")
    trades = read_csv(TRADES_PATH).fillna("")
    final_status = read_csv(FINAL_STATUS).fillna("")

    start_capital = float(equity.iloc[0]["Total_Equity"]) if not equity.empty else 1_000_000.0
    end_date = safe_str(equity.iloc[-1]["Date"]) if not equity.empty else safe_str(trades["exit_date"].max())
    start_date = safe_str(equity.iloc[0]["Date"]) if not equity.empty else safe_str(trades["entry_date"].min())
    original_end_value = float(equity.iloc[-1]["Total_Equity"]) if not equity.empty else start_capital + float(trades["net_pnl"].sum())
    original_total_return_pct = ((original_end_value / start_capital) - 1.0) * 100.0
    original_original_dd = float(equity["Drawdown_Pct"].min()) if not equity.empty else math.nan
    days = max((pd.to_datetime(end_date) - pd.to_datetime(start_date)).days, 1) if start_date and end_date else 1

    rows = []
    curves = []
    summary_rows = []
    for variant in VARIANTS:
        curve, stats = approximate_curve(filter_ledger, start_capital, variant)
        curves.append(curve)
        ending_value = start_capital + stats["kept_net_pnl"]
        total_return_pct = ((ending_value / start_capital) - 1.0) * 100.0
        years = days / 365.25
        cagr = (((ending_value / start_capital) ** (1.0 / years)) - 1.0) * 100.0 if years > 0 and ending_value > 0 else math.nan

        note = (
            "PERFORMANCE_RECONSTRUCTION_APPROXIMATE_TRADE_LEDGER_ONLY: total return uses kept trade net PnL; drawdown uses trade-close equity approximation and does not rerun the full daily MTM walk-forward."
        )
        rows.append(
            {
                "variant": variant,
                "start_date": start_date,
                "end_date": end_date,
                "start_capital": round(start_capital, 2),
                "ending_value": round(ending_value, 2),
                "trade_count_kept": stats["kept_trades"],
                "trade_count_dropped": stats["dropped_trades"],
                "symbols_kept_count": len(stats["kept_symbols"]),
                "symbols_dropped_count": len(stats["dropped_symbols"]),
                "symbols_kept": "|".join(stats["kept_symbols"]),
                "symbols_dropped": "|".join(stats["dropped_symbols"]),
                "total_return_pct": round(total_return_pct, 4),
                "cagr_pct_approx": round(cagr, 4) if not math.isnan(cagr) else math.nan,
                "max_drawdown_pct_approx": round(stats["approx_trade_close_max_dd_pct"], 4) if not math.isnan(stats["approx_trade_close_max_dd_pct"]) else math.nan,
                "win_rate_pct_approx": round(stats["win_rate"] * 100.0, 4) if not math.isnan(stats["win_rate"]) else math.nan,
                "return_delta_vs_original_pct": round(total_return_pct - original_total_return_pct, 4),
                "promotion_eligible": False,
                "performance_reconstruction_status": "APPROXIMATE_TRADE_LEDGER_ONLY",
                "notes": note,
            }
        )

        summary_rows.append(
            {
                "summary_type": "VARIANT",
                "variant": variant,
                "trade_count_kept": stats["kept_trades"],
                "trade_count_dropped": stats["dropped_trades"],
                "symbols_dropped_count": len(stats["dropped_symbols"]),
                "symbols_dropped": "|".join(stats["dropped_symbols"]),
                "known_medanta_dropped": "MEDANTA" in stats["dropped_symbols"],
                "performance_reconstruction_status": "APPROXIMATE_TRADE_LEDGER_ONLY",
                "original_reported_total_return_pct": math.nan,
                "original_reported_final_equity": math.nan,
                "original_reported_max_drawdown_pct_daily": math.nan,
                "strict_pit_coverage_after_manual_pct": math.nan,
                "pit_blocker_status": "",
                "performance_reconstruction_possible": True,
                "performance_reconstruction_note": "",
            }
        )

    results = pd.DataFrame(rows)
    curves_df = pd.concat(curves, ignore_index=True) if curves else pd.DataFrame()
    summary = pd.DataFrame(summary_rows)
    original_row = {
        "summary_type": "BASELINE_METADATA",
        "variant": "ORIGINAL_REPORTED_CONTEXT",
        "trade_count_kept": math.nan,
        "trade_count_dropped": math.nan,
        "symbols_dropped_count": math.nan,
        "symbols_dropped": "",
        "known_medanta_dropped": math.nan,
        "performance_reconstruction_status": "APPROXIMATE_TRADE_LEDGER_ONLY",
        "original_reported_total_return_pct": round(original_total_return_pct, 4),
        "original_reported_final_equity": round(original_end_value, 2),
        "original_reported_max_drawdown_pct_daily": round(original_original_dd, 4) if not math.isnan(original_original_dd) else math.nan,
        "strict_pit_coverage_after_manual_pct": float(final_status.iloc[0]["strict_pit_coverage_after_manual_pct"]) if not final_status.empty else math.nan,
        "pit_blocker_status": safe_str(final_status.iloc[0]["verdict"]) if not final_status.empty else "",
        "performance_reconstruction_possible": True,
        "performance_reconstruction_note": "Exact realized trade PnL totals are available; drawdown sensitivity is approximate because dropped-trade daily MTM and capital reallocation were not fully rerun.",
    }
    summary = pd.concat([summary, pd.DataFrame([original_row])], ignore_index=True)
    return results, curves_df, summary


def safe_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def write_report(symbol_policy: pd.DataFrame, results: pd.DataFrame, summary: pd.DataFrame, filter_ledger: pd.DataFrame) -> None:
    medanta_rows = filter_ledger[
        (filter_ledger["symbol"] == "MEDANTA")
        & (filter_ledger["variant"] == "DROP_KNOWN_VIOLATION_ONLY")
    ].copy()

    original = results[results["variant"] == "ORIGINAL_REPORTED"].iloc[0].to_dict()
    strict_all = results[results["variant"] == "DROP_ALL_UNRESOLVED_AND_VIOLATION"].iloc[0].to_dict()

    if strict_all["trade_count_dropped"] >= original["trade_count_kept"] * 0.15:
        recommendation = "CONTINUE_EVIDENCE_COLLECTION"
    else:
        recommendation = "RUN_FULL_PIT_CLEAN_WALK_FORWARD"
    if strict_all["return_delta_vs_original_pct"] < -15:
        recommendation = "DESIGN_REPLACEMENT_BASELINE"

    def table(df: pd.DataFrame, max_rows: int = 40) -> str:
        if df.empty:
            return "_No rows._"
        view = df.head(max_rows).fillna("")
        lines = [
            "| " + " | ".join(map(str, view.columns)) + " |",
            "| " + " | ".join(["---"] * len(view.columns)) + " |",
        ]
        for _, row in view.iterrows():
            vals = [str(row[c]).replace("|", "/") for c in view.columns]
            lines.append("| " + " | ".join(vals) + " |")
        return "\n".join(lines)

    report = f"""# Old Pool A PIT-Clean Rerun Sensitivity Report

Research-only PIT sensitivity audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic was modified.

## Executive Verdict
- Original PIT blocker status: `PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION`
- Current strict PIT coverage: `84.21%`
- Performance reconstruction: `APPROXIMATE_TRADE_LEDGER_ONLY`
- Known MEDANTA handling: `DROP_KNOWN_PIT_VIOLATION` in strict variants
- Final recommendation: `{recommendation}`

## Symbol Policy
{table(symbol_policy, max_rows=80)}

## Sensitivity Results
{table(results, max_rows=20)}

## MEDANTA Filter Check
{table(medanta_rows, max_rows=10)}

## Summary
{table(summary, max_rows=20)}

## Interpretation
- `DROP_KNOWN_VIOLATION_ONLY` isolates MEDANTA's likely PIT-unsafe trade(s).
- `DROP_HIGH_PRIORITY_UNRESOLVED_AND_VIOLATION` removes MEDANTA plus unresolved high-priority symbols.
- `DROP_ALL_UNRESOLVED_AND_VIOLATION` is the strictest practical trade-ledger sensitivity.
- `LOOSE_DIAGNOSTIC_KEEP_LOW_PRIORITY_OOS_ONLY` keeps low-priority OOS-only symbols conceptually, but they have no trade impact in the archived ledger.

## Reconstruction Limits
Total return and kept/dropped trade impact are reconstructable from the archived trade ledger. Max drawdown in this audit is an approximate trade-close drawdown, not a fully rerun daily MTM walk-forward with reallocated capital after dropped trades. Exact PIT-clean performance still requires a full PIT-clean walk-forward rerun.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    symbol_policy = build_symbol_policy()
    filter_ledger = build_trade_filter_ledger(symbol_policy)
    results, curves, summary = build_results(symbol_policy, filter_ledger)

    symbol_policy.to_csv(SYMBOL_POLICY_OUT, index=False)
    filter_ledger.to_csv(FILTER_LEDGER_OUT, index=False)
    results.to_csv(SENSITIVITY_OUT, index=False)
    curves.to_csv(EQUITY_CURVE_OUT, index=False)
    summary.to_csv(SUMMARY_OUT, index=False)
    write_report(symbol_policy, results, summary, filter_ledger)
    print(f"Wrote PIT-clean rerun simulator outputs to {pit.rel(OUT_DIR)}")


if __name__ == "__main__":
    main()


