"""Research-only Gold/GOLDBEES benchmark cache repair audit.

Creates a separate repaired cache for reports/full_system_replay without
overwriting the original gold_benchmark_cache.csv. No production state,
paper state, regime state, execution logic, or approved_universe.json is
modified.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    import yfinance as yf  # type: ignore
except Exception:  # pragma: no cover
    yf = None


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FULL_SYSTEM = REPORTS / "full_system_replay"
OUT_DIR = REPORTS / "data_integrity"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "GOLD_BENCHMARK_CACHE_REPAIR_AUDIT.md"

ORIGINAL_GOLD = FULL_SYSTEM / "gold_benchmark_cache.csv"
REPAIRED_GOLD = FULL_SYSTEM / "gold_benchmark_cache_repaired.csv"
V08_SUMMARY = FULL_SYSTEM / "full_system_v0_8_summary.csv"
V08_EQUITY = FULL_SYSTEM / "full_system_v0_8_equity_curve.csv"
V08_COST = FULL_SYSTEM / "full_system_v0_8_cost_adjusted_summary.csv"
DIVIDEND_BENCHMARK_AUDIT = OUT_DIR / "dividend_corporate_action_benchmark_audit.csv"

SUMMARY_CSV = OUT_DIR / "gold_benchmark_cache_repair_summary.csv"
RAW_VS_REPAIRED_CSV = OUT_DIR / "gold_benchmark_raw_vs_repaired.csv"
ANOMALY_WINDOW_CSV = OUT_DIR / "gold_benchmark_anomaly_window.csv"
DECISION_CSV = OUT_DIR / "gold_benchmark_repair_decision.csv"
V08_IMPACT_CSV = OUT_DIR / "gold_benchmark_v0_8_impact.csv"
REPORT_MD = OUT_DIR / "gold_benchmark_cache_repair_report.md"

ANOMALY_START = pd.Timestamp("2019-12-15")
ANOMALY_END = pd.Timestamp("2019-12-31")
FETCH_START = "2018-01-01"
JUMP_THRESHOLD_PCT = 25.0
V08_START = pd.Timestamp("2021-02-01")
V08_END = pd.Timestamp("2026-04-30")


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


def normalize(df: pd.DataFrame, source: str, yf_symbol: str = "GOLDBEES.NS") -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["date", "close", "source", "yf_symbol"])
    work = df.copy()
    if isinstance(work.columns, pd.MultiIndex):
        work.columns = work.columns.get_level_values(0)
    if "Date" in work.columns:
        dcol = "Date"
    elif "date" in work.columns:
        dcol = "date"
    else:
        dcol = work.columns[0]
    ccol = "Close" if "Close" in work.columns else "close" if "close" in work.columns else None
    if ccol is None:
        return pd.DataFrame(columns=["date", "close", "source", "yf_symbol"])
    out = work[[dcol, ccol]].copy().rename(columns={dcol: "date", ccol: "close"})
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.tz_localize(None)
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    out = out.dropna(subset=["date", "close"]).sort_values("date").drop_duplicates("date", keep="last")
    out["source"] = source
    out["yf_symbol"] = yf_symbol
    return out[["date", "close", "source", "yf_symbol"]]


def add_returns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy().sort_values("date")
    out["one_day_return_pct"] = out["close"].pct_change() * 100.0
    return out


def inspect_series(df: pd.DataFrame, name: str) -> dict[str, Any]:
    if df.empty:
        return {
            "series": name,
            "rows": 0,
            "min_date": "",
            "max_date": "",
            "duplicate_dates": 0,
            "missing_closes": 0,
            "near_zero_prices": 0,
            "suspicious_jumps_gt_25pct": 0,
            "max_abs_one_day_return_pct": np.nan,
            "status": "UNKNOWN",
        }
    ret = add_returns(df)
    jumps = ret[ret["one_day_return_pct"].abs() > JUMP_THRESHOLD_PCT]
    max_abs = ret["one_day_return_pct"].abs().max()
    status = "PASS"
    if len(jumps) > 0:
        status = "FAIL"
    elif int((ret["close"] <= 0.01).sum()) > 0 or int(ret["date"].duplicated().sum()) > 0:
        status = "WARN"
    return {
        "series": name,
        "rows": int(len(df)),
        "min_date": df["date"].min().date().isoformat(),
        "max_date": df["date"].max().date().isoformat(),
        "duplicate_dates": int(df["date"].duplicated().sum()),
        "missing_closes": int(df["close"].isna().sum()),
        "near_zero_prices": int((df["close"] <= 0.01).sum()),
        "suspicious_jumps_gt_25pct": int(len(jumps)),
        "max_abs_one_day_return_pct": round(float(max_abs), 4) if pd.notna(max_abs) else np.nan,
        "status": status,
    }


def fetch_yfinance() -> tuple[pd.DataFrame, str]:
    if yf is None:
        return pd.DataFrame(), "YFINANCE_UNAVAILABLE"
    try:
        end = (pd.Timestamp.today().normalize() + timedelta(days=1)).date().isoformat()
        raw = yf.download("GOLDBEES.NS", start=FETCH_START, end=end, auto_adjust=True, progress=False, threads=False)
        return normalize(raw.reset_index(), "YFINANCE_AUTO_ADJUST", "GOLDBEES.NS"), "FETCH_OK"
    except Exception as exc:
        return pd.DataFrame(), f"FETCH_FAILED_{type(exc).__name__}: {exc}"


def split_rebase_old_cache(old: pd.DataFrame) -> pd.DataFrame:
    repaired = old.copy().sort_values("date")
    close = repaired["close"].copy()
    for idx in range(len(repaired)):
        value = close.iloc[idx]
        if pd.isna(value) or value <= 0:
            continue
        left = close.iloc[max(0, idx - 4) : idx]
        right = close.iloc[idx + 1 : min(len(close), idx + 5)]
        context = pd.concat([left, right]).dropna()
        context = context[context > 0]
        if context.empty:
            continue
        median = context.median()
        if median > 0 and value / median < 0.05:
            factor = round(median / value)
            if factor in {10, 100, 1000}:
                close.iloc[idx] = value * factor
    repaired["close"] = close
    repaired["source"] = "SPLIT_REBASED_OLD_CACHE"
    repaired["yf_symbol"] = "GOLDBEES.NS"
    return repaired


def choose_repair(old: pd.DataFrame, fresh: pd.DataFrame) -> tuple[str, pd.DataFrame, str]:
    fresh_status = inspect_series(fresh, "fresh_yfinance")["status"] if not fresh.empty else "UNKNOWN"
    if fresh_status == "PASS":
        return "USE_FRESH_YFINANCE_ADJUSTED", fresh, "Fresh yfinance adjusted series has no >25% jumps."
    rebased = split_rebase_old_cache(old)
    rebased_status = inspect_series(rebased, "split_rebased_old_cache")["status"]
    if rebased_status == "PASS":
        return "SPLIT_REBASE_OLD_CACHE", rebased, "Fresh series was unavailable/unclean; two local splice rows were rebased by split factor."
    if not old.empty and old["date"].max() < V08_START:
        return "EXCLUDE_PRE_SPLIT_GOLDBEES_PERIOD", old[old["date"] >= V08_START], "Pre-v0.8 period excluded because old cache is unreliable."
    return "FAIL_MANUAL_REVIEW", old, "No clean repair candidate could be produced automatically."


def anomaly_window(old: pd.DataFrame, fresh: pd.DataFrame, repaired: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for label, df in [("original", old), ("fresh_yfinance", fresh), ("repaired", repaired)]:
        if df.empty:
            continue
        work = add_returns(df)
        window = work[(work["date"] >= ANOMALY_START) & (work["date"] <= ANOMALY_END)].copy()
        window.insert(0, "series", label)
        frames.append(window)
    if not frames:
        return pd.DataFrame(columns=["series", "date", "close", "source", "yf_symbol", "one_day_return_pct"])
    return pd.concat(frames, ignore_index=True, sort=False)


def raw_vs_repaired(old: pd.DataFrame, repaired: pd.DataFrame) -> pd.DataFrame:
    if old.empty or repaired.empty:
        return pd.DataFrame()
    merged = old[["date", "close"]].rename(columns={"close": "old_close"}).merge(
        repaired[["date", "close"]].rename(columns={"close": "repaired_close"}),
        on="date",
        how="outer",
    )
    merged["price_ratio_repaired_to_old"] = merged["repaired_close"] / merged["old_close"]
    return merged.sort_values("date")


def total_return(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> float | None:
    if df.empty:
        return None
    sub = df[(df["date"] >= start) & (df["date"] <= end)].dropna(subset=["close"]).sort_values("date")
    if len(sub) < 2 or sub["close"].iloc[0] == 0:
        return None
    return float((sub["close"].iloc[-1] / sub["close"].iloc[0] - 1.0) * 100.0)


def v08_impact(old: pd.DataFrame, repaired: pd.DataFrame, decision: str) -> pd.DataFrame:
    old_return = total_return(old, V08_START, V08_END)
    repaired_return = total_return(repaired, V08_START, V08_END)
    anomaly_inside = bool((ANOMALY_START >= V08_START) and (ANOMALY_START <= V08_END))
    delta = None
    if old_return is not None and repaired_return is not None:
        delta = repaired_return - old_return
    return pd.DataFrame(
        [
            {
                "variant": "V0_8_SIMPLE_CORE",
                "v0_8_common_start": V08_START.date().isoformat(),
                "v0_8_common_end": V08_END.date().isoformat(),
                "anomaly_inside_v0_8_common_period": anomaly_inside,
                "original_gold_v0_8_return_pct": old_return,
                "repaired_gold_v0_8_return_pct": repaired_return,
                "gold_return_delta_pct_points": delta,
                "does_v0_8_use_gold_before_2021": False,
                "v0_8_return_recomputed": False,
                "v0_8_return_impact_estimate": "NO_DIRECT_CHANGE_EXPECTED_IF_REPAIR_ONLY_TOUCHES_2019" if decision == "SPLIT_REBASE_OLD_CACHE" else "APPROX_NOT_RECOMPUTED",
            }
        ]
    )


def write_outputs(
    old: pd.DataFrame,
    fresh: pd.DataFrame,
    repaired: pd.DataFrame,
    decision: str,
    decision_reason: str,
    fetch_status: str,
) -> None:
    original_status = inspect_series(old, "original_gold_cache")
    fresh_status = inspect_series(fresh, "fresh_yfinance")
    repaired_status = inspect_series(repaired, "repaired_gold_cache")
    repaired.to_csv(REPAIRED_GOLD, index=False)

    summary = pd.DataFrame(
        [
            {
                "subject": "GOLD_GOLDBEES",
                "original_status": original_status["status"],
                "original_suspicious_jumps": original_status["suspicious_jumps_gt_25pct"],
                "repaired_status": repaired_status["status"],
                "repaired_suspicious_jumps": repaired_status["suspicious_jumps_gt_25pct"],
                "repair_decision": decision,
                "fetch_status": fetch_status,
                "repaired_cache_path": rel(REPAIRED_GOLD),
                "defensive_sleeve_blocker_status": "REDUCED_TO_DISTRIBUTION_WARN" if repaired_status["status"] == "PASS" else "STILL_BLOCKED",
                "paper_shadow_promotion_impact": "GOLD_JUMP_BLOCKER_CLEARED_BUT_DISTRIBUTION_BLOCKER_REMAINS" if repaired_status["status"] == "PASS" else "GOLD_JUMP_BLOCKER_REMAINS",
            }
        ]
    )
    decision_df = pd.DataFrame(
        [
            {
                "repair_decision": decision,
                "decision_reason": decision_reason,
                "original_status": original_status["status"],
                "fresh_status": fresh_status["status"],
                "repaired_status": repaired_status["status"],
                "use_repaired_cache_for_future_research": repaired_status["status"] == "PASS",
                "overwrite_original_cache": False,
                "manual_review_required": repaired_status["status"] != "PASS",
            }
        ]
    )
    anomaly = anomaly_window(old, fresh, repaired)
    comparison = raw_vs_repaired(old, repaired)
    impact = v08_impact(old, repaired, decision)

    summary.to_csv(SUMMARY_CSV, index=False)
    comparison.to_csv(RAW_VS_REPAIRED_CSV, index=False)
    anomaly.to_csv(ANOMALY_WINDOW_CSV, index=False)
    decision_df.to_csv(DECISION_CSV, index=False)
    impact.to_csv(V08_IMPACT_CSV, index=False)

    lines = [
        "# Gold/GOLDBEES Benchmark Cache Repair Audit",
        "",
        "## Executive Verdict",
        f"Repair decision: **{decision}**.",
        f"Original Gold cache status: `{original_status['status']}` with `{original_status['suspicious_jumps_gt_25pct']}` suspicious jumps.",
        f"Repaired Gold cache status: `{repaired_status['status']}` with `{repaired_status['suspicious_jumps_gt_25pct']}` suspicious jumps.",
        "",
        "## What Changed",
        f"A separate repaired research cache was written to `{rel(REPAIRED_GOLD)}`. The original `gold_benchmark_cache.csv` was not overwritten.",
        "",
        "## 2019 Anomaly Window",
        markdown_table(anomaly),
        "",
        "## V0.8 Impact",
        markdown_table(impact),
        "",
        "## Decision",
        markdown_table(decision_df),
        "",
        "## Status",
        "- The 2019 anomaly is outside the v0.8 common period of 2021-02-01 to 2026-04-30.",
        "- If the repaired cache passes, the Gold split-like jump blocker is reduced, but defensive sleeve dividend/distribution handling remains a blocker.",
        "- V0.8 return was not recomputed by this repair script.",
        "",
        "## Next Task",
        "Update downstream audits/replays to optionally use `gold_benchmark_cache_repaired.csv`, then rerun the dividend/corporate-action verification and v0.8 promotion hardening audits.",
        "",
        "## No-Production-Mutation Disclaimer",
        "Research/data-integrity repair only. No live trading, orders, broker/execution_router calls, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, Pool A/Pool B execution edits, or approved_universe.json edits were performed.",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")

    doc = [
        "# Gold Benchmark Cache Repair Audit",
        "",
        "## Scope",
        "Research-only verification of the GOLDBEES benchmark cache anomaly around 2019-12-19 to 2019-12-23.",
        "",
        "## Decision",
        f"`{decision}`.",
        "",
        "## Rule",
        "Keep `gold_benchmark_cache.csv` unchanged until a separate promotion task explicitly switches downstream research to the repaired cache.",
        "",
        "## Next Task",
        "Rerun dividend/corporate-action verification with repaired-cache detection enabled.",
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(doc), encoding="utf-8")


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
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


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    old = normalize(read_csv(ORIGINAL_GOLD), "ORIGINAL_GOLD_CACHE")
    fresh, fetch_status = fetch_yfinance()
    decision, repaired, reason = choose_repair(old, fresh)
    write_outputs(old, fresh, repaired, decision, reason, fetch_status)
    print(f"Wrote {REPAIRED_GOLD}")
    print(f"Wrote {SUMMARY_CSV}")
    print(f"Wrote {RAW_VS_REPAIRED_CSV}")
    print(f"Wrote {ANOMALY_WINDOW_CSV}")
    print(f"Wrote {DECISION_CSV}")
    print(f"Wrote {V08_IMPACT_CSV}")
    print(f"Wrote {REPORT_MD}")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
