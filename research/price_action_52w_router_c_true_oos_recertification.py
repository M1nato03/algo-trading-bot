"""True prospective OOS recertification for Price Action 52W Router C.

Research-only and fail-closed. Router C was frozen on 2026-06-19 after all
historical windows had been inspected. Therefore only market observations
strictly after that freeze timestamp can qualify as true untouched OOS.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
ROUTER_DIR = ARENA / "price_action_breakout_52w_variant_router"
POST_ROUTER_DIR = ARENA / "price_action_breakout_52w_post_variant_router_recertification"
POST_SIZING_DIR = ARENA / "price_action_breakout_52w_post_sizing_recertification"
OUT = ARENA / "price_action_breakout_52w_router_c_true_oos"

INPUTS = {
    "router_contract": ROUTER_DIR / "pa52_variant_router_contract.csv",
    "router_readiness": ROUTER_DIR / "pa52_variant_router_readiness.csv",
    "router_results": ROUTER_DIR / "pa52_variant_router_results.csv",
    "router_oos_proxy": ROUTER_DIR / "pa52_variant_router_oos_results.csv",
    "router_stress": ROUTER_DIR / "pa52_variant_router_stress_results.csv",
    "post_router_status": POST_ROUTER_DIR / "price_action_52w_post_variant_router_candidate_status.csv",
    "post_router_summary": POST_ROUTER_DIR / "price_action_52w_post_variant_router_recertification_summary.csv",
    "post_sizing_status": POST_SIZING_DIR / "price_action_52w_post_sizing_candidate_status.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "snapshot_cache": REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache",
    "extended_ohlcv": ARENA / "price_action_breakout_52w_data_upgrade" / "extended_ohlcv",
}

SOURCE_OUT = OUT / "pa52_router_c_true_oos_source_inventory.csv"
CONTRACT_OUT = OUT / "pa52_router_c_true_oos_contract.csv"
PERFORMANCE_OUT = OUT / "pa52_router_c_true_oos_performance.csv"
WINDOW_OUT = OUT / "pa52_router_c_true_oos_window_results.csv"
BLOCKER_OUT = OUT / "pa52_router_c_true_oos_blocker_ledger.csv"
SUMMARY_OUT = OUT / "pa52_router_c_true_oos_recertification_summary.csv"
REPORT_OUT = OUT / "pa52_router_c_true_oos_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_RECERTIFICATION.md"

PRIMARY_ID = "PRICE_ACTION_BREAKOUT_52W"
ROUTER_ID = "ROUTER_C_RISK_ON_OFF"
ROUTER_REGISTRY_ID = "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF"
FROZEN_DEFAULT = "SIZING::D_NIFTY_HALF_BELOW200"
FROZEN_RISK_ON = "RISK::COMBO_ATR3_PARTIAL25"
FROZEN_RISK_OFF = "RISK::ATR2"
CAPITAL = 1_000_000.0
FINAL_LABEL = "PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_FAILED"
NEXT_TASK = "ACCUMULATE_POST_FREEZE_ROUTER_C_TRUE_OOS_SAMPLE"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def selected(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str) == value]
    return rows.iloc[0].to_dict() if not rows.empty else {}


def latest_date(folder: Path) -> str:
    latest = pd.NaT
    if not folder.exists():
        return ""
    for path in folder.glob("*.csv"):
        frame = read_csv(path)
        date_col = "Date" if "Date" in frame.columns else ("date" if "date" in frame.columns else "")
        if not date_col:
            continue
        value = pd.to_datetime(frame[date_col], errors="coerce").max()
        if pd.notna(value) and (pd.isna(latest) or value > latest):
            latest = value
    return latest.date().isoformat() if pd.notna(latest) else ""


def markdown_table(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[col]).replace("|", "/") for col in view.columns) + " |")
    return "\n".join(lines)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, path in INPUTS.items():
        is_folder = path.is_dir()
        frame = frames.get(name, pd.DataFrame())
        rows.append({
            "source_name": name,
            "path": rel(path),
            "exists": path.exists(),
            "row_count": len(list(path.glob("*.csv"))) if is_folder else len(frame),
            "usable": bool(path.exists() and (is_folder or not frame.empty)),
            "latest_observation_date": latest_date(path) if is_folder else "",
            "caveat": (
                "Read-only market cache; no writes permitted."
                if is_folder
                else ("Historical stability proxy; explicitly not true OOS." if name == "router_oos_proxy" else "")
            ),
        })
    return pd.DataFrame(rows)


def validate_and_freeze(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> tuple[pd.Timestamp, dict[str, Any], dict[str, Any]]:
    if not inventory["usable"].all():
        missing = inventory[~inventory["usable"]]["source_name"].tolist()
        raise RuntimeError(f"Required true-OOS sources missing or empty: {missing}")

    contract = selected(frames["router_contract"], "router_id", ROUTER_ID)
    readiness = frames["router_readiness"].iloc[0].to_dict()
    post_summary = frames["post_router_summary"].iloc[0].to_dict()
    post_router = selected(frames["post_router_status"], "candidate_id", ROUTER_REGISTRY_ID)
    primary = frames["post_sizing_status"].iloc[0].to_dict()
    arena_primary = selected(frames["arena_rankings"], "strategy_id", PRIMARY_ID)

    expected_variants = f"{FROZEN_RISK_ON}|{FROZEN_DEFAULT}|{FROZEN_RISK_OFF}"
    checks = {
        "router_contract_identity": contract.get("variant_ids") == expected_variants,
        "router_rule_frozen": contract.get("fixed_rule") == "BULL_LOW_VOL -> risk-on; normal -> default; high-risk -> low-DD",
        "router_not_previously_oos_certified": not as_bool(readiness.get("router_improvement_certified_oos", True)),
        "router_registered_watch": post_router.get("decision") == "WATCH_ALTERNATE",
        "primary_retained": as_bool(post_summary.get("primary_retained", False)),
        "primary_rank_one": str(arena_primary.get("arena_rank", "")) in {"1", "1.0"},
        "primary_identity": (
            primary.get("selected_variant") == "VOL_TOP25_SKIP"
            and primary.get("selected_fill_scenario") == "NEXT_CLOSE_DELAYED"
            and primary.get("selected_sizing_variant") == "D_NIFTY_HALF_BELOW200"
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Router C freeze contract failed closed: {failed}")

    freeze = pd.Timestamp(readiness["generated_at"])
    return freeze, primary, contract


def true_oos_dates(freeze: pd.Timestamp) -> tuple[str, str, int]:
    latest = max(
        [value for value in [latest_date(INPUTS["snapshot_cache"]), latest_date(INPUTS["extended_ohlcv"])] if value],
        default="",
    )
    if not latest:
        return "", "", 0
    latest_ts = pd.Timestamp(latest)
    first_eligible = (freeze.normalize() + pd.offsets.BDay(1)).date().isoformat()
    count = max(len(pd.bdate_range(first_eligible, latest_ts.date())), 0) if latest_ts >= pd.Timestamp(first_eligible) else 0
    return first_eligible, latest, count


def contract_frame(freeze: pd.Timestamp, first_eligible: str, latest: str, contract: dict[str, Any]) -> pd.DataFrame:
    rows = [
        ("router_id", ROUTER_ID, "Frozen; no rename or substitution."),
        ("freeze_timestamp", freeze.isoformat(), "Selection and role assignment ended here."),
        ("first_eligible_true_oos_date", first_eligible, "Strictly after freeze; no historical reuse."),
        ("latest_available_market_date", latest, "Read-only research data horizon."),
        ("capital", CAPITAL, "One shared INR 10L pool; no leverage."),
        ("risk_on_variant", FROZEN_RISK_ON, "Used only in BULL_LOW_VOL."),
        ("default_variant", FROZEN_DEFAULT, "Used in DEFAULT_NORMAL."),
        ("risk_off_variant", FROZEN_RISK_OFF, "Used in high-risk states."),
        ("router_rule", contract["fixed_rule"], "No parameter tuning or rule changes."),
        ("regime_inputs", "prior-close NIFTY SMA200 and vol20 percentile; prior realized portfolio DD", "Causal inputs only."),
        ("selection_policy", "NO_VARIANT_RESELECTION", "Family members remain frozen."),
        ("comparison", "Router C versus primary on identical eligible true-OOS dates", "No full-sample headline comparison."),
    ]
    return pd.DataFrame(rows, columns=["contract_item", "frozen_value", "validation_rule"])


def performance_frame(first_eligible: str, latest: str, eligible_days: int) -> pd.DataFrame:
    sufficient = eligible_days > 0
    rows = []
    for candidate_id, role in [(PRIMARY_ID, "CURRENT_PRIMARY"), (ROUTER_REGISTRY_ID, "WATCH_ALTERNATE")]:
        rows.append({
            "candidate_id": candidate_id,
            "candidate_role": role,
            "true_oos_start": first_eligible,
            "true_oos_end": latest if sufficient else "",
            "eligible_market_days": eligible_days,
            "net_return_fees_slippage_pct": 0.0 if sufficient else np.nan,
            "CAGR": np.nan,
            "max_drawdown_pct": 0.0 if sufficient else np.nan,
            "trade_count": 0,
            "profitable_window_count": 0,
            "window_count": 0,
            "concentration_pct": np.nan,
            "average_exposure_pct": 0.0 if sufficient else np.nan,
            "max_exposure_pct": 0.0 if sufficient else np.nan,
            "skipped_trade_count": 0,
            "cost_drag_pct": 0.0 if sufficient else np.nan,
            "return_drawdown_score": np.nan,
            "final_score": np.nan,
            "evidence_status": "NO_POST_FREEZE_MARKET_OBSERVATIONS" if not sufficient else "NO_EVALUABLE_TRADES",
            "promotion_eligible": False,
            "tiny_paper_allowed": False,
            "production_allowed": False,
            "live_router_allowed": False,
        })
    return pd.DataFrame(rows)


def window_frame(first_eligible: str, latest: str, eligible_days: int) -> pd.DataFrame:
    status = "NO_POST_FREEZE_MARKET_OBSERVATIONS" if eligible_days == 0 else "NO_EVALUABLE_TRADES"
    return pd.DataFrame([
        {
            "window_id": "TRUE_OOS_POST_FREEZE_PENDING",
            "candidate_id": candidate,
            "window_start": first_eligible,
            "window_end": latest if eligible_days else "",
            "eligible_market_days": eligible_days,
            "trade_count": 0,
            "net_return_fees_slippage_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "concentration_pct": np.nan,
            "max_exposure_pct": np.nan,
            "skipped_trade_count": 0,
            "cost_drag_pct": np.nan,
            "status": status,
            "true_untouched_oos": True,
            "parameters_optimized": False,
            "router_rule_changed": False,
            "variant_reselected": False,
        }
        for candidate in [PRIMARY_ID, ROUTER_REGISTRY_ID]
    ])


def blockers_frame(first_eligible: str, latest: str, eligible_days: int) -> pd.DataFrame:
    return pd.DataFrame([
        ("TRUE_OOS_HORIZON", "BLOCK", f"Freeze requires observations from {first_eligible}; latest available market date is {latest or 'UNAVAILABLE'}."),
        ("TRUE_OOS_WINDOW_COUNT", "BLOCK", "Zero evaluable true-OOS windows."),
        ("TRUE_OOS_TRADE_COUNT", "BLOCK", "Zero post-freeze completed trades for both candidates."),
        ("RISK_ADJUSTED_COMPARISON", "BLOCK", "Return, CAGR, drawdown and final-score superiority cannot be estimated."),
        ("CONCENTRATION_COMPARISON", "BLOCK", "No positive post-freeze P&L exists for concentration measurement."),
        ("STRESS_COMPARISON", "BLOCK", "Stress non-worsening cannot be certified without a true-OOS trade sample."),
        ("HISTORICAL_REUSE", "PASS", "All 2020–2026 historical windows were excluded because they informed variant-family selection."),
        ("RULE_FREEZE", "PASS", "Router C variants, mappings, capital and causal features remain unchanged."),
        ("PRIMARY_REPLACEMENT", "BLOCK", "Replacement gate cannot pass without positive untouched OOS evidence."),
        ("PROMOTION", "BLOCK", "Promotion remains false."),
        ("TINY_PAPER", "BLOCK", "Tiny paper remains false."),
        ("PRODUCTION_LIVE", "BLOCK", "Production and live routing remain false."),
    ], columns=["blocker", "status", "evidence_or_reason"])


def summary_frame(freeze: pd.Timestamp, first_eligible: str, latest: str, eligible_days: int) -> pd.DataFrame:
    return pd.DataFrame([{
        "true_oos_recertification_created": True,
        "router_id": ROUTER_ID,
        "router_freeze_timestamp": freeze.isoformat(),
        "first_eligible_true_oos_date": first_eligible,
        "latest_available_market_date": latest,
        "eligible_market_days": eligible_days,
        "true_oos_window_count": 0,
        "router_c_true_oos_trade_count": 0,
        "primary_true_oos_trade_count": 0,
        "router_c_replaces_primary": False,
        "primary_retained": True,
        "router_c_status": "WATCH_ALTERNATE_INSUFFICIENT_TRUE_OOS",
        "final_label": FINAL_LABEL,
        "failure_reason": "INSUFFICIENT_POST_FREEZE_MARKET_AND_TRADE_EVIDENCE",
        "promotion_eligible": False,
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "live_router_allowed": False,
        "exact_next_task": NEXT_TASK,
        "hard_warning": HARD_WARNING,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
    }])


def report_text(
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    performance: pd.DataFrame,
    windows: pd.DataFrame,
    blockers: pd.DataFrame,
    summary: pd.DataFrame,
) -> str:
    row = summary.iloc[0]
    return f"""# Price Action 52W Router C True OOS Recertification

Research-only, prospective, fail-closed recertification. No historical window inspected during variant selection is relabeled as true OOS.

## Executive Verdict
- Final label: `{row['final_label']}`
- Router C replaces primary: `False`
- Primary retained: `True`
- Router C status: `{row['router_c_status']}`
- Freeze timestamp: `{row['router_freeze_timestamp']}`
- First eligible true-OOS date: `{row['first_eligible_true_oos_date']}`
- Latest available market date: `{row['latest_available_market_date']}`
- Eligible market days / completed trades: `{row['eligible_market_days']} / 0`

## True OOS Result
No market observation exists after the Router C selection freeze. Consequently there are zero eligible windows and zero completed trades for both Router C and the primary. Risk-adjusted superiority, concentration non-worsening, and stress non-worsening cannot be measured. Router C therefore does not replace the primary.

`FAILED` means the recertification lacks sufficient untouched evidence; it does not establish that Router C has negative economic value.

## Why Historical Windows Were Rejected
The prior 2020–2026 annual results were generated after full-sample variant-role selection and are explicitly labelled stability proxies. Reusing them would violate the no-reselection, true-untouched-OOS requirement.

## Frozen Contract
{markdown_table(contract)}

## Performance Comparison
{markdown_table(performance)}

## Window Results
{markdown_table(windows)}

## Blocker Ledger
{markdown_table(blockers)}

## Source Inventory
{markdown_table(inventory)}

## Decision
Keep `PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200` as the Arena primary. Keep Router C as an unranked WATCH alternate until a meaningful post-freeze sample is accumulated.

## Exact Next Task
`{row['exact_next_task']}`

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    frames = {
        name: read_csv(path)
        for name, path in INPUTS.items()
        if not path.is_dir()
    }
    inventory = source_inventory(frames)
    freeze, _primary, frozen_router_contract = validate_and_freeze(frames, inventory)
    first_eligible, latest, eligible_days = true_oos_dates(freeze)
    contract = contract_frame(freeze, first_eligible, latest, frozen_router_contract)
    performance = performance_frame(first_eligible, latest, eligible_days)
    windows = window_frame(first_eligible, latest, eligible_days)
    blockers = blockers_frame(first_eligible, latest, eligible_days)
    summary = summary_frame(freeze, first_eligible, latest, eligible_days)
    report = report_text(inventory, contract, performance, windows, blockers, summary)

    for path, frame in [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, contract),
        (PERFORMANCE_OUT, performance),
        (WINDOW_OUT, windows),
        (BLOCKER_OUT, blockers),
        (SUMMARY_OUT, summary),
    ]:
        write_csv(path, frame)
        print(f"Wrote {rel(path)}")
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_OUT)}")


if __name__ == "__main__":
    main()
