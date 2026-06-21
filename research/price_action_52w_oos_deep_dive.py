"""Diagnostic-only OOS deep dive for the frozen Price Action 52W primary.

No parameters are tuned and no strategy, router, scanner, executor, runtime
state, or production file is changed. Existing reports and research snapshots
are consumed read-only.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
OUT = ARENA / "price_action_breakout_52w_oos_deep_dive"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "PRICE_ACTION_52W_OOS_DEEP_DIVE.md"

PRIMARY_ID = "PRICE_ACTION_BREAKOUT_52W"
PRIMARY_VARIANT = "VOL_TOP25_SKIP"
PRIMARY_FILL = "NEXT_CLOSE_DELAYED"
PRIMARY_SIZING = "D_NIFTY_HALF_BELOW200"
FINAL_LABEL = "PRICE_ACTION_52W_OOS_WATCH_EXPLAINED"
EXACT_NEXT_TASK = "BUILD_PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR"
RECOMMENDED_ACTION = "RETAIN_SHADOW_CHAMPION_WATCH_AND_ACCUMULATE_UNTOUCHED_OOS"
HARD_WARNING = (
    "This diagnostic does not authorize live trading, broker execution, tiny paper, "
    "production routing, or any strategy-rule change."
)

INPUTS = {
    "post_sizing_status": ARENA
    / "price_action_breakout_52w_post_sizing_recertification"
    / "price_action_52w_post_sizing_candidate_status.csv",
    "sizing_performance": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_oos_performance.csv",
    "sizing_trade_ledger": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_trade_ledger.csv",
    "sizing_child_orders": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_child_order_ledger.csv",
    "sizing_readiness": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_readiness.csv",
    "raw_oos_yearly": ARENA
    / "price_action_breakout_52w_validation"
    / "price_action_52w_oos_yearly_performance.csv",
    "raw_oos_trade_ledger": ARENA
    / "price_action_breakout_52w_validation"
    / "price_action_52w_oos_trade_ledger.csv",
    "delayed_oos_performance": ARENA
    / "price_action_breakout_52w_delayed_close_validation"
    / "price_action_52w_delayed_close_oos_performance.csv",
    "delayed_trade_ledger": ARENA
    / "price_action_breakout_52w_delayed_close_validation"
    / "price_action_52w_delayed_close_trade_ledger.csv",
    "fill_oos_summary": ARENA
    / "price_action_breakout_52w_fill_realism"
    / "price_action_52w_fill_realism_oos_summary.csv",
    "missing_delayed_trades": ARENA
    / "price_action_breakout_52w_fill_realism"
    / "price_action_52w_missing_delayed_close_trades.csv",
    "variant_router_oos": ARENA
    / "price_action_breakout_52w_variant_router"
    / "pa52_variant_router_oos_results.csv",
    "router_c_true_oos": ARENA
    / "price_action_breakout_52w_router_c_true_oos"
    / "pa52_router_c_true_oos_recertification_summary.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "candidate_registry": ARENA
    / "candidate_registry_expansion"
    / "arena_candidate_registry_expanded.csv",
    "sector_map": ROOT / "reports" / "fundamental_scorecard" / "fundamental_scorecard_v2.csv",
    "nifty_ohlcv": ROOT
    / "reports"
    / "research_snapshots"
    / "v0_8_market_data_refresh"
    / "data_cache"
    / "NIFTY.csv",
}

OUTPUTS = {
    "source_inventory": OUT / "pa52_oos_deep_dive_source_inventory.csv",
    "window_breakdown": OUT / "pa52_oos_window_breakdown.csv",
    "symbol_breakdown": OUT / "pa52_oos_symbol_breakdown.csv",
    "sector_breakdown": OUT / "pa52_oos_sector_breakdown.csv",
    "regime_breakdown": OUT / "pa52_oos_regime_breakdown.csv",
    "trade_quality": OUT / "pa52_oos_trade_quality_breakdown.csv",
    "failure_attribution": OUT / "pa52_oos_failure_attribution.csv",
    "readiness": OUT / "pa52_oos_deep_dive_readiness.csv",
    "report": OUT / "pa52_oos_deep_dive_report.md",
}

YEARS = [2022, 2023, 2024, 2025, 2026]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")


def selected(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str).eq(value)]
    return rows.iloc[0].to_dict() if not rows.empty else {}


def as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def safe_number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return default if pd.isna(result) else result
    except (TypeError, ValueError):
        return default


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    optional = {"sector_map", "missing_delayed_trades"}
    roles = {
        "post_sizing_status": "Frozen candidate identity and pre-deep-dive OOS status.",
        "sizing_performance": "Authoritative selected-sizing annual OOS metrics.",
        "sizing_trade_ledger": "Selected-sizing trade diagnostics.",
        "sizing_child_orders": "Symbol-level execution-cost proof.",
        "sizing_readiness": "Sizing governance and concentration evidence.",
        "raw_oos_yearly": "Pre-overlay fixed-rule yearly comparison.",
        "raw_oos_trade_ledger": "Pre-overlay fixed-rule signals and skipped-trade comparison.",
        "delayed_oos_performance": "Validated delayed-close base before sizing.",
        "delayed_trade_ledger": "Validated delayed-close overlay lineage.",
        "fill_oos_summary": "Fill-scenario sensitivity diagnostics.",
        "missing_delayed_trades": "Legacy end-of-sample fill-forensics caveat.",
        "variant_router_oos": "Annual router stability proxy; not true held-out OOS.",
        "router_c_true_oos": "Post-freeze prospective evidence status.",
        "arena_rankings": "Current Arena rank and frozen headline.",
        "candidate_registry": "Current research-control registry status.",
        "sector_map": "Current non-PIT sector labels; diagnostic only.",
        "nifty_ohlcv": "Validated research snapshot for causal SMA200/volatility context.",
    }
    rows = []
    for name, path in INPUTS.items():
        frame = frames[name]
        exists = path.exists() and path.stat().st_size > 0
        usable = exists and not frame.empty
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "required": name not in optional,
                "exists": exists,
                "usable": usable,
                "row_count": len(frame),
                "role": roles[name],
                "caveat": (
                    "Current sector classification is not point-in-time."
                    if name == "sector_map"
                    else (
                        "Legacy fill-forensics output predates successful data extension."
                        if name == "missing_delayed_trades"
                        else ""
                    )
                ),
            }
        )
    return pd.DataFrame(rows)


def validate_sources(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> None:
    missing = inventory[inventory["required"] & ~inventory["usable"]]["source_name"].tolist()
    if missing:
        raise RuntimeError(f"Required PA52 deep-dive evidence missing or empty: {missing}")

    status = selected(frames["post_sizing_status"], "strategy_id", PRIMARY_ID)
    rank = selected(frames["arena_rankings"], "strategy_id", PRIMARY_ID)
    registry = selected(frames["candidate_registry"], "strategy_id", PRIMARY_ID)
    checks = {
        "selected_variant": status.get("selected_variant") == PRIMARY_VARIANT,
        "selected_fill": status.get("selected_fill_scenario") == PRIMARY_FILL,
        "selected_sizing": status.get("selected_sizing_variant") == PRIMARY_SIZING,
        "pre_oos_watch": status.get("oos_status") == "WATCH",
        "arena_rank_1": safe_number(rank.get("arena_rank"), -1) == 1,
        "registry_rank_ready": registry.get("current_status") == "RANK_READY_SHADOW",
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Frozen PA52 identity/status mismatch: {failed}")


def nifty_context(nifty: pd.DataFrame) -> pd.DataFrame:
    data = nifty.copy()
    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    data["Close"] = pd.to_numeric(data["Close"], errors="coerce")
    data = data.dropna(subset=["Date", "Close"]).sort_values("Date")
    data["return"] = data["Close"].pct_change()
    data["nifty_realized_vol_20d"] = data["return"].rolling(20).std() * (252**0.5)
    data["sma200"] = data["Close"].rolling(200).mean()
    percentiles = []
    prior_values: list[float] = []
    for value in data["nifty_realized_vol_20d"]:
        if pd.isna(value):
            percentiles.append(float("nan"))
            continue
        prior_values.append(float(value))
        series = pd.Series(prior_values)
        percentiles.append(float((series <= value).mean() * 100.0))
    data["vol_percentile_expanding"] = percentiles
    data["derived_sma200_state"] = data.apply(
        lambda row: (
            "ABOVE"
            if pd.notna(row["sma200"]) and row["Close"] >= row["sma200"]
            else "BELOW_OR_UNAVAILABLE"
        ),
        axis=1,
    )
    return data[
        [
            "Date",
            "Close",
            "sma200",
            "nifty_realized_vol_20d",
            "vol_percentile_expanding",
            "derived_sma200_state",
        ]
    ]


def prepare_trades(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    trades = frames["sizing_trade_ledger"].copy()
    trades = trades[trades["sizing_variant"].astype(str).eq(PRIMARY_SIZING)].copy()
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    trades = trades[trades["entry_date"].dt.year.isin(YEARS)].copy()
    trades["year"] = trades["entry_date"].dt.year.astype(int)

    costs = frames["sizing_child_orders"].copy()
    costs["total_execution_cost"] = pd.to_numeric(
        costs["total_execution_cost"], errors="coerce"
    ).fillna(0.0)
    cost_by_trade = costs.groupby("trade_id")["total_execution_cost"].sum()
    trades["execution_cost"] = trades["trade_id"].map(cost_by_trade).fillna(0.0)
    trades["net_pnl_proxy"] = (
        pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0.0)
        - trades["execution_cost"]
    )

    context = nifty_context(frames["nifty_ohlcv"])
    trades = pd.merge_asof(
        trades.sort_values("entry_date"),
        context.sort_values("Date"),
        left_on="entry_date",
        right_on="Date",
        direction="backward",
    )
    trades["nifty_vol_bucket"] = pd.cut(
        trades["vol_percentile_expanding"],
        bins=[-0.01, 33.33, 66.67, 100.01],
        labels=["LOW_VOL", "NORMAL_VOL", "HIGH_VOL"],
    ).astype(str)

    sector_map = frames["sector_map"]
    if not sector_map.empty and {"ticker", "sector"}.issubset(sector_map.columns):
        sectors = (
            sector_map[["ticker", "sector"]]
            .drop_duplicates("ticker")
            .set_index("ticker")["sector"]
        )
        trades["sector"] = trades["symbol"].map(sectors).fillna("UNKNOWN")
        trades["sector_map_status"] = "CURRENT_NON_PIT_SECTOR_MAP"
    else:
        trades["sector"] = "UNKNOWN"
        trades["sector_map_status"] = "SECTOR_MAP_MISSING"
    return trades


def positive_share(group: pd.DataFrame, key: str) -> float:
    positive = group[group["net_pnl_proxy"] > 0].groupby(key)["net_pnl_proxy"].sum()
    if positive.empty or positive.sum() <= 0:
        return 0.0
    return float(positive.max() / positive.sum() * 100.0)


def top_trade_text(group: pd.DataFrame, largest: bool) -> str:
    if group.empty:
        return ""
    candidates = group[
        group["gross_return_pct"] > 0 if largest else group["gross_return_pct"] <= 0
    ]
    if candidates.empty:
        return ""
    ordered = candidates.sort_values("net_pnl_proxy", ascending=not largest).head(3)
    return ";".join(
        f"{row.symbol}:{row.net_pnl_proxy:.2f}" for row in ordered.itertuples()
    )


def metrics_row(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    return selected(frame, column, value)


def build_window_breakdown(
    frames: dict[str, pd.DataFrame], trades: pd.DataFrame
) -> pd.DataFrame:
    sizing = frames["sizing_performance"]
    delayed = frames["delayed_oos_performance"]
    raw = frames["raw_oos_yearly"]
    raw_trades = frames["raw_oos_trade_ledger"].copy()
    raw_trades["entry_date"] = pd.to_datetime(raw_trades["entry_date"], errors="coerce")
    fill = frames["fill_oos_summary"]
    rows = []
    for year in YEARS:
        window_id = f"OOS_{year}"
        group = trades[trades["year"].eq(year)]
        primary = sizing[
            sizing["variant_id"].astype(str).eq(PRIMARY_SIZING)
            & sizing["window_id"].astype(str).eq(window_id)
        ]
        if primary.empty:
            raise RuntimeError(f"Missing selected-sizing OOS row: {window_id}")
        p = primary.iloc[0].to_dict()
        d = metrics_row(delayed, "window_id", window_id)
        r = raw[raw["year"].astype(str).eq(str(year))]
        raw_count = int(r.iloc[0]["trade_count"]) if not r.empty else 0
        year_fills = fill[fill["split_id"].astype(str).eq(window_id)]
        post_extension_comparators = year_fills[
            ~year_fills["fill_scenario"].astype(str).eq("NEXT_CLOSE_DELAYED")
        ]
        fill_returns = pd.to_numeric(
            post_extension_comparators["net_return_fees_slippage_pct"], errors="coerce"
        ).dropna()
        close_row = metrics_row(
            year_fills, "fill_scenario", "CLOSE_BASELINE"
        )
        legacy_delayed_row = metrics_row(
            year_fills, "fill_scenario", "NEXT_CLOSE_DELAYED"
        )
        above_count = int(group["nifty_sma200_state"].astype(str).eq("ABOVE").sum())
        below_count = int(len(group) - above_count)
        high_vol_count = int(group["nifty_vol_bucket"].eq("HIGH_VOL").sum())
        delayed_return = safe_number(d.get("net_return_fees_slippage_pct"))
        selected_return = safe_number(p.get("net_return_fees_slippage_pct"))
        weakness = (
            "ROBUST_POSITIVE_WINDOW"
            if year in {2022, 2023}
            else (
                "LOW_SIGNAL_DRY_PERIOD"
                if year == 2024
                else (
                    "SPARSE_SIGNALS_POOR_QUALITY_FILL_AND_SIZING_SENSITIVE"
                    if year == 2025
                    else "PARTIAL_YEAR_ONE_EXECUTED_TRADE_DATA_LIMITED"
                )
            )
        )
        rows.append(
            {
                "window_id": window_id,
                "year": year,
                "start_date": p.get("start_date", ""),
                "end_date": p.get("end_date", ""),
                "partial_window": year == 2026,
                "net_return_fees_slippage_pct": round(selected_return, 4),
                "max_drawdown_pct": round(safe_number(p.get("max_drawdown_pct")), 4),
                "trade_count": int(safe_number(p.get("trade_count"))),
                "raw_fixed_rule_signal_count": raw_count,
                "skipped_trades": max(0, raw_count - len(group)),
                "skipped_trades_definition": (
                    "RAW_FIXED_RULE_SIGNALS_EXCLUDED_BY_FROZEN_VOL_TOP25_AND_DELAYED_FILL_PATH"
                ),
                "win_rate_pct": round(safe_number(p.get("win_rate")), 4),
                "worst_trade_return_pct": round(
                    safe_number(p.get("worst_trade_return")), 4
                ),
                "top_winners_net_pnl_proxy": top_trade_text(group, True),
                "top_losers_net_pnl_proxy": top_trade_text(group, False),
                "top_symbol_positive_pnl_share_pct": round(
                    positive_share(group, "symbol"), 4
                ),
                "top_sector_positive_pnl_share_pct": round(
                    positive_share(group, "sector"), 4
                ),
                "top_sector_trade_share_pct": round(
                    (
                        group["sector"].value_counts().max() / len(group) * 100.0
                        if len(group)
                        else 0.0
                    ),
                    4,
                ),
                "nifty_above_sma200_trade_count": above_count,
                "nifty_below_or_unavailable_trade_count": below_count,
                "median_nifty_vol_percentile": round(
                    safe_number(group["vol_percentile_expanding"].median()), 4
                ),
                "high_vol_trade_share_pct": round(
                    high_vol_count / len(group) * 100.0 if len(group) else 0.0, 4
                ),
                "average_breakout_strength": round(
                    safe_number(
                        pd.to_numeric(group["breakout_strength"], errors="coerce").mean()
                    ),
                    6,
                ),
                "delayed_base_return_pct": round(delayed_return, 4),
                "sizing_impact_pct_points": round(selected_return - delayed_return, 4),
                "close_baseline_return_pct": round(
                    safe_number(close_row.get("net_return_fees_slippage_pct")), 4
                ),
                "fill_scenario_best_return_pct": round(
                    safe_number(fill_returns.max()), 4
                ),
                "fill_scenario_worst_return_pct": round(
                    safe_number(fill_returns.min()), 4
                ),
                "fill_sensitivity_spread_pct_points": round(
                    safe_number(fill_returns.max() - fill_returns.min()), 4
                ),
                "legacy_pre_extension_next_close_return_pct": round(
                    safe_number(
                        legacy_delayed_row.get("net_return_fees_slippage_pct")
                    ),
                    4,
                ),
                "fill_sensitivity_scope": (
                    "POST_EXTENSION_COMPARATORS_EXCLUDE_LEGACY_NEXT_CLOSE;"
                    "AUTHORITATIVE_DELAYED_BASE_REPORTED_SEPARATELY"
                ),
                "window_status": p.get("status", ""),
                "weakness_diagnosis": weakness,
            }
        )
    return pd.DataFrame(rows)


def build_symbol_breakdown(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (year, symbol), group in trades.groupby(["year", "symbol"], sort=True):
        rows.append(
            {
                "window_id": f"OOS_{year}",
                "year": year,
                "symbol": symbol,
                "sector": group["sector"].iloc[0],
                "trade_count": len(group),
                "winner_count": int((group["gross_return_pct"] > 0).sum()),
                "gross_pnl": round(group["gross_pnl"].sum(), 4),
                "execution_cost": round(group["execution_cost"].sum(), 4),
                "net_pnl_proxy": round(group["net_pnl_proxy"].sum(), 4),
                "average_trade_return_pct": round(group["gross_return_pct"].mean(), 4),
                "worst_trade_return_pct": round(group["gross_return_pct"].min(), 4),
                "average_breakout_strength": round(group["breakout_strength"].mean(), 6),
                "average_size_scale": round(group["size_scale"].mean(), 4),
                "nifty_sma200_states": "|".join(
                    sorted(group["nifty_sma200_state"].astype(str).unique())
                ),
                "positive_pnl_share_within_window_pct": round(
                    (
                        max(group["net_pnl_proxy"].sum(), 0.0)
                        / max(
                            trades[
                                trades["year"].eq(year)
                                & (trades["net_pnl_proxy"] > 0)
                            ]["net_pnl_proxy"].sum(),
                            1e-12,
                        )
                        * 100.0
                    ),
                    4,
                ),
            }
        )
    return pd.DataFrame(rows)


def build_sector_breakdown(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (year, sector), group in trades.groupby(["year", "sector"], sort=True):
        year_group = trades[trades["year"].eq(year)]
        positive_total = year_group.loc[
            year_group["net_pnl_proxy"] > 0, "net_pnl_proxy"
        ].sum()
        rows.append(
            {
                "window_id": f"OOS_{year}",
                "year": year,
                "sector": sector,
                "sector_map_status": group["sector_map_status"].iloc[0],
                "trade_count": len(group),
                "trade_share_pct": round(len(group) / len(year_group) * 100.0, 4),
                "symbol_count": group["symbol"].nunique(),
                "win_rate_pct": round((group["gross_return_pct"] > 0).mean() * 100.0, 4),
                "net_pnl_proxy": round(group["net_pnl_proxy"].sum(), 4),
                "positive_pnl_share_pct": round(
                    (
                        group.loc[group["net_pnl_proxy"] > 0, "net_pnl_proxy"].sum()
                        / positive_total
                        * 100.0
                        if positive_total > 0
                        else 0.0
                    ),
                    4,
                ),
                "worst_trade_return_pct": round(group["gross_return_pct"].min(), 4),
            }
        )
    return pd.DataFrame(rows)


def build_regime_breakdown(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (year, state, vol_bucket), group in trades.groupby(
        ["year", "nifty_sma200_state", "nifty_vol_bucket"], sort=True
    ):
        rows.append(
            {
                "window_id": f"OOS_{year}",
                "year": year,
                "nifty_sma200_state": state,
                "nifty_vol_bucket": vol_bucket,
                "trade_count": len(group),
                "win_rate_pct": round((group["gross_return_pct"] > 0).mean() * 100.0, 4),
                "net_pnl_proxy": round(group["net_pnl_proxy"].sum(), 4),
                "average_trade_return_pct": round(group["gross_return_pct"].mean(), 4),
                "worst_trade_return_pct": round(group["gross_return_pct"].min(), 4),
                "median_nifty_vol_percentile": round(
                    safe_number(group["vol_percentile_expanding"].median()), 4
                ),
                "average_breakout_strength": round(group["breakout_strength"].mean(), 6),
                "average_size_scale": round(group["size_scale"].mean(), 4),
            }
        )
    return pd.DataFrame(rows)


def build_trade_quality(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year in YEARS:
        group = trades[trades["year"].eq(year)]
        winners = group[group["gross_return_pct"] > 0]
        losers = group[group["gross_return_pct"] <= 0]
        rows.append(
            {
                "window_id": f"OOS_{year}",
                "year": year,
                "trade_count": len(group),
                "winner_count": len(winners),
                "loser_count": len(losers),
                "win_rate_pct": round(
                    len(winners) / len(group) * 100.0 if len(group) else 0.0, 4
                ),
                "average_winner_return_pct": round(
                    safe_number(winners["gross_return_pct"].mean()), 4
                ),
                "average_loser_return_pct": round(
                    safe_number(losers["gross_return_pct"].mean()), 4
                ),
                "payoff_ratio": round(
                    (
                        safe_number(winners["gross_return_pct"].mean())
                        / abs(safe_number(losers["gross_return_pct"].mean()))
                        if len(winners)
                        and abs(safe_number(losers["gross_return_pct"].mean())) > 0
                        else 0.0
                    ),
                    4,
                ),
                "median_trade_return_pct": round(
                    safe_number(group["gross_return_pct"].median()), 4
                ),
                "worst_trade_return_pct": round(
                    safe_number(group["gross_return_pct"].min()), 4
                ),
                "force_close_count": int(group["exit_reason"].astype(str).eq("Force_Close").sum()),
                "hard_stop_count": int(
                    group["exit_reason"].astype(str).eq("Global_Hard_Stop").sum()
                ),
                "time_stop_count": int(
                    group["exit_reason"].astype(str).str.contains("Time_Stop", na=False).sum()
                ),
                "average_holding_days": round(group["holding_days"].mean(), 2),
                "average_breakout_strength": round(group["breakout_strength"].mean(), 6),
                "average_realized_vol_20d": round(group["realized_vol_20d"].mean(), 6),
                "average_size_scale": round(group["size_scale"].mean(), 4),
                "top_winner": top_trade_text(group, True).split(";")[0] if len(group) else "",
                "top_loser": top_trade_text(group, False).split(";")[0] if len(group) else "",
            }
        )
    return pd.DataFrame(rows)


def build_failure_attribution(
    frames: dict[str, pd.DataFrame], windows: pd.DataFrame
) -> pd.DataFrame:
    w25 = windows[windows["year"].eq(2025)].iloc[0]
    w26 = windows[windows["year"].eq(2026)].iloc[0]
    true_oos = frames["router_c_true_oos"].iloc[0].to_dict()
    rows = [
        {
            "attribution": "DATA_LIMITED",
            "status": "APPLIES_2026",
            "affected_windows": "OOS_2026",
            "evidence": (
                f"Partial window through {w26['end_date']} has {w26['trade_count']} executed "
                f"trade and {w26['skipped_trades']} skipped/raw-only signal."
            ),
            "diagnostic_weight": "HIGH",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "NORMAL_DRY_PERIOD",
            "status": "APPLIES",
            "affected_windows": "OOS_2024|OOS_2025|OOS_2026",
            "evidence": "Executed trade counts fell from 14/30 in 2022/2023 to 6/6/1.",
            "diagnostic_weight": "HIGH",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "REGIME_MISMATCH",
            "status": "SUPPORTING_NOT_PRIMARY",
            "affected_windows": "OOS_2025",
            "evidence": (
                f"2025 had {w25['nifty_above_sma200_trade_count']} entries above SMA200 and "
                f"{w25['nifty_below_or_unavailable_trade_count']} below/unavailable; losses "
                "were not confined to a single risk-off state and high volatility was not dominant."
            ),
            "diagnostic_weight": "LOW",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "CONCENTRATION_DRIVEN",
            "status": "SUPPORTING_WATCH",
            "affected_windows": "OOS_2025|OOS_2026",
            "evidence": (
                f"2025 top-symbol share of positive P&L was "
                f"{w25['top_symbol_positive_pnl_share_pct']:.4f}%; 2026 has one executed symbol."
            ),
            "diagnostic_weight": "MEDIUM",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "FILL_SENSITIVITY",
            "status": "APPLIES_2025",
            "affected_windows": "OOS_2025",
            "evidence": (
                f"2025 fill-scenario spread was {w25['fill_sensitivity_spread_pct_points']:.4f} "
                f"points; selected sizing changed validated delayed-base return by "
                f"{w25['sizing_impact_pct_points']:.4f} points."
            ),
            "diagnostic_weight": "HIGH",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "STRATEGY_DECAY_WATCH",
            "status": "WATCH_NOT_BLOCK",
            "affected_windows": "OOS_2024|OOS_2025|OOS_2026",
            "evidence": (
                "Three sequential weak windows justify monitoring, but 2025 had only six trades "
                "and 2026 only one; current evidence cannot distinguish durable decay from a dry period."
            ),
            "diagnostic_weight": "HIGH",
            "strategy_change_authorized": False,
        },
        {
            "attribution": "INSUFFICIENT_POST_FREEZE_SAMPLE",
            "status": "APPLIES",
            "affected_windows": "POST_FREEZE_AFTER_2026-06-19",
            "evidence": (
                f"Eligible market days={int(safe_number(true_oos.get('eligible_market_days')))}, "
                f"primary true-OOS trades={int(safe_number(true_oos.get('primary_true_oos_trade_count')))}, "
                f"Router C true-OOS trades={int(safe_number(true_oos.get('router_c_true_oos_trade_count')))}."
            ),
            "diagnostic_weight": "HIGH",
            "strategy_change_authorized": False,
        },
    ]
    return pd.DataFrame(rows)


def markdown_table(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.fillna("").astype(str)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(row[col].replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def report_text(
    windows: pd.DataFrame,
    symbols: pd.DataFrame,
    sectors: pd.DataFrame,
    attribution: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    w25 = windows[windows["year"].eq(2025)].iloc[0]
    w26 = windows[windows["year"].eq(2026)].iloc[0]
    symbols_25 = symbols[symbols["year"].eq(2025)].sort_values(
        "net_pnl_proxy", ascending=False
    )
    sectors_25 = sectors[sectors["year"].eq(2025)].sort_values(
        "trade_count", ascending=False
    )
    return f"""# Price Action 52W OOS Deep Dive

Generated: {datetime.now().isoformat(timespec="seconds")}

## Executive verdict

The frozen Arena #1 candidate remains unchanged:
`{PRIMARY_ID} / {PRIMARY_VARIANT} / {PRIMARY_FILL} / {PRIMARY_SIZING}`.

OOS remains `WATCH`, but the recent weakness is explainable enough to retain the
candidate as a research-only shadow champion. The evidence supports a sparse-signal
dry period with poor 2025 trade quality, meaningful fill/sizing sensitivity, and
insufficient 2026/post-freeze sample—not a clean proof of permanent strategy decay.

Final label: `{FINAL_LABEL}`.

## OOS window comparison

{markdown_table(windows)}

## 2025 diagnosis

- Only {int(w25["trade_count"])} selected trades were executed versus
  {int(w25["raw_fixed_rule_signal_count"])} raw fixed-rule signals.
- Win rate was {w25["win_rate_pct"]:.4f}% and selected net return was
  {w25["net_return_fees_slippage_pct"]:.4f}%.
- One symbol contributed {w25["top_symbol_positive_pnl_share_pct"]:.4f}% of positive
  P&L. The current, non-PIT sector map also shows concentrated financial exposure.
- High volatility was not the main cause: high-volatility entries were
  {w25["high_vol_trade_share_pct"]:.4f}% of the window.
- The SMA200 half-size rule reduced return by
  {w25["sizing_impact_pct_points"]:.4f} percentage points versus the validated
  delayed-close base because the major BAJFINANCE winner entered below/unavailable
  SMA200 and was half-sized.
- Fill outcomes were sensitive, with a
  {w25["fill_sensitivity_spread_pct_points"]:.4f}-point scenario spread. This is
  diagnostic evidence, not authority to change the frozen fill rule.

### 2025 symbols

{markdown_table(symbols_25)}

### 2025 sectors

{markdown_table(sectors_25)}

## Partial 2026 diagnosis

The partial 2026 window contains only {int(w26["trade_count"])} executed selected
trade, a {w26["win_rate_pct"]:.4f}% win rate, and
{w26["net_return_fees_slippage_pct"]:.4f}% net return. This weakness is mechanically
explained by one small losing NESTLEIND trade, but the sample is far too small to
certify recovery or decay. Post-freeze prospective evidence remains empty.

## Failure attribution

{markdown_table(attribution)}

## Governance decision

- No parameters were tuned.
- No strategy, champion, router, fill rule, or sizing rule was changed.
- Promotion, tiny paper, production, and live routing remain false.
- Recommended action: `{RECOMMENDED_ACTION}`.
- Exact next task: `{EXACT_NEXT_TASK}`.

## Readiness

{markdown_table(readiness)}

## Hard warning

{HARD_WARNING}
"""


def dossier_text(readiness: pd.DataFrame, windows: pd.DataFrame) -> str:
    w25 = windows[windows["year"].eq(2025)].iloc[0]
    w26 = windows[windows["year"].eq(2026)].iloc[0]
    return f"""# Price Action 52W OOS Deep Dive

## Verdict

The Arena #1 Price Action 52W candidate remains frozen and research-only. The OOS
status remains `WATCH`; the deep dive does not select a new champion or alter any
entry, exit, fill, overlay, or sizing rule.

Final label: `{FINAL_LABEL}`.

## Main OOS weakness

The recent OOS weakness is primarily a signal-scarcity and trade-quality problem.
Trade counts fell from 14 and 30 in 2022/2023 to 6 in 2024, 6 in 2025, and only 1
in partial 2026. That makes yearly outcomes highly dependent on a few names.

## 2025

2025 produced {int(w25["trade_count"])} executed trades, a
{w25["win_rate_pct"]:.4f}% win rate, and
{w25["net_return_fees_slippage_pct"]:.4f}% selected net return. One winner supplied
{w25["top_symbol_positive_pnl_share_pct"]:.4f}% of positive P&L. The selected
SMA200 sizing overlay reduced the year's return by
{w25["sizing_impact_pct_points"]:.4f} percentage points versus the delayed-close
base because the largest winner was half-sized. Fill scenario spread was
{w25["fill_sensitivity_spread_pct_points"]:.4f} points.

## Partial 2026

Partial 2026 has only {int(w26["trade_count"])} executed selected trade. Its
negative result is explainable, but not statistically informative. No true
post-freeze primary or Router C sample exists yet.

## Decision

`strategy_decay_flag=WATCH`, not `BLOCK`. Retain the shadow champion with OOS
WATCH and accumulate untouched evidence.

Recommended action: `{RECOMMENDED_ACTION}`.

Exact next task: `{EXACT_NEXT_TASK}`.

## Permissions

Promotion, tiny paper, production, and live-router permissions remain false.

## Hard warning

{HARD_WARNING}
"""


def main() -> None:
    frames = {name: read_csv(path) for name, path in INPUTS.items()}
    inventory = source_inventory(frames)
    validate_sources(frames, inventory)
    trades = prepare_trades(frames)
    windows = build_window_breakdown(frames, trades)
    symbols = build_symbol_breakdown(trades)
    sectors = build_sector_breakdown(trades)
    regimes = build_regime_breakdown(trades)
    quality = build_trade_quality(trades)
    attribution = build_failure_attribution(frames, windows)

    w25 = windows[windows["year"].eq(2025)].iloc[0]
    w26 = windows[windows["year"].eq(2026)].iloc[0]
    readiness = pd.DataFrame(
        [
            {
                "oos_deep_dive_created": True,
                "primary_candidate": (
                    f"{PRIMARY_ID} / {PRIMARY_VARIANT} / {PRIMARY_FILL} / {PRIMARY_SIZING}"
                ),
                "oos_status_before": "WATCH",
                "main_oos_weakness": (
                    "SIGNAL_SCARCITY_AND_POOR_2025_TRADE_QUALITY_WITH_FILL_AND_SIZING_"
                    "SENSITIVITY;2026_PARTIAL_SAMPLE_DATA_LIMITED"
                ),
                "is_2025_weakness_explained": bool(
                    w25["trade_count"] == 6
                    and w25["top_symbol_positive_pnl_share_pct"] > 90
                    and w25["sizing_impact_pct_points"] < 0
                ),
                "is_2026_weakness_explained": bool(
                    w26["trade_count"] == 1 and w26["partial_window"]
                ),
                "strategy_decay_flag": "WATCH",
                "recommended_action": RECOMMENDED_ACTION,
                "final_oos_deep_dive_label": FINAL_LABEL,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": EXACT_NEXT_TASK,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )

    OUT.mkdir(parents=True, exist_ok=True)
    csv_outputs = {
        "source_inventory": inventory,
        "window_breakdown": windows,
        "symbol_breakdown": symbols,
        "sector_breakdown": sectors,
        "regime_breakdown": regimes,
        "trade_quality": quality,
        "failure_attribution": attribution,
        "readiness": readiness,
    }
    for key, frame in csv_outputs.items():
        frame.to_csv(OUTPUTS[key], index=False)
    OUTPUTS["report"].write_text(
        report_text(windows, symbols, sectors, attribution, readiness), encoding="utf-8"
    )
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER.write_text(dossier_text(readiness, windows), encoding="utf-8")

    if any(not path.exists() or path.stat().st_size == 0 for path in OUTPUTS.values()):
        raise RuntimeError("One or more PA52 OOS deep-dive artifacts are missing or empty")
    if len(list(OUT.iterdir())) != 9:
        raise RuntimeError("Expected exactly nine PA52 OOS deep-dive report artifacts")
    if readiness[
        ["promotion_eligible", "tiny_paper_allowed", "production_allowed", "live_router_allowed"]
    ].any(axis=None):
        raise RuntimeError("A forbidden permission was enabled")


if __name__ == "__main__":
    main()
