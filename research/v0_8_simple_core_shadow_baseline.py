"""Formal V0.8 Simple Core shadow baseline runner.

Shadow baseline only. This script reads current research/runtime context and
writes separate shadow artifacts. It does not call broker/execution_router,
does not run paper_trader.py, and does not mutate paper_trades.json,
master_regime.json, Pool A/Pool B execution logic, or approved_universe.json.
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from pool_a_trade_sheet_safety import diagnostic_block_reason, trade_sheet_allows_shadow


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "v0_8_simple_core_shadow"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_SIMPLE_CORE_SHADOW_BASELINE.md"
STATE_PATH = ROOT / "v0_8_simple_core_shadow_state.json"

PAPER_TRADES = ROOT / "paper_trades.json"
MASTER_REGIME = ROOT / "master_regime.json"
SCANNER_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
HMM_CURRENT_POSTURE = REPORTS / "hmm_regime" / "hmm_current_posture.csv"
HMM_RECOVERY_READINESS = REPORTS / "hmm_regime" / "hmm_recovery_state_readiness.csv"
HMM_TRAIN_EXPANDING_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
POOL_A_SHADOW_MONITOR_DECISION = REPORTS / "pool_a_activation" / "pool_a_shadow_daily_monitor_decision.json"
GOLD_REPAIRED = REPORTS / "full_system_replay" / "gold_benchmark_cache_repaired.csv"
GOLD_ORIGINAL = REPORTS / "full_system_replay" / "gold_benchmark_cache.csv"
BHARAT_BOND = REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv"
NIFTY = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"

LEDGER_OUT = OUT_DIR / "v0_8_simple_core_shadow_ledger.csv"
POSITIONS_OUT = OUT_DIR / "v0_8_simple_core_shadow_positions.csv"
ALLOCATION_OUT = OUT_DIR / "v0_8_simple_core_shadow_allocation.csv"
DAILY_MTM_OUT = OUT_DIR / "v0_8_simple_core_shadow_daily_mtm.csv"
VS_ACTUAL_OUT = OUT_DIR / "v0_8_simple_core_shadow_vs_actual_paper.csv"
DECISION_OUT = OUT_DIR / "v0_8_simple_core_shadow_decision.json"
REPORT_OUT = OUT_DIR / "v0_8_simple_core_shadow_report.md"
HISTORY_OUT = OUT_DIR / "v0_8_simple_core_shadow_history.csv"
EQUITY_HISTORY_OUT = OUT_DIR / "v0_8_simple_core_shadow_equity_history.csv"
VS_ACTUAL_HISTORY_OUT = OUT_DIR / "v0_8_simple_core_shadow_vs_actual_history.csv"
HISTORY_REPORT_OUT = OUT_DIR / "v0_8_simple_core_shadow_history_report.md"

GOVERNANCE_STATUS = "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS"
ALLOWED_ACTION = "SHADOW_ONLY"
POOL_A_ETF_EXCLUSIONS = {"GOLDBEES", "GOLDBEES.NS", "EBBETF0430", "EBBETF0430.NS"}
STRICT_SCALER = {
    "FULL_RISK": 1.00,
    "PARTIAL_RISK": 0.60,
    "DEFENSIVE_TILT": 0.30,
    "RISK_OFF": 0.00,
}
DEFENSIVE_GOLD_WEIGHT = 0.70
DEFENSIVE_BOND_WEIGHT = 0.30


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size <= 2:
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=False), encoding="utf-8")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def latest_row(df: pd.DataFrame, date_col: str = "date") -> pd.Series | None:
    if df.empty:
        return None
    if date_col in df.columns:
        work = df.copy()
        work[date_col] = pd.to_datetime(work[date_col], errors="coerce")
        work = work.dropna(subset=[date_col]).sort_values(date_col)
        if not work.empty:
            return work.iloc[-1]
    return df.iloc[-1]


def scalar(row: pd.Series | None, column: str, default: Any = "") -> Any:
    if row is None or column not in row or pd.isna(row[column]):
        return default
    value = row[column]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return value
    return value


def load_price_curve(path: Path, symbol: str) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=["date", symbol])
    cols = {str(c).lower(): c for c in df.columns}
    date_col = cols.get("date") or cols.get("datetime") or cols.get("timestamp")
    close_col = cols.get("close") or cols.get("adj close") or cols.get("adj_close")
    if date_col is None or close_col is None:
        return pd.DataFrame(columns=["date", symbol])
    out = df[[date_col, close_col]].copy()
    out.columns = ["date", symbol]
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    out[symbol] = pd.to_numeric(out[symbol], errors="coerce")
    out = out.dropna(subset=["date", symbol]).drop_duplicates(subset=["date"], keep="last").sort_values("date")
    return out


def latest_price(path: Path, symbol: str) -> tuple[float | None, str, str]:
    curve = load_price_curve(path, symbol)
    if curve.empty:
        return None, "", "MISSING_PRICE_CACHE"
    row = curve.iloc[-1]
    return float(row[symbol]), pd.Timestamp(row["date"]).date().isoformat(), "PRICE_FOUND"


def choose_gold_cache() -> tuple[Path, str]:
    if GOLD_REPAIRED.exists():
        return GOLD_REPAIRED, "REPAIRED_GOLD_CACHE"
    return GOLD_ORIGINAL, "ORIGINAL_GOLD_CACHE"


def portfolio_equity(scanner: dict[str, Any], paper: dict[str, Any], gold_price: float | None, bond_price: float | None) -> float:
    try:
        value = float(scanner.get("portfolio_equity", 0))
        if value > 0:
            return value
    except Exception:
        pass
    total = float(paper.get("cash", 0) or 0)
    positions = paper.get("positions", {}) if isinstance(paper.get("positions"), dict) else {}
    for symbol, pos in positions.items():
        shares = float(pos.get("shares", 0) or 0)
        price = gold_price if symbol.upper().startswith("GOLDBEES") else bond_price if symbol.upper().startswith("EBBETF0430") else None
        if price is None:
            price = float(pos.get("entry_price", 0) or 0)
        total += shares * float(price or 0)
    return total if total > 0 else 100000.0


def actual_paper_value(paper: dict[str, Any], gold_price: float | None, bond_price: float | None) -> float | None:
    if not paper:
        return None
    total = float(paper.get("cash", 0) or 0)
    positions = paper.get("positions", {}) if isinstance(paper.get("positions"), dict) else {}
    for symbol, pos in positions.items():
        shares = float(pos.get("shares", 0) or 0)
        price = gold_price if str(symbol).upper().startswith("GOLDBEES") else bond_price if str(symbol).upper().startswith("EBBETF0430") else None
        if price is None:
            price = float(pos.get("entry_price", 0) or 0)
        total += shares * float(price or 0)
    return total


def load_hmm_context() -> dict[str, Any]:
    hmm = read_csv(HMM_CURRENT_POSTURE)
    recovery = read_csv(HMM_RECOVERY_READINESS)
    train = read_csv(HMM_TRAIN_EXPANDING_POSTURE)
    hmm_row = latest_row(hmm)
    if hmm_row is None:
        hmm_row = latest_row(train)
    recovery_row = latest_row(recovery)
    posture = str(scalar(hmm_row, "posture", "UNKNOWN"))
    if posture == "UNKNOWN" and hmm_row is not None:
        posture = str(scalar(hmm_row, "allocation_posture", "UNKNOWN"))
    return {
        "hmm_date": str(scalar(hmm_row, "date", "")),
        "hmm_posture": posture,
        "hmm_semantic_label": str(scalar(hmm_row, "semantic_label", "UNKNOWN")),
        "recovery_score": scalar(hmm_row, "recovery_score", scalar(recovery_row, "recovery_score", "")),
        "recovery_strength": str(scalar(hmm_row, "recovery_strength", "")),
        "recovery_status": str(scalar(recovery_row, "recommended_status", "UNKNOWN")),
        "recovery_probation_supported": scalar(recovery_row, "recovery_probation_supported", False),
        "hmm_data_quality": "FOUND" if hmm_row is not None else "MISSING_HMM_POSTURE",
    }


def load_scanner_candidates(scanner: dict[str, Any]) -> list[dict[str, Any]]:
    if not trade_sheet_allows_shadow(scanner):
        return []

    raw_candidates: list[dict[str, Any]] = []
    for key in ["top_signals", "buy_orders_for_tomorrow", "open_positions"]:
        values = scanner.get(key, [])
        if isinstance(values, list):
            raw_candidates.extend([v for v in values if isinstance(v, dict)])
    seen: set[str] = set()
    candidates: list[dict[str, Any]] = []
    for item in raw_candidates:
        symbol = str(item.get("ticker") or item.get("symbol") or "").upper()
        if not symbol or symbol in seen or symbol in POOL_A_ETF_EXCLUSIONS:
            continue
        seen.add(symbol)
        candidates.append(
            {
                "symbol": symbol,
                "probability_score": item.get("probability", item.get("probability_score", "")),
                "reference_price": item.get("current_price", item.get("entry_reference_price", item.get("entry_price", ""))),
                "scanner_source_action": item.get("action", "SIGNAL"),
            }
        )
    return candidates


def build_shadow_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any], str]:
    run_ts = datetime.now().replace(microsecond=0).isoformat()
    run_date = datetime.now().date().isoformat()
    paper = read_json(PAPER_TRADES)
    regime = read_json(MASTER_REGIME)
    scanner = read_json(SCANNER_SHEET)
    monitor_decision = read_json(POOL_A_SHADOW_MONITOR_DECISION)
    hmm = load_hmm_context()
    scanner_block_reason = diagnostic_block_reason(scanner)
    candidates = load_scanner_candidates(scanner)

    gold_cache, gold_cache_label = choose_gold_cache()
    gold_price, gold_price_date, gold_status = latest_price(gold_cache, "gold_close")
    bond_price, bond_price_date, bond_status = latest_price(BHARAT_BOND, "bond_close")
    nifty_price, nifty_price_date, nifty_status = latest_price(NIFTY, "nifty_close")
    equity = portfolio_equity(scanner, paper, gold_price, bond_price)

    posture = str(hmm["hmm_posture"])
    pool_a_scaler = STRICT_SCALER.get(posture, 0.0)
    old_pool_a_allocation = 0.0 if posture == "RISK_OFF" else pool_a_scaler
    defensive_allocation = 1.0 - old_pool_a_allocation
    gold_allocation = defensive_allocation * DEFENSIVE_GOLD_WEIGHT
    bond_allocation = defensive_allocation * DEFENSIVE_BOND_WEIGHT

    reason_codes = [
        "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS",
        "ALLOWED_ACTION_SHADOW_ONLY",
        "NO_PAPER_TRADES_MUTATION",
        "NO_MASTER_REGIME_MUTATION",
        "NO_EXECUTOR_CALL",
        f"HMM_POSTURE_{posture}",
        f"GOLD_CACHE_{gold_cache_label}",
    ]
    if posture == "RISK_OFF":
        reason_codes.append("HMM_RISK_OFF_FORCES_POOL_A_ZERO")
    if not candidates:
        reason_codes.append("NO_POOL_A_SCANNER_CANDIDATES")
    if scanner_block_reason:
        reason_codes.append(f"POOL_A_SCANNER_BLOCKED_{scanner_block_reason}")
    if gold_price is None or bond_price is None:
        reason_codes.append("DEFENSIVE_BENCHMARK_PRICE_UNKNOWN")
    if monitor_decision:
        reason_codes.append(f"POOL_A_MONITOR_{monitor_decision.get('allowed_action', 'UNKNOWN')}")

    data_quality_parts = [hmm["hmm_data_quality"], gold_status, bond_status, nifty_status]
    data_quality = "|".join(data_quality_parts)
    master_regime = str(regime.get("regime", "UNKNOWN"))
    is_bull = regime.get("is_bull", "")

    allocation = pd.DataFrame(
        [
            {
                "run_date": run_date,
                "run_timestamp": run_ts,
                "hmm_date": hmm["hmm_date"],
                "hmm_posture": posture,
                "hmm_semantic_label": hmm["hmm_semantic_label"],
                "recovery_score": hmm["recovery_score"],
                "master_regime": master_regime,
                "old_pool_a_allocation": round(old_pool_a_allocation, 6),
                "defensive_allocation": round(defensive_allocation, 6),
                "gold_allocation": round(gold_allocation, 6),
                "bharat_bond_allocation": round(bond_allocation, 6),
                "candidate_count": len(candidates),
                "shadow_action": "DEFENSIVE_ONLY_SHADOW" if old_pool_a_allocation == 0 else "POOL_A_PLUS_DEFENSIVE_SHADOW",
                "allowed_action": ALLOWED_ACTION,
                "reason_codes": "|".join(reason_codes),
                "data_quality": data_quality,
            }
        ]
    )

    ledger_rows: list[dict[str, Any]] = []
    position_rows: list[dict[str, Any]] = []

    def add_position(symbol: str, sleeve: str, alloc: float, price: float | None, price_date: str, action: str, extra_reason: str) -> None:
        notional = equity * alloc
        quantity = math.floor(notional / price) if price and price > 0 else None
        row = {
            "run_date": run_date,
            "symbol": symbol,
            "sleeve": sleeve,
            "shadow_action": action,
            "target_allocation_pct": round(alloc * 100.0, 4),
            "target_notional": round(notional, 2),
            "reference_price": price,
            "reference_price_date": price_date,
            "shadow_quantity": quantity,
            "allowed_action": ALLOWED_ACTION,
            "reason_codes": "|".join([*reason_codes, extra_reason]),
            "data_quality": data_quality,
        }
        ledger_rows.append(row)
        position_rows.append(row)

    add_position("GOLDBEES", "DEFENSIVE_GOLD", gold_allocation, gold_price, gold_price_date, "HOLD_SHADOW", "DEFENSIVE_70_GOLD")
    add_position("EBBETF0430", "DEFENSIVE_BHARAT_BOND", bond_allocation, bond_price, bond_price_date, "HOLD_SHADOW", "DEFENSIVE_30_BHARAT_BOND")

    if old_pool_a_allocation > 0 and candidates:
        per_candidate_alloc = old_pool_a_allocation / len(candidates)
        for rank, item in enumerate(candidates, start=1):
            ref_price = pd.to_numeric(pd.Series([item["reference_price"]]), errors="coerce").iloc[0]
            ref = float(ref_price) if pd.notna(ref_price) and float(ref_price) > 0 else None
            add_position(
                item["symbol"],
                "OLD_POOL_A_CHAMPION",
                per_candidate_alloc,
                ref,
                str(scanner.get("date", run_date)),
                "BUY_SHADOW",
                f"SCANNER_RANK_{rank}",
            )
            ledger_rows[-1]["scanner_rank"] = rank
            ledger_rows[-1]["probability_score"] = item["probability_score"]
            position_rows[-1]["scanner_rank"] = rank
            position_rows[-1]["probability_score"] = item["probability_score"]
    else:
        ledger_rows.append(
            {
                "run_date": run_date,
                "symbol": "OLD_POOL_A_CHAMPION",
                "sleeve": "OLD_POOL_A_CHAMPION",
                "shadow_action": "NO_POOL_A_SHADOW_POSITION",
                "target_allocation_pct": round(old_pool_a_allocation * 100.0, 4),
                "target_notional": round(equity * old_pool_a_allocation, 2),
                "reference_price": "",
                "reference_price_date": "",
                "shadow_quantity": "",
                "allowed_action": ALLOWED_ACTION,
                "reason_codes": "|".join(reason_codes),
                "data_quality": data_quality,
                "scanner_rank": "",
                "probability_score": "",
            }
        )

    ledger = pd.DataFrame(ledger_rows)
    positions = pd.DataFrame(position_rows)

    mtm = build_daily_mtm(gold_cache, gold_allocation, bond_allocation, old_pool_a_allocation)
    vs_actual = build_vs_actual(run_date, paper, positions, equity, gold_price, bond_price)
    shadow_total_value = float(pd.to_numeric(positions.get("target_notional", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if not positions.empty else None
    actual_total_value = actual_paper_value(paper, gold_price, bond_price)

    decision = {
        "run_date": run_date,
        "run_timestamp": run_ts,
        "governance_status": GOVERNANCE_STATUS,
        "allowed_action": ALLOWED_ACTION,
        "tiny_paper_allowed": False,
        "paper_trades_mutation_allowed": False,
        "executor_replacement_allowed": False,
        "hmm_date": hmm["hmm_date"],
        "hmm_posture": posture,
        "hmm_semantic_label": hmm["hmm_semantic_label"],
        "recovery_score": hmm["recovery_score"],
        "master_regime": master_regime,
        "is_bull": is_bull,
        "old_pool_a_allocation": old_pool_a_allocation,
        "defensive_allocation": defensive_allocation,
        "gold_allocation": gold_allocation,
        "bharat_bond_allocation": bond_allocation,
        "shadow_total_value": shadow_total_value,
        "actual_paper_total_value": actual_total_value,
        "candidate_count": len(candidates),
        "shadow_action": allocation.iloc[0]["shadow_action"],
        "reason_codes": reason_codes,
        "production_mutation": "NONE",
    }

    state = {
        "schema": "v0_8_simple_core_shadow_state_v1",
        "last_run": decision,
        "shadow_positions": positions.to_dict(orient="records"),
        "actual_paper_snapshot": {
            "cash": paper.get("cash"),
            "positions": paper.get("positions", {}),
        },
    }
    return ledger, positions, allocation, mtm, vs_actual, decision, json.dumps(state, indent=2)


def safe_pct(current: Any, base: Any) -> float | str:
    current_num = pd.to_numeric(pd.Series([current]), errors="coerce").iloc[0]
    base_num = pd.to_numeric(pd.Series([base]), errors="coerce").iloc[0]
    if pd.isna(current_num) or pd.isna(base_num) or float(base_num) == 0:
        return "UNKNOWN"
    return round((float(current_num) / float(base_num) - 1.0) * 100.0, 4)


def upsert_by_run_date(path: Path, row: dict[str, Any]) -> pd.DataFrame:
    existing = read_csv(path)
    new = pd.DataFrame([row])
    if existing.empty:
        combined = new
    else:
        combined = pd.concat([existing, new], ignore_index=True, sort=False)
    if "run_date" in combined.columns:
        combined = combined.drop_duplicates(subset=["run_date"], keep="last")
        combined = combined.sort_values("run_date")
    combined.to_csv(path, index=False)
    return combined


def update_history(decision: dict[str, Any], allocation: pd.DataFrame, vs_actual: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    alloc = allocation.iloc[0].to_dict() if not allocation.empty else {}
    comparison_status = "UNKNOWN"
    if not vs_actual.empty and "portfolio" in vs_actual.columns:
        summary = vs_actual[vs_actual["portfolio"].astype(str).eq("COMPARISON")]
        if not summary.empty:
            comparison_status = str(summary.iloc[-1].get("status", "UNKNOWN"))

    previous = read_csv(HISTORY_OUT)
    previous_without_today = previous[previous["run_date"].astype(str) != str(decision.get("run_date"))] if not previous.empty and "run_date" in previous.columns else previous
    first_shadow = None
    first_actual = None
    if not previous_without_today.empty:
        if "shadow_total_value" in previous_without_today.columns:
            values = pd.to_numeric(previous_without_today["shadow_total_value"], errors="coerce").dropna()
            if not values.empty:
                first_shadow = values.iloc[0]
        if "actual_paper_total_value" in previous_without_today.columns:
            values = pd.to_numeric(previous_without_today["actual_paper_total_value"], errors="coerce").dropna()
            if not values.empty:
                first_actual = values.iloc[0]
    if first_shadow is None:
        first_shadow = decision.get("shadow_total_value")
    if first_actual is None:
        first_actual = decision.get("actual_paper_total_value")

    shadow_return = safe_pct(decision.get("shadow_total_value"), first_shadow)
    actual_return = safe_pct(decision.get("actual_paper_total_value"), first_actual)
    shadow_excess = "UNKNOWN"
    if isinstance(shadow_return, float) and isinstance(actual_return, float):
        shadow_excess = round(shadow_return - actual_return, 4)

    row = {
        "run_date": decision.get("run_date"),
        "run_timestamp": decision.get("run_timestamp"),
        "master_regime": decision.get("master_regime"),
        "is_bull": decision.get("is_bull"),
        "hmm_date": decision.get("hmm_date"),
        "hmm_posture": decision.get("hmm_posture"),
        "hmm_semantic_label": decision.get("hmm_semantic_label"),
        "recovery_score": decision.get("recovery_score"),
        "allowed_action": decision.get("allowed_action"),
        "old_pool_a_allocation": decision.get("old_pool_a_allocation"),
        "defensive_allocation": decision.get("defensive_allocation"),
        "gold_allocation": decision.get("gold_allocation"),
        "bharat_bond_allocation": decision.get("bharat_bond_allocation"),
        "shadow_total_value": decision.get("shadow_total_value", "UNKNOWN"),
        "actual_paper_total_value": decision.get("actual_paper_total_value", "UNKNOWN"),
        "shadow_return_since_start_pct": shadow_return,
        "actual_return_since_start_pct": actual_return,
        "shadow_excess_vs_actual_pct": shadow_excess,
        "candidate_count": decision.get("candidate_count"),
        "reason_codes": "|".join(decision.get("reason_codes", [])),
        "data_quality": alloc.get("data_quality", "UNKNOWN"),
    }
    history = upsert_by_run_date(HISTORY_OUT, row)

    equity = history[
        [
            "run_date",
            "run_timestamp",
            "shadow_total_value",
            "actual_paper_total_value",
            "shadow_return_since_start_pct",
            "actual_return_since_start_pct",
            "shadow_excess_vs_actual_pct",
        ]
    ].copy()
    equity.to_csv(EQUITY_HISTORY_OUT, index=False)

    vs_row = {
        "run_date": decision.get("run_date"),
        "run_timestamp": decision.get("run_timestamp"),
        "shadow_total_value": decision.get("shadow_total_value", "UNKNOWN"),
        "actual_paper_total_value": decision.get("actual_paper_total_value", "UNKNOWN"),
        "shadow_minus_actual_value": (
            round(float(decision.get("shadow_total_value")) - float(decision.get("actual_paper_total_value")), 2)
            if decision.get("shadow_total_value") is not None and decision.get("actual_paper_total_value") is not None
            else "UNKNOWN"
        ),
        "shadow_excess_vs_actual_pct": shadow_excess,
        "comparison_status": comparison_status,
        "old_pool_a_allocation": decision.get("old_pool_a_allocation"),
        "defensive_allocation": decision.get("defensive_allocation"),
        "hmm_posture": decision.get("hmm_posture"),
        "allowed_action": decision.get("allowed_action"),
    }
    vs_history = upsert_by_run_date(VS_ACTUAL_HISTORY_OUT, vs_row)
    return history, equity, vs_history


def build_daily_mtm(gold_cache: Path, gold_weight: float, bond_weight: float, pool_a_weight: float) -> pd.DataFrame:
    gold = load_price_curve(gold_cache, "gold_close")
    bond = load_price_curve(BHARAT_BOND, "bond_close")
    nifty = load_price_curve(NIFTY, "nifty_close")
    if gold.empty and bond.empty and nifty.empty:
        return pd.DataFrame(
            columns=["date", "shadow_equity_index", "gold_close", "bond_close", "nifty_close", "data_quality"]
        )
    frames = []
    if not gold.empty:
        frames.append(gold)
    if not bond.empty:
        frames.append(bond)
    if not nifty.empty:
        frames.append(nifty)
    merged = frames[0]
    for frame in frames[1:]:
        merged = merged.merge(frame, on="date", how="outer")
    merged = merged.sort_values("date").ffill().dropna(subset=[c for c in ["gold_close", "bond_close"] if c in merged.columns], how="all")
    if len(merged) > 120:
        merged = merged.tail(120).copy()
    for col in ["gold_close", "bond_close", "nifty_close"]:
        if col not in merged.columns:
            merged[col] = pd.NA
    gold_norm = pd.to_numeric(merged["gold_close"], errors="coerce") / pd.to_numeric(merged["gold_close"], errors="coerce").dropna().iloc[0] if pd.to_numeric(merged["gold_close"], errors="coerce").notna().any() else 0
    bond_norm = pd.to_numeric(merged["bond_close"], errors="coerce") / pd.to_numeric(merged["bond_close"], errors="coerce").dropna().iloc[0] if pd.to_numeric(merged["bond_close"], errors="coerce").notna().any() else 0
    defensive_weight = gold_weight + bond_weight
    if defensive_weight > 0:
        defensive_index = ((gold_weight * gold_norm.ffill()) + (bond_weight * bond_norm.ffill())) / defensive_weight
    else:
        defensive_index = pd.Series([1.0] * len(merged), index=merged.index)
    merged["shadow_equity_index"] = (pool_a_weight + defensive_weight * defensive_index) * 100000.0
    merged["data_quality"] = "LOCAL_BENCHMARK_MTM_APPROX"
    merged["date"] = pd.to_datetime(merged["date"]).dt.date.astype(str)
    return merged[["date", "shadow_equity_index", "gold_close", "bond_close", "nifty_close", "data_quality"]]


def build_vs_actual(run_date: str, paper: dict[str, Any], shadow_positions: pd.DataFrame, equity: float, gold_price: float | None, bond_price: float | None) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    actual_positions = paper.get("positions", {}) if isinstance(paper.get("positions"), dict) else {}
    actual_cash = float(paper.get("cash", 0) or 0)
    for symbol, pos in actual_positions.items():
        price = gold_price if str(symbol).upper().startswith("GOLDBEES") else bond_price if str(symbol).upper().startswith("EBBETF0430") else None
        if price is None:
            price = float(pos.get("entry_price", 0) or 0)
        shares = float(pos.get("shares", 0) or 0)
        notional = shares * float(price or 0)
        rows.append(
            {
                "run_date": run_date,
                "portfolio": "ACTUAL_PAPER_READ_ONLY",
                "symbol": symbol,
                "shares": shares,
                "allocation_pct": round((notional / equity) * 100.0, 4) if equity else "",
                "notional": round(notional, 2),
                "status": "READ_ONLY_ACTUAL_HOLDING",
            }
        )
    rows.append(
        {
            "run_date": run_date,
            "portfolio": "ACTUAL_PAPER_READ_ONLY",
            "symbol": "CASH",
            "shares": "",
            "allocation_pct": round((actual_cash / equity) * 100.0, 4) if equity else "",
            "notional": round(actual_cash, 2),
            "status": "READ_ONLY_ACTUAL_CASH",
        }
    )
    for _, row in shadow_positions.iterrows():
        rows.append(
            {
                "run_date": run_date,
                "portfolio": "V0_8_SIMPLE_CORE_SHADOW",
                "symbol": row.get("symbol"),
                "shares": row.get("shadow_quantity"),
                "allocation_pct": row.get("target_allocation_pct"),
                "notional": row.get("target_notional"),
                "status": row.get("shadow_action"),
            }
        )
    actual_symbols = {str(s).upper() for s in actual_positions.keys()}
    shadow_symbols = {str(s).upper() for s in shadow_positions.get("symbol", pd.Series(dtype=str)).tolist()}
    rows.append(
        {
            "run_date": run_date,
            "portfolio": "COMPARISON",
            "symbol": "SUMMARY",
            "shares": "",
            "allocation_pct": "",
            "notional": "",
            "status": "MATCHES_ACTUAL_DEFENSIVE" if actual_symbols == shadow_symbols else "DIFFERS_FROM_ACTUAL_PAPER",
        }
    )
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.fillna("").copy()
    lines = [
        "| " + " | ".join(work.columns.astype(str)) + " |",
        "| " + " | ".join(["---"] * len(work.columns)) + " |",
    ]
    for _, row in work.iterrows():
        values = []
        for col in work.columns:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.4f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(ledger: pd.DataFrame, positions: pd.DataFrame, allocation: pd.DataFrame, vs_actual: pd.DataFrame, decision: dict[str, Any]) -> None:
    alloc = allocation.iloc[0] if not allocation.empty else {}
    lines = [
        "# V0.8 Simple Core Shadow Baseline",
        "",
        "## Executive Verdict",
        f"`V0_8_SIMPLE_CORE` ran as a formal non-mutating shadow baseline. Allowed action remains **{ALLOWED_ACTION}**.",
        "",
        "## V0.8 Simple Core Governance Status",
        f"- Governance status: `{GOVERNANCE_STATUS}`.",
        "- Tiny paper is not allowed.",
        "- `paper_trades.json` mutation is not allowed.",
        "- Executor replacement is not allowed.",
        "- Survivorship/current-universe representation remains blocking for real promotion.",
        "",
        "## Latest HMM Posture",
        f"- HMM date: `{decision.get('hmm_date')}`.",
        f"- Semantic label: `{decision.get('hmm_semantic_label')}`.",
        f"- Posture: `{decision.get('hmm_posture')}`.",
        f"- Recovery score: `{decision.get('recovery_score')}`.",
        "",
        "## Shadow Allocation Decision",
        f"- Old Pool A allocation: `{float(alloc.get('old_pool_a_allocation', 0)) * 100:.2f}%`.",
        f"- Defensive allocation: `{float(alloc.get('defensive_allocation', 0)) * 100:.2f}%`.",
        f"- Gold/GOLDBEES allocation: `{float(alloc.get('gold_allocation', 0)) * 100:.2f}%`.",
        f"- Bharat Bond/EBBETF0430 allocation: `{float(alloc.get('bharat_bond_allocation', 0)) * 100:.2f}%`.",
        f"- Shadow action: `{alloc.get('shadow_action', 'UNKNOWN')}`.",
        "",
        "## Shadow Positions",
        markdown_table(positions) if not positions.empty else "_No shadow positions generated._",
        "",
        "## Actual Paper Portfolio Comparison",
        markdown_table(vs_actual) if not vs_actual.empty else "_No comparison rows generated._",
        "",
        "## Why No Paper Mutation Is Allowed",
        "- This runner is restricted to side-by-side shadow reporting.",
        "- PIT/survivorship evidence is still not fully cleared.",
        "- The current HMM posture is not a permission to trade; it is an advisor/scaler signal only.",
        "- Production JSON and executor state remain out of scope.",
        "",
        "## Remaining Blockers",
        "- Survivorship/current-universe representation remains blocking for real promotion.",
        "- Dividend/corporate-action/benchmark handling remains warning/partial.",
        "- Cost model remains approximate.",
        "- HMM leakage/freshness monitoring remains required.",
        "",
        "## Next Step",
        "Add this runner to GitHub workflow as a warning-only shadow baseline step after the Pool A scanner and HMM posture refresh.",
        "",
        "## No-Production-Mutation Disclaimer",
        "This runner is shadow-only. It does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify paper_trades.json, modify master_regime.json, modify Pool A or Pool B execution logic, or modify approved_universe.json.",
    ]
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")

    doc_lines = [
        "# V0.8 Simple Core Shadow Baseline",
        "",
        "## Purpose",
        "Run `V0_8_SIMPLE_CORE` as a formal side-by-side shadow baseline only.",
        "",
        "## Architecture",
        "- Old Pool A Champion",
        "- HMM_3_TRAIN_EXPANDING strict scaler",
        "- Defensive Sleeve: 70% Gold/GOLDBEES, 30% Bharat Bond/EBBETF0430",
        "",
        "## Current Permission",
        "`SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS`; allowed action is `SHADOW_ONLY`.",
        "",
        "## Daily Workflow",
        "The runner is scheduled in `.github/workflows/trading_bot.yml` as a warning-only CI evidence step after the Pool A shadow monitor. Failure emits a GitHub warning and does not fail the daily trading workflow.",
        "",
        "Workflow artifacts include the shadow ledger, positions, allocation, daily MTM, actual-paper comparison, decision JSON, markdown report, and console log.",
        "",
        "## Hard Prohibitions",
        "- No live trading.",
        "- No orders.",
        "- No broker/execution_router calls.",
        "- No `paper_trades.json` mutation.",
        "- No `master_regime.json` mutation.",
        "- No Pool A or Pool B execution logic changes.",
        "- No `approved_universe.json` changes.",
        "",
        "## Promotion Boundary",
        "This runner can generate shadow evidence, but it cannot approve tiny paper or replace the current paper executor.",
    ]
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(doc_lines), encoding="utf-8")


def write_history_report(history: pd.DataFrame, equity: pd.DataFrame, vs_history: pd.DataFrame) -> None:
    latest = history.iloc[-1].to_dict() if not history.empty else {}
    rows = len(history)
    start_date = history["run_date"].iloc[0] if not history.empty and "run_date" in history.columns else "UNKNOWN"
    end_date = history["run_date"].iloc[-1] if not history.empty and "run_date" in history.columns else "UNKNOWN"
    lines = [
        "# V0.8 Simple Core Shadow Baseline History",
        "",
        "## Executive Summary",
        f"- History rows: `{rows}`.",
        f"- Date range: `{start_date}` to `{end_date}`.",
        f"- Latest allowed action: `{latest.get('allowed_action', 'UNKNOWN')}`.",
        f"- Latest HMM posture: `{latest.get('hmm_posture', 'UNKNOWN')}` / `{latest.get('hmm_semantic_label', 'UNKNOWN')}`.",
        f"- Latest Old Pool A allocation: `{latest.get('old_pool_a_allocation', 'UNKNOWN')}`.",
        f"- Latest defensive allocation: `{latest.get('defensive_allocation', 'UNKNOWN')}`.",
        f"- Latest shadow total value: `{latest.get('shadow_total_value', 'UNKNOWN')}`.",
        f"- Latest actual paper total value: `{latest.get('actual_paper_total_value', 'UNKNOWN')}`.",
        f"- Shadow return since start: `{latest.get('shadow_return_since_start_pct', 'UNKNOWN')}`.",
        f"- Actual return since start: `{latest.get('actual_return_since_start_pct', 'UNKNOWN')}`.",
        f"- Shadow excess vs actual: `{latest.get('shadow_excess_vs_actual_pct', 'UNKNOWN')}`.",
        "",
        "## Latest History Rows",
        markdown_table(history.tail(10)) if not history.empty else "_No history rows._",
        "",
        "## Latest Equity History Rows",
        markdown_table(equity.tail(10)) if not equity.empty else "_No equity history rows._",
        "",
        "## Latest Shadow Vs Actual Rows",
        markdown_table(vs_history.tail(10)) if not vs_history.empty else "_No comparison history rows._",
        "",
        "## Safety Boundary",
        "This is persistent shadow/report history only. It does not enable live trading, place orders, call broker/execution_router, mutate production JSON state, modify paper_trades.json, modify master_regime.json, modify Pool A or Pool B execution logic, or modify approved_universe.json.",
    ]
    HISTORY_REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ledger, positions, allocation, mtm, vs_actual, decision, state_json = build_shadow_outputs()
    history, equity_history, vs_history = update_history(decision, allocation, vs_actual)

    ledger.to_csv(LEDGER_OUT, index=False)
    positions.to_csv(POSITIONS_OUT, index=False)
    allocation.to_csv(ALLOCATION_OUT, index=False)
    mtm.to_csv(DAILY_MTM_OUT, index=False)
    vs_actual.to_csv(VS_ACTUAL_OUT, index=False)
    write_json(DECISION_OUT, decision)
    STATE_PATH.write_text(state_json, encoding="utf-8")
    write_report(ledger, positions, allocation, vs_actual, decision)
    write_history_report(history, equity_history, vs_history)

    print(f"Wrote {LEDGER_OUT}")
    print(f"Wrote {POSITIONS_OUT}")
    print(f"Wrote {ALLOCATION_OUT}")
    print(f"Wrote {DAILY_MTM_OUT}")
    print(f"Wrote {VS_ACTUAL_OUT}")
    print(f"Wrote {DECISION_OUT}")
    print(f"Wrote {STATE_PATH}")
    print(f"Wrote {REPORT_OUT}")
    print(f"Wrote {HISTORY_OUT}")
    print(f"Wrote {EQUITY_HISTORY_OUT}")
    print(f"Wrote {VS_ACTUAL_HISTORY_OUT}")
    print(f"Wrote {HISTORY_REPORT_OUT}")
    print(f"Wrote {DOC_PATH}")
    print(allocation.to_string(index=False))


if __name__ == "__main__":
    main()
