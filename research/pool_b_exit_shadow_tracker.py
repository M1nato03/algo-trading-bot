"""
Pool B Exit Shadow Tracker.

This script tracks what different exit variants (A_BASELINE, B_RECOVERY_TREND, C_HYBRID_PARTIAL)
would recommend today for currently open Pool B positions.

It does NOT modify any production JSON state or dummy broker logs.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any

import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from runtime_utils import configure_utf8
from research.pool_b_exit_experiment import (
    load_open_positions,
    _fetch_ohlcv,
    simulate_variant_a,
    simulate_variant_b,
    simulate_variant_c,
    ATR_MULTIPLIER,
)

configure_utf8()

REPORT_DIR = os.path.join(ROOT_DIR, "reports", "pool_b_exit_experiments")
SHADOW_TODAY_CSV = os.path.join(REPORT_DIR, "pool_b_exit_shadow_today.csv")
SHADOW_HISTORY_CSV = os.path.join(REPORT_DIR, "pool_b_exit_shadow_history.csv")
SHADOW_REPORT_MD = os.path.join(REPORT_DIR, "pool_b_exit_shadow_report.md")


def _get_recommendation(
    trade_result: dict[str, Any],
    latest_date_str: str,
) -> tuple[str, str, float | str, float | str]:
    status = trade_result["status"]
    exit_date = trade_result["exit_date"]
    partial_date = trade_result.get("partial_exit_date", "")
    recovered = trade_result.get("recovered_date", "") != ""
    exit_reason = trade_result.get("exit_reason", "")
    
    trailing_stop = ""
    if recovered and trade_result.get("peak_after_recovery"):
        # We can't directly get the current trailing stop from the dict without the current ATR,
        # but the caller will provide ATR14 later.
        pass

    if status == "CLOSED":
        if exit_date == latest_date_str:
            if exit_reason == "STOP_LOSS":
                return "STOP_LOSS", f"Hit stop loss today", "", trade_result.get("exit_price", "")
            else:
                return "EXIT_FULL", f"Full exit triggered: {exit_reason}", "", trade_result.get("exit_price", "")
        else:
            return "ALREADY_EXITED", f"Exited previously on {exit_date} ({exit_reason})", "", ""
    else:
        # OPEN_MTM
        if partial_date == latest_date_str:
            return "EXIT_PARTIAL", "Partial exit triggered today", "", trade_result.get("partial_exit_price", "")
        elif recovered:
            return "TRAIL_ACTIVE", "Recovered, trailing stop active", "", ""
        else:
            return "HOLD", "Waiting for recovery", "", ""


def run_shadow_tracker() -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    positions, warnings = load_open_positions()
    
    today_str = datetime.now().date().isoformat()
    
    rows = []
    
    print(f"Shadow Tracker: Evaluating {len(positions)} open Pool B positions...")
    
    for idx, pos in enumerate(positions, 1):
        print(f"[{idx}/{len(positions)}] {pos.ticker}")
        df = _fetch_ohlcv(pos.ticker, period="3y")
        
        if df.empty or len(df) < 200:
            for variant in ["A_BASELINE", "B_RECOVERY_TREND", "C_HYBRID_PARTIAL"]:
                rows.append({
                    "date": today_str,
                    "ticker": pos.ticker,
                    "variant": variant,
                    "current_close": "",
                    "sma200": "",
                    "distance_to_sma_pct": "",
                    "atr14": "",
                    "current_production_status": "OPEN",
                    "recovered_above_sma": "",
                    "variant_recommendation": "INSUFFICIENT_DATA",
                    "reason": "Not enough data for indicators",
                    "estimated_unrealized_return": "",
                    "trailing_stop": "",
                    "would_exit_price": "",
                    "notes": ""
                })
            continue
            
        latest_date = df.index[-1].date().isoformat()
        latest_row = df.iloc[-1]
        close = float(latest_row["Close"])
        sma200 = float(latest_row.get("SMA200", 0.0))
        atr14 = float(latest_row.get("ATR14", 0.0))
        dist_sma = round((close - sma200) / sma200 * 100, 2) if sma200 else ""
        
        # Simulate each variant
        res_a = simulate_variant_a(pos, df)
        res_b = simulate_variant_b(pos, df)
        res_c = simulate_variant_c(pos, df)
        
        for variant, res in zip(["A_BASELINE", "B_RECOVERY_TREND", "C_HYBRID_PARTIAL"], [res_a, res_b, res_c]):
            rec, reason, trail, exit_p = _get_recommendation(res, latest_date)
            
            # Compute trailing stop if recovered and active
            if rec == "TRAIL_ACTIVE" and res.get("peak_after_recovery") and atr14:
                peak = float(res["peak_after_recovery"])
                trail = round(peak - ATR_MULTIPLIER * atr14, 2)
            
            rows.append({
                "date": today_str, # Use actual execution date instead of data date, or use latest data date. Using today.
                "ticker": pos.ticker,
                "variant": variant,
                "current_close": round(close, 2),
                "sma200": round(sma200, 2),
                "distance_to_sma_pct": dist_sma,
                "atr14": round(atr14, 2),
                "current_production_status": "OPEN",
                "recovered_above_sma": "yes" if res.get("recovered_date") else "no",
                "variant_recommendation": rec,
                "reason": reason,
                "estimated_unrealized_return": res.get("return_pct", ""),
                "trailing_stop": trail,
                "would_exit_price": exit_p,
                "notes": ""
            })

    df_today = pd.DataFrame(rows)
    df_today.to_csv(SHADOW_TODAY_CSV, index=False)
    
    # Append to history
    if os.path.exists(SHADOW_HISTORY_CSV):
        df_hist = pd.read_csv(SHADOW_HISTORY_CSV)
        # Remove any existing rows for today to avoid duplicates if run multiple times
        df_hist = df_hist[df_hist["date"] != today_str]
        df_hist = pd.concat([df_hist, df_today], ignore_index=True)
        df_hist.to_csv(SHADOW_HISTORY_CSV, index=False)
    else:
        df_today.to_csv(SHADOW_HISTORY_CSV, index=False)
        
    _generate_markdown_report(df_today, len(positions))
    
    print(f"\nShadow tracking complete! Evaluated {len(positions)} positions.")
    print(f"Results saved to {SHADOW_TODAY_CSV}")
    print(f"Report saved to {SHADOW_REPORT_MD}")


def _generate_markdown_report(df: pd.DataFrame, num_positions: int) -> None:
    lines = [
        "# Pool B Exit Shadow Tracker Report",
        "",
        f"**Date:** {datetime.now().date().isoformat()}",
        f"**Open Pool B Positions Evaluated:** {num_positions}",
        "",
        "This report tracks what each exit variant would recommend *today* for the currently open Pool B positions. "
        "It does not execute these trades or modify production state.",
        "",
        "## Summary of Recommendations Today",
        ""
    ]
    
    if df.empty:
        lines.append("*No open Pool B positions to track.*")
    else:
        lines.append("| Ticker | Variant | Recommendation | Reason | Close | SMA200 | Dist % | Trail Stop |")
        lines.append("|---|---|---|---|---|---|---|---|")
        
        # Sort so we see tickers grouped together
        df_sorted = df.sort_values(by=["ticker", "variant"])
        
        for _, row in df_sorted.iterrows():
            t = row["ticker"].replace(".NS", "").replace(".BO", "")
            v = row["variant"].replace("_", " ")
            r = row["variant_recommendation"]
            reason = row["reason"]
            c = row["current_close"]
            sma = row["sma200"]
            dist = row["distance_to_sma_pct"]
            trail = row["trailing_stop"]
            
            lines.append(f"| {t} | {v} | **{r}** | {reason} | {c} | {sma} | {dist}% | {trail} |")
            
        lines.extend([
            "",
            "## Disagreements with Baseline",
            "Tickers where Variant B or C recommends an action (EXIT_FULL, EXIT_PARTIAL, STOP_LOSS) while Baseline (A) does not, or vice versa.",
            ""
        ])
        
        disagreements = []
        for ticker, grp in df.groupby("ticker"):
            recs = dict(zip(grp["variant"], grp["variant_recommendation"]))
            a_rec = recs.get("A_BASELINE", "")
            b_rec = recs.get("B_RECOVERY_TREND", "")
            c_rec = recs.get("C_HYBRID_PARTIAL", "")
            
            active_actions = {"EXIT_FULL", "EXIT_PARTIAL", "STOP_LOSS"}
            a_action = a_rec in active_actions
            b_action = b_rec in active_actions
            c_action = c_rec in active_actions
            
            if a_action != b_action or a_action != c_action or b_action != c_action:
                disagreements.append(f"- **{ticker}**: A -> {a_rec}, B -> {b_rec}, C -> {c_rec}")
                
        if disagreements:
            lines.extend(disagreements)
        else:
            lines.append("*No disagreements today among active actions.*")
            
    with open(SHADOW_REPORT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    run_shadow_tracker()
