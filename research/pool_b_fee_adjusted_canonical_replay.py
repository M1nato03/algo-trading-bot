from __future__ import annotations

from pathlib import Path

import pandas as pd

from broker_fee_config_order_intent_ledger import build_fee_config, config_value


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_b_certification"
TRADES_CSV = ROOT / "reports" / "pool_b_production_replay" / "pool_b_production_trades.csv"
EQUITY_CSV = ROOT / "reports" / "pool_b_production_replay" / "pool_b_production_equity_curve.csv"
FEE_CONFIG_CSV = ROOT / "reports" / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION_CSV = ROOT / "reports" / "turnover_cost" / "broker_fee_config_validation.csv"
ORDER_INTENT_ESTIMATE_CSV = ROOT / "reports" / "turnover_cost" / "order_intent_cost_estimate.csv"

SUMMARY_OUT = OUT_DIR / "pool_b_fee_adjusted_canonical_summary.csv"
TRADE_COSTS_OUT = OUT_DIR / "pool_b_fee_adjusted_trade_costs.csv"
EQUITY_OUT = OUT_DIR / "pool_b_fee_adjusted_equity_curve.csv"
DRAWDOWN_OUT = OUT_DIR / "pool_b_fee_adjusted_drawdown.csv"
REPORT_OUT = OUT_DIR / "pool_b_fee_adjusted_report.md"

LEGACY_COST_BPS = 20.0
LEGACY_SLIPPAGE_BPS = 10.0
CANONICAL_VARIANT = "B_RECOVERY_TREND"
GOVERNANCE_STATUS = "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS"
HEALTH_STATUS = "WATCH"
PROMOTION_STATUS = "RESEARCH_ONLY_NOT_PROMOTABLE"


def load_fee_config() -> pd.DataFrame:
    if FEE_CONFIG_CSV.exists():
        return pd.read_csv(FEE_CONFIG_CSV)
    return build_fee_config()


def read_required_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required input missing: {path}")
    return pd.read_csv(path)


def max_drawdown_pct(equity: pd.Series) -> pd.Series:
    peak = equity.cummax()
    return (equity / peak - 1.0) * 100.0


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    view = df.fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in view.iterrows():
        vals = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def build_trade_costs(trades: pd.DataFrame, fee_config: pd.DataFrame) -> pd.DataFrame:
    executed = trades[trades["action"].isin(["BUY", "SELL"])].copy()
    if executed.empty:
        raise ValueError("No executed BUY/SELL rows found in canonical Pool B trade ledger.")

    executed["date"] = pd.to_datetime(executed["date"])
    executed["shares"] = pd.to_numeric(executed["shares"], errors="coerce").fillna(0.0)
    executed["signal_close"] = pd.to_numeric(executed["signal_close"], errors="coerce")
    executed["entry_price"] = pd.to_numeric(executed.get("entry_price"), errors="coerce")
    executed["exit_price"] = pd.to_numeric(executed.get("exit_price"), errors="coerce")
    executed["trade_value"] = pd.to_numeric(executed.get("trade_value"), errors="coerce")
    executed["cost_incl_comm"] = pd.to_numeric(executed.get("cost_incl_comm"), errors="coerce")
    executed["proceeds"] = pd.to_numeric(executed.get("proceeds"), errors="coerce")

    executed["base_notional"] = executed["shares"] * executed["signal_close"]
    executed["exchange"] = executed["ticker"].astype(str).str.upper().str.endswith(".BO").map({True: "BSE", False: "NSE"})
    executed["exchange"] = executed["exchange"].fillna("NSE")

    txn_nse_bps = config_value(fee_config, "transaction_charges_NSE")
    txn_bse_bps = config_value(fee_config, "transaction_charges_BSE")
    stt_bps = config_value(fee_config, "STT")
    sebi_per_crore = config_value(fee_config, "SEBI_charges")
    stamp_bps = config_value(fee_config, "stamp_duty")
    gst_pct = config_value(fee_config, "GST")
    dp_charge = config_value(fee_config, "DP_charges")
    slippage_bps = config_value(fee_config, "slippage")

    sell_dup_rank = (
        executed[executed["action"] == "SELL"]
        .groupby([executed["date"].dt.strftime("%Y-%m-%d"), "ticker"])
        .cumcount()
    )
    executed["dp_charge_applied"] = False
    executed.loc[executed["action"] == "SELL", "dp_charge_applied"] = sell_dup_rank.eq(0).values

    buy_mask = executed["action"] == "BUY"
    sell_mask = executed["action"] == "SELL"

    executed["legacy_placeholder_fee_cost"] = 0.0
    executed.loc[buy_mask, "legacy_placeholder_fee_cost"] = (
        executed.loc[buy_mask, "cost_incl_comm"] - executed.loc[buy_mask, "trade_value"]
    ).clip(lower=0.0)
    executed.loc[sell_mask, "legacy_placeholder_fee_cost"] = (
        executed.loc[sell_mask, "shares"] * executed.loc[sell_mask, "exit_price"] - executed.loc[sell_mask, "proceeds"]
    ).clip(lower=0.0)

    executed["legacy_placeholder_slippage_cost"] = 0.0
    executed.loc[buy_mask, "legacy_placeholder_slippage_cost"] = (
        executed.loc[buy_mask, "trade_value"] - executed.loc[buy_mask, "base_notional"]
    ).clip(lower=0.0)
    executed.loc[sell_mask, "legacy_placeholder_slippage_cost"] = (
        executed.loc[sell_mask, "base_notional"] - executed.loc[sell_mask, "shares"] * executed.loc[sell_mask, "exit_price"]
    ).clip(lower=0.0)

    executed["legacy_placeholder_total_cost"] = (
        executed["legacy_placeholder_fee_cost"] + executed["legacy_placeholder_slippage_cost"]
    )

    executed["verified_brokerage_cost"] = 0.0
    executed["verified_stt_cost"] = executed["base_notional"] * stt_bps / 10_000.0
    executed["verified_transaction_cost"] = executed["base_notional"] * executed["exchange"].map(
        {"NSE": txn_nse_bps, "BSE": txn_bse_bps}
    ).fillna(txn_nse_bps) / 10_000.0
    executed["verified_sebi_cost"] = executed["base_notional"] * (sebi_per_crore / 10_000_000.0)
    executed["verified_stamp_cost"] = 0.0
    executed.loc[buy_mask, "verified_stamp_cost"] = executed.loc[buy_mask, "base_notional"] * stamp_bps / 10_000.0
    executed["verified_dp_cost"] = 0.0
    executed.loc[executed["dp_charge_applied"], "verified_dp_cost"] = dp_charge
    executed["verified_gst_cost"] = (
        executed["verified_brokerage_cost"] + executed["verified_transaction_cost"] + executed["verified_sebi_cost"]
    ) * gst_pct / 100.0
    executed["total_verified_fee_cost"] = (
        executed["verified_brokerage_cost"]
        + executed["verified_stt_cost"]
        + executed["verified_transaction_cost"]
        + executed["verified_sebi_cost"]
        + executed["verified_stamp_cost"]
        + executed["verified_dp_cost"]
        + executed["verified_gst_cost"]
    )
    executed["assumption_only_slippage_cost"] = executed["base_notional"] * slippage_bps / 10_000.0
    executed["total_verified_plus_slippage_cost"] = (
        executed["total_verified_fee_cost"] + executed["assumption_only_slippage_cost"]
    )

    executed["legacy_placeholder_fee_bps"] = executed["legacy_placeholder_fee_cost"] / executed["base_notional"] * 10_000.0
    executed["verified_fee_bps"] = executed["total_verified_fee_cost"] / executed["base_notional"] * 10_000.0
    executed["assumption_slippage_bps"] = slippage_bps

    return executed.sort_values(["date", "ticker", "action"]).reset_index(drop=True)


def build_equity_curves(equity: pd.DataFrame, trade_costs: pd.DataFrame) -> pd.DataFrame:
    curve = equity.copy()
    curve["Date"] = pd.to_datetime(curve["Date"])
    curve["published_total_equity"] = pd.to_numeric(curve["total_equity"], errors="coerce")

    daily_costs = (
        trade_costs.groupby("date", as_index=False)[
            ["legacy_placeholder_total_cost", "total_verified_fee_cost", "assumption_only_slippage_cost"]
        ]
        .sum()
        .rename(columns={"date": "Date"})
    )

    curve = curve.merge(daily_costs, on="Date", how="left")
    for col in ["legacy_placeholder_total_cost", "total_verified_fee_cost", "assumption_only_slippage_cost"]:
        curve[col] = pd.to_numeric(curve[col], errors="coerce").fillna(0.0)
        curve[f"cumulative_{col}"] = curve[col].cumsum()

    curve["reconstructed_gross_equity"] = (
        curve["published_total_equity"] + curve["cumulative_legacy_placeholder_total_cost"]
    )
    curve["verified_fee_adjusted_equity"] = (
        curve["reconstructed_gross_equity"] - curve["cumulative_total_verified_fee_cost"]
    )
    curve["verified_fee_plus_slippage_adjusted_equity"] = (
        curve["verified_fee_adjusted_equity"] - curve["cumulative_assumption_only_slippage_cost"]
    )

    curve["published_drawdown_pct"] = max_drawdown_pct(curve["published_total_equity"])
    curve["reconstructed_gross_drawdown_pct"] = max_drawdown_pct(curve["reconstructed_gross_equity"])
    curve["verified_fee_adjusted_drawdown_pct"] = max_drawdown_pct(curve["verified_fee_adjusted_equity"])
    curve["verified_fee_plus_slippage_adjusted_drawdown_pct"] = max_drawdown_pct(
        curve["verified_fee_plus_slippage_adjusted_equity"]
    )
    return curve


def pct_return(final_equity: float, initial_capital: float) -> float:
    if initial_capital == 0:
        return 0.0
    return (final_equity / initial_capital - 1.0) * 100.0


def build_summary(
    trade_costs: pd.DataFrame,
    curves: pd.DataFrame,
    fee_validation: pd.DataFrame,
    order_intent_estimate: pd.DataFrame,
) -> pd.DataFrame:
    initial_capital = float(curves["published_total_equity"].iloc[0])

    published_final = float(curves["published_total_equity"].iloc[-1])
    gross_final = float(curves["reconstructed_gross_equity"].iloc[-1])
    fee_final = float(curves["verified_fee_adjusted_equity"].iloc[-1])
    fee_slip_final = float(curves["verified_fee_plus_slippage_adjusted_equity"].iloc[-1])

    total_verified_fees = float(trade_costs["total_verified_fee_cost"].sum())
    total_slippage = float(trade_costs["assumption_only_slippage_cost"].sum())
    total_cost = total_verified_fees + total_slippage
    total_turnover = float(trade_costs["base_notional"].sum())
    total_legacy_placeholder = float(trade_costs["legacy_placeholder_total_cost"].sum())
    cost_bps = total_cost / total_turnover * 10_000.0 if total_turnover > 0 else 0.0

    validation_label = ""
    if not fee_validation.empty and "status" in fee_validation:
        row = fee_validation[fee_validation["check_name"] == "final_cost_estimate_confidence"]
        if not row.empty:
            validation_label = str(row.iloc[0]["status"])

    intent_reference_bps = float("nan")
    if not order_intent_estimate.empty and "total_estimated_cost_bps" in order_intent_estimate:
        intent_reference_bps = pd.to_numeric(order_intent_estimate["total_estimated_cost_bps"], errors="coerce").iloc[0]

    summary = pd.DataFrame(
        [
            {
                "variant": CANONICAL_VARIANT,
                "latest_date": curves["Date"].iloc[-1].strftime("%Y-%m-%d"),
                "published_canonical_return_pct": round(pct_return(published_final, initial_capital), 2),
                "raw_return_pct": round(pct_return(gross_final, initial_capital), 2),
                "verified_fee_adjusted_return_pct": round(pct_return(fee_final, initial_capital), 2),
                "verified_fee_plus_slippage_adjusted_return_pct": round(pct_return(fee_slip_final, initial_capital), 2),
                "published_canonical_max_drawdown_pct": round(float(curves["published_drawdown_pct"].min()), 2),
                "raw_max_drawdown_pct": round(float(curves["reconstructed_gross_drawdown_pct"].min()), 2),
                "fee_adjusted_max_drawdown_pct": round(float(curves["verified_fee_adjusted_drawdown_pct"].min()), 2),
                "fee_plus_slippage_adjusted_max_drawdown_pct": round(
                    float(curves["verified_fee_plus_slippage_adjusted_drawdown_pct"].min()), 2
                ),
                "total_verified_fee_cost": round(total_verified_fees, 2),
                "total_assumption_only_slippage_cost": round(total_slippage, 2),
                "total_cost": round(total_cost, 2),
                "net_turnover_notional": round(total_turnover, 2),
                "total_cost_bps": round(cost_bps, 2),
                "reconstructed_legacy_placeholder_cost_removed": round(total_legacy_placeholder, 2),
                "fee_config_confidence": validation_label or "UNKNOWN",
                "order_intent_reference_cost_bps": round(intent_reference_bps, 2) if pd.notna(intent_reference_bps) else "",
                "health_status": HEALTH_STATUS,
                "governance_status": GOVERNANCE_STATUS,
                "promotion_status": PROMOTION_STATUS,
                "slippage_status": "ASSUMPTION_ONLY_10_BPS",
                "notes": (
                    "Published canonical replay already included legacy placeholder friction "
                    f"({LEGACY_COST_BPS:.0f} bps cost + {LEGACY_SLIPPAGE_BPS:.0f} bps slippage). "
                    "Raw return is reconstructed gross equity before placeholder friction. "
                    "Pool B remains WATCH and not ACTIVE."
                ),
            }
        ]
    )
    return summary


def write_report(
    summary: pd.DataFrame,
    trade_costs: pd.DataFrame,
    curves: pd.DataFrame,
    fee_validation: pd.DataFrame,
) -> None:
    row = summary.iloc[0]
    live_trades = len(trade_costs)
    buys = int((trade_costs["action"] == "BUY").sum())
    sells = int((trade_costs["action"] == "SELL").sum())
    final_cost_conf = "UNKNOWN"
    conf_row = fee_validation[fee_validation["check_name"] == "final_cost_estimate_confidence"]
    if not conf_row.empty:
        final_cost_conf = str(conf_row.iloc[0]["status"])

    lines = [
        "# Pool B Fee-Adjusted Canonical Replay",
        "",
        "Research/cost-reporting only. This script does not enable live trading, place orders, call broker/execution modules, mutate production JSON state, or modify live Pool A/Pool B logic.",
        "",
        "## Executive Verdict",
        f"- Variant: **{row['variant']}**",
        f"- Latest date: **{row['latest_date']}**",
        f"- Published canonical return: **{row['published_canonical_return_pct']:.2f}%**",
        f"- Reconstructed raw return before placeholder friction: **{row['raw_return_pct']:.2f}%**",
        f"- Verified-fee-adjusted return: **{row['verified_fee_adjusted_return_pct']:.2f}%**",
        f"- Verified-fee-plus-slippage-adjusted return: **{row['verified_fee_plus_slippage_adjusted_return_pct']:.2f}%**",
        f"- Raw max drawdown: **{row['raw_max_drawdown_pct']:.2f}%**",
        f"- Fee-adjusted max drawdown: **{row['fee_adjusted_max_drawdown_pct']:.2f}%**",
        f"- Fee-plus-slippage-adjusted max drawdown: **{row['fee_plus_slippage_adjusted_max_drawdown_pct']:.2f}%**",
        f"- Pool B governance stays: **{row['governance_status']}**",
        f"- Pool B health stays: **{row['health_status']}**",
        "",
        "## Cost Model Basis",
        f"- Verified fee confidence: **{final_cost_conf}**",
        f"- Verified broker fee cost: **INR {row['total_verified_fee_cost']:,.2f}**",
        f"- Assumption-only slippage cost: **INR {row['total_assumption_only_slippage_cost']:,.2f}**",
        f"- Total cost: **INR {row['total_cost']:,.2f}**",
        f"- Net turnover notional used for replay costing: **INR {row['net_turnover_notional']:,.2f}**",
        f"- Effective cost: **{row['total_cost_bps']:.2f} bps**",
        "",
        "## Replay Construction Notes",
        f"- Executed canonical trades used: **{live_trades}** ({buys} buys, {sells} sells).",
        f"- Published replay already embedded a legacy placeholder model of **{LEGACY_COST_BPS:.0f} bps cost** plus **{LEGACY_SLIPPAGE_BPS:.0f} bps slippage** per side.",
        "- This replay first reconstructs gross equity by adding that placeholder friction back.",
        "- Verified Zerodha delivery fees are then applied to the signal-close order notional.",
        "- Slippage is kept separate as **ASSUMPTION_ONLY** and layered afterward.",
        "- Pool B is **not** promoted to ACTIVE and this does **not** approve tiny paper.",
        "",
        "## Tail Snapshot",
        "",
        markdown_table(
            curves[
                [
                    "Date",
                    "published_total_equity",
                    "reconstructed_gross_equity",
                    "verified_fee_adjusted_equity",
                    "verified_fee_plus_slippage_adjusted_equity",
                ]
            ].tail(5)
        ),
        "",
        "> Research-only disclaimer: no live trading is enabled, no orders are placed, and no production JSON state is mutated.",
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = read_required_csv(TRADES_CSV)
    equity = read_required_csv(EQUITY_CSV)
    fee_config = load_fee_config()
    fee_validation = read_required_csv(FEE_VALIDATION_CSV)
    order_intent_estimate = read_required_csv(ORDER_INTENT_ESTIMATE_CSV)

    canonical_equity = equity[equity["exit_variant"] == CANONICAL_VARIANT].copy()
    if canonical_equity.empty:
        raise ValueError(f"No equity curve rows found for exit variant {CANONICAL_VARIANT}.")

    trade_costs = build_trade_costs(trades, fee_config)
    curves = build_equity_curves(canonical_equity, trade_costs)
    summary = build_summary(trade_costs, curves, fee_validation, order_intent_estimate)

    drawdowns = curves[
        [
            "Date",
            "published_drawdown_pct",
            "reconstructed_gross_drawdown_pct",
            "verified_fee_adjusted_drawdown_pct",
            "verified_fee_plus_slippage_adjusted_drawdown_pct",
        ]
    ].copy()

    trade_costs_out = trade_costs.copy()
    trade_costs_out["date"] = trade_costs_out["date"].dt.strftime("%Y-%m-%d")
    curves_out = curves.copy()
    curves_out["Date"] = curves_out["Date"].dt.strftime("%Y-%m-%d")
    drawdowns["Date"] = drawdowns["Date"].dt.strftime("%Y-%m-%d")

    summary.to_csv(SUMMARY_OUT, index=False)
    trade_costs_out.to_csv(TRADE_COSTS_OUT, index=False)
    curves_out.to_csv(EQUITY_OUT, index=False)
    drawdowns.to_csv(DRAWDOWN_OUT, index=False)
    write_report(summary, trade_costs_out, curves_out, fee_validation)

    print("=" * 72)
    print(" Pool B Fee-Adjusted Canonical Replay")
    print("=" * 72)
    print(summary.to_string(index=False))
    print("=" * 72)
    print(f"Outputs written to: {OUT_DIR}")


if __name__ == "__main__":
    main()
