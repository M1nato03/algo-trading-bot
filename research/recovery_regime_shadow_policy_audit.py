"""Recovery regime middle-state shadow policy audit.

Research/design/audit only. Reads existing runtime/research artifacts and writes
policy outputs under reports/regime_recovery/. It does not import or call
broker/execution code and does not mutate runtime JSON state.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from pool_a_trade_sheet_safety import diagnostic_block_reason, trade_sheet_allows_shadow


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "regime_recovery"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "RECOVERY_REGIME_MIDDLE_STATE_DESIGN.md"

MASTER_REGIME = ROOT / "master_regime.json"
POOL_A_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
SHADOW_STATE = ROOT / "paper_shadow_pool_a_trades.json"
SHADOW_ORDERS = ROOT / "reports" / "pool_a_activation" / "pool_a_shadow_activation_orders.csv"
FRESHNESS = ROOT / "reports" / "data_freshness" / "research_data_freshness_gate_summary.csv"
DATA_GUARD = ROOT / "reports" / "data_integrity" / "corporate_action_data_guard_promotion_summary.csv"
HMM_POSTURE = ROOT / "reports" / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"

OUT_POLICY = OUT_DIR / "recovery_regime_policy_table.csv"
OUT_STATUS = OUT_DIR / "recovery_regime_current_status.csv"
OUT_READINESS = OUT_DIR / "recovery_regime_pool_a_shadow_readiness.csv"
OUT_TRANSITIONS = OUT_DIR / "recovery_regime_transition_rules.csv"
OUT_REPORT = OUT_DIR / "recovery_regime_shadow_policy_report.md"


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def latest_hmm_posture() -> tuple[str, str]:
    df = read_csv(HMM_POSTURE)
    if df.empty:
        return "UNKNOWN", ""
    date_cols = [col for col in df.columns if col.lower() in {"date", "timestamp"}]
    posture_cols = [col for col in df.columns if "posture" in col.lower()]
    if not date_cols or not posture_cols:
        return "UNKNOWN", ""
    df = df.copy()
    df[date_cols[0]] = pd.to_datetime(df[date_cols[0]], errors="coerce")
    df = df.dropna(subset=[date_cols[0]]).sort_values(date_cols[0])
    if df.empty:
        return "UNKNOWN", ""
    row = df.iloc[-1]
    return str(row.get(posture_cols[0], "UNKNOWN")), row[date_cols[0]].date().isoformat()


def get_freshness_status() -> str:
    df = read_csv(FRESHNESS)
    if df.empty:
        return "UNKNOWN"
    relevant = df[df["strategy_area"].isin(["OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "FULL_SYSTEM_V0_7"])]
    if relevant.empty:
        return "UNKNOWN"
    gates = set(relevant["freshness_gate"].astype(str))
    if "FAIL_MISSING" in gates or "FAIL_EMPTY" in gates:
        return "FAIL"
    if any(gate != "PASS" for gate in gates):
        return "WARN"
    return "PASS"


def get_data_guard_status() -> str:
    df = read_csv(DATA_GUARD)
    if df.empty:
        return "UNKNOWN"
    return str(df.iloc[0].get("guard_status", "UNKNOWN"))


def classify_current_state(regime: dict[str, Any], scanner_count: int, shadow_count: int, top_prob: float, hmm_posture: str) -> str:
    is_bull = bool(regime.get("is_bull", False))
    gap = float(regime.get("gap_pct", 0.0) or 0.0)
    if is_bull:
        return "BULL_CONFIRMED"
    if hmm_posture == "RISK_OFF":
        return "RISK_OFF"
    if scanner_count > 0 and shadow_count > 0 and top_prob >= 0.65 and gap > -5.0:
        return "RECOVERY_PROBATION"
    return "BEAR"


def build_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    regime = read_json(MASTER_REGIME, {})
    sheet = read_json(POOL_A_SHEET, {})
    shadow = read_json(SHADOW_STATE, {})
    shadow_orders_df = read_csv(SHADOW_ORDERS)

    scanner_block_reason = diagnostic_block_reason(sheet)
    scanner_orders = (
        sheet.get("buy_orders_for_tomorrow", [])
        if isinstance(sheet, dict) and trade_sheet_allows_shadow(sheet)
        else []
    )
    scanner_symbols = [str(o.get("ticker", "")).upper() for o in scanner_orders if isinstance(o, dict) and o.get("ticker")]
    top_prob = max([float(o.get("probability", 0.0) or 0.0) for o in scanner_orders if isinstance(o, dict)] or [0.0])
    threshold_060_count = sum(1 for o in scanner_orders if float(o.get("probability", 0.0) or 0.0) >= 0.60)
    threshold_065_count = sum(1 for o in scanner_orders if float(o.get("probability", 0.0) or 0.0) >= 0.65)
    shadow_positions = shadow.get("positions", {}) if isinstance(shadow, dict) else {}
    hmm_posture, hmm_date = latest_hmm_posture()
    freshness_status = get_freshness_status()
    data_guard_status = get_data_guard_status()

    current_state = classify_current_state(regime, len(scanner_orders), len(shadow_positions), top_prob, hmm_posture)
    recommended_threshold = 0.65
    allowed_pool_a_action = {
        "BEAR": "SHADOW_ONLY",
        "RECOVERY_PROBATION": "SHADOW_ACTIVE_TINY_PAPER_ONLY_AFTER_APPROVAL",
        "RECOVERY_CONFIRMED": "LIMITED_PAPER_AFTER_APPROVAL",
        "BULL_CONFIRMED": "NORMAL_POOL_A_PAPER_RULES_ALLOWED",
        "CHOP": "SHADOW_OR_REDUCED_ONLY",
        "RISK_OFF": "NO_POOL_A_DEFENSIVE_ONLY",
    }.get(current_state, "SHADOW_ONLY")

    policy_df = pd.DataFrame([
        {
            "regime_state": "BEAR",
            "real_pool_a_allowed": "no",
            "shadow_pool_a_allowed": "yes",
            "tiny_paper_allowed": "no",
            "risk_cap_pct": 0,
            "pool_a_threshold": ">=0.65 for shadow review only",
            "hmm_requirement": "not required for shadow",
            "defensive_sleeve": "primary",
            "notes": "Binary runtime remains defensive; scanner can be studied in shadow.",
        },
        {
            "regime_state": "RECOVERY_PROBATION",
            "real_pool_a_allowed": "no_by_default",
            "shadow_pool_a_allowed": "yes_active",
            "tiny_paper_allowed": "approval_only",
            "risk_cap_pct": "5-10",
            "pool_a_threshold": ">=0.60 or preferably >=0.65 until evidence accumulates",
            "hmm_requirement": "posture not RISK_OFF",
            "defensive_sleeve": "dominant",
            "notes": "Middle state for below-SMA200 recovery evidence without manual BULL flip.",
        },
        {
            "regime_state": "RECOVERY_CONFIRMED",
            "real_pool_a_allowed": "limited_after_approval",
            "shadow_pool_a_allowed": "yes",
            "tiny_paper_allowed": "yes_limited",
            "risk_cap_pct": "10-20",
            "pool_a_threshold": ">=0.60, HMM scaler required",
            "hmm_requirement": "PARTIAL_RISK or FULL_RISK preferred",
            "defensive_sleeve": "material",
            "notes": "Transition state before normal bull rules.",
        },
        {
            "regime_state": "BULL_CONFIRMED",
            "real_pool_a_allowed": "yes",
            "shadow_pool_a_allowed": "optional",
            "tiny_paper_allowed": "normal_paper_rules",
            "risk_cap_pct": "normal",
            "pool_a_threshold": "old champion bull threshold concept around >=0.50",
            "hmm_requirement": "advisor/scaler optional",
            "defensive_sleeve": "router_defined",
            "notes": "Confirmed above-SMA200 regime.",
        },
        {
            "regime_state": "CHOP",
            "real_pool_a_allowed": "reduced_only_after_approval",
            "shadow_pool_a_allowed": "yes",
            "tiny_paper_allowed": "approval_only",
            "risk_cap_pct": "0-10",
            "pool_a_threshold": ">=0.65",
            "hmm_requirement": "avoid RISK_OFF",
            "defensive_sleeve": "high",
            "notes": "Whipsaw-prone middle band; shadow first.",
        },
        {
            "regime_state": "RISK_OFF",
            "real_pool_a_allowed": "no",
            "shadow_pool_a_allowed": "optional_no_activation",
            "tiny_paper_allowed": "no",
            "risk_cap_pct": 0,
            "pool_a_threshold": "not_applicable",
            "hmm_requirement": "RISK_OFF",
            "defensive_sleeve": "100%",
            "notes": "No Pool A; defensive only.",
        },
    ])

    current_df = pd.DataFrame([{
        "audit_date": datetime.now().date().isoformat(),
        "runtime_regime": regime.get("regime", "UNKNOWN"),
        "runtime_is_bull": bool(regime.get("is_bull", False)),
        "nifty": regime.get("nifty", ""),
        "sma200": regime.get("sma200", ""),
        "gap_pct": regime.get("gap_pct", ""),
        "scanner_candidates_count": len(scanner_orders),
        "scanner_candidates": ", ".join(scanner_symbols),
        "top_probability": round(top_prob, 4),
        "candidates_ge_060": threshold_060_count,
        "candidates_ge_065": threshold_065_count,
        "shadow_positions_count": len(shadow_positions),
        "hmm_latest_posture": hmm_posture,
        "hmm_latest_date": hmm_date,
        "freshness_status": freshness_status,
        "data_guard_status": data_guard_status,
        "recommended_current_state": current_state,
        "allowed_pool_a_action": allowed_pool_a_action,
        "proposed_recovery_threshold": recommended_threshold,
    }])

    readiness_checks = [
        ("scanner_candidates_present", len(scanner_orders) > 0, f"{len(scanner_orders)} candidates found"),
        ("scanner_sheet_shadow_allowed", trade_sheet_allows_shadow(sheet), scanner_block_reason or "OK"),
        ("shadow_bridge_exists", SHADOW_STATE.exists(), str(SHADOW_STATE.relative_to(ROOT))),
        ("shadow_orders_created", len(shadow_positions) > 0 or not shadow_orders_df.empty, f"{len(shadow_positions)} shadow positions"),
        ("runtime_executor_blocked", not bool(regime.get("is_bull", False)), "BEAR/is_bull false"),
        ("hmm_persisted", HMM_POSTURE.exists(), str(HMM_POSTURE.relative_to(ROOT))),
        ("hmm_not_risk_off", hmm_posture != "RISK_OFF", f"latest posture={hmm_posture}"),
        ("freshness_no_fail", freshness_status in {"PASS", "WARN"}, freshness_status),
        ("data_guard_no_fail", data_guard_status in {"PASS", "WARN"}, data_guard_status),
        ("manual_bull_flip_rejected", True, "rejected by design"),
    ]
    readiness_df = pd.DataFrame([
        {
            "check": check,
            "status": "PASS" if passed else "FAIL",
            "evidence": evidence,
            "shadow_policy_impact": "supports_shadow" if passed else "blocks_or_warns",
        }
        for check, passed, evidence in readiness_checks
    ])

    transition_df = pd.DataFrame([
        {
            "from_state": "BEAR",
            "to_state": "RECOVERY_PROBATION",
            "candidate_rule": "NIFTY below SMA200 but gap improving or not deeply negative; scanner candidates present; top probability >=0.65; HMM not RISK_OFF; no data freshness FAIL.",
            "allowed_action": "activate shadow Pool A only",
            "production_change": "no",
        },
        {
            "from_state": "RECOVERY_PROBATION",
            "to_state": "RECOVERY_CONFIRMED",
            "candidate_rule": "Multiple days of favorable shadow performance, positive short-term market trend/breadth, HMM PARTIAL_RISK/FULL_RISK, and no guard FAIL.",
            "allowed_action": "limited/tiny paper only after explicit approval",
            "production_change": "future only",
        },
        {
            "from_state": "RECOVERY_CONFIRMED",
            "to_state": "BULL_CONFIRMED",
            "candidate_rule": "NIFTY above SMA200 with confirmation or approved replacement regime governance.",
            "allowed_action": "normal Pool A paper rules",
            "production_change": "future only",
        },
        {
            "from_state": "ANY",
            "to_state": "RISK_OFF",
            "candidate_rule": "HMM RISK_OFF, volatility stress, data guard FAIL, or major market breakdown.",
            "allowed_action": "defensive only",
            "production_change": "no",
        },
        {
            "from_state": "ANY",
            "to_state": "CHOP",
            "candidate_rule": "Mixed trend, near SMA band, high whipsaw risk, or conflicting HMM/scanner evidence.",
            "allowed_action": "shadow or reduced only",
            "production_change": "no",
        },
    ])

    report = build_report(policy_df, current_df, readiness_df, transition_df)
    return policy_df, current_df, readiness_df, transition_df, report


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    lines = [
        "| " + " | ".join(map(str, df.columns)) + " |",
        "| " + " | ".join(["---"] * len(df.columns)) + " |",
    ]
    for _, row in df.iterrows():
        vals = []
        for col in df.columns:
            value = row[col]
            if pd.isna(value):
                value = ""
            vals.append(str(value).replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def build_report(policy_df: pd.DataFrame, current_df: pd.DataFrame, readiness_df: pd.DataFrame, transition_df: pd.DataFrame) -> str:
    current = current_df.iloc[0]
    lines = [
        "# Recovery Regime Middle-State Shadow Policy Audit",
        "",
        "Research/design/audit only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, modify `master_regime.json`, modify live Pool A/Pool B execution logic, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Recommended current state: **{current['recommended_current_state']}**.",
        f"Allowed Pool A action now: **{current['allowed_pool_a_action']}**.",
        f"Manual BULL flip is rejected. Proposed recovery threshold: **{current['proposed_recovery_threshold']}**.",
        "",
        "## Why Manual BULL Flip Is Rejected",
        "- It destroys auditability because the regime no longer reflects the model/system rule.",
        "- It breaks reproducibility because future runs cannot tell whether activation was model-driven or human-edited.",
        "- It can be overwritten by scheduler/regime refresh.",
        "- It can accidentally trigger executor behavior later.",
        "- It hides whether the scanner, HMM, or human caused activation.",
        "",
        "## Why a Recovery Middle State Is Justified",
        "The current binary runtime is BEAR because NIFTY remains below SMA200, yet the scanner produced high-probability Pool A candidates and the shadow bridge created hypothetical Pool A orders. A middle state lets the system study early recovery without lying to `master_regime.json` or touching paper execution.",
        "",
        "## Proposed States and Actions",
        markdown_table(policy_df),
        "",
        "## Current Status",
        markdown_table(current_df),
        "",
        "## Shadow Readiness",
        markdown_table(readiness_df),
        "",
        "## Transition Rules",
        markdown_table(transition_df),
        "",
        "## Shadow Evaluation Plan",
        "Track top 5 and top 10 scanner candidates for same-day, next-day, 3-day, and 5-day returns; max adverse excursion; hit rate; average return; comparison versus actual defensive sleeve; and comparison versus NIFTY.",
        "",
        "## Shadow/Tiny-Paper Pathway",
        "`BEAR` permits shadow only. `RECOVERY_PROBATION` permits active shadow and optional tiny paper only after explicit approval with a 5-10% cap and high threshold. `RECOVERY_CONFIRMED` may allow limited paper after approval. `BULL_CONFIRMED` allows normal Pool A paper rules. `RISK_OFF` allows no Pool A.",
        "",
        "## Next Task",
        "Build `research/pool_a_shadow_daily_tracker.py` to update shadow MTM daily without mutating `paper_trades.json`.",
        "",
        "## No-Production-Mutation Disclaimer",
        "This audit writes only research/design reports and does not alter runtime regime, paper portfolio, execution code, broker paths, or universe files.",
    ]
    return "\n".join(lines) + "\n"


def write_doc() -> None:
    content = """# Recovery Regime Middle-State Design

Research/design only. This dossier defines a middle state between binary BEAR and BULL runtime logic so Pool A recovery evidence can be tracked without manually flipping regime or mutating paper execution state.

## States

- `BEAR`
- `RECOVERY_PROBATION`
- `RECOVERY_CONFIRMED`
- `BULL_CONFIRMED`
- `CHOP`
- `RISK_OFF`

## Why Manual BULL Flip Is Not Allowed

- Destroys auditability.
- Breaks reproducibility.
- Can be overwritten by scheduler.
- Can accidentally trigger executor later.
- Hides whether model or human caused activation.

## Recovery Probation Concept

`RECOVERY_PROBATION` exists when NIFTY is still below SMA200, but scanner/HMM/short-trend evidence suggests an early recovery may be forming. In this state, real Pool A remains blocked by default, but Pool A shadow activation is allowed.

Candidate evidence:

- NIFTY below SMA200 but gap improving.
- Price above 20D or 50D moving average if available.
- HMM posture not `RISK_OFF`.
- Scanner candidates present.
- Top scanner candidates pass a higher recovery threshold.
- No data freshness FAIL.
- No corporate-action/data-guard FAIL for selected candidates.

## Threshold Policy

- Bull confirmed threshold can retain old champion style near `0.50`.
- Below-SMA/recovery should be stricter.
- Recovery probation threshold should begin at `0.65`, with `0.60` only after evidence supports it.

## Allowed Actions

- `BEAR`: real Pool A blocked; shadow allowed.
- `RECOVERY_PROBATION`: shadow active; optional tiny paper only after approval; 5-10% cap; high threshold.
- `RECOVERY_CONFIRMED`: limited paper after approval; 10-20% cap; HMM scaler required.
- `BULL_CONFIRMED`: normal Pool A paper rules allowed.
- `CHOP`: shadow or reduced only.
- `RISK_OFF`: no Pool A; defensive only.

## Next Implementation

Create `research/pool_a_shadow_daily_tracker.py` to track shadow MTM and forward returns without mutating `paper_trades.json`.

No live trading, broker calls, production JSON mutation, `paper_trades.json` mutation, `master_regime.json` mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
"""
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    policy_df, current_df, readiness_df, transition_df, report = build_outputs()
    policy_df.to_csv(OUT_POLICY, index=False)
    current_df.to_csv(OUT_STATUS, index=False)
    readiness_df.to_csv(OUT_READINESS, index=False)
    transition_df.to_csv(OUT_TRANSITIONS, index=False)
    OUT_REPORT.write_text(report, encoding="utf-8")
    write_doc()
    print(f"Wrote {OUT_POLICY.relative_to(ROOT)}")
    print(f"Wrote {OUT_STATUS.relative_to(ROOT)}")
    print(f"Wrote {OUT_READINESS.relative_to(ROOT)}")
    print(f"Wrote {OUT_TRANSITIONS.relative_to(ROOT)}")
    print(f"Wrote {OUT_REPORT.relative_to(ROOT)}")
    print(f"Wrote {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
