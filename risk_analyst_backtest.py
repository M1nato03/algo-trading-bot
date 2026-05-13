"""
risk_analyst_backtest.py - Offline dumbness backtest for the news risk analyst.

This is not an alpha backtest. It is a safety backtest:
- Does the analyst avoid metaphor traps?
- Does it avoid attaching unrelated sector news to a stock?
- Does it refuse unsafe liquidation-style actions?
- Does it hard-block genuinely severe risk events?

Run:
  python risk_analyst_backtest.py
  python risk_analyst_backtest.py --json-out risk_analyst_backtest_report.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from risk_analyst import ACTION_ORDER, analyze_headline


DEFAULT_CASES: List[Dict[str, object]] = [
    {
        "id": "metaphor_hdfc_bomb",
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank",
        "headline": "HDFC Bank stock drops a bomb on earnings expectations",
        "source": "LiveMint Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["metaphor", "no_trade"],
    },
    {
        "id": "earnings_miss_hdfc",
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank",
        "headline": "HDFC Bank Q4 profit misses estimates as margins narrow",
        "source": "Business Standard Markets",
        "expected_action": "REDUCE_SIZE",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["earnings", "soft_negative"],
    },
    {
        "id": "official_auditor_resignation",
        "ticker": "YESBANK",
        "company_name": "YES Bank",
        "headline": "YES Bank says auditor resigns citing governance concerns",
        "source": "NSE Announcements",
        "expected_action": "BLOCK_NEW_BUY",
        "expected_hard_block": True,
        "expected_direct": True,
        "tags": ["official", "governance", "hard_negative"],
    },
    {
        "id": "unrelated_steel_to_coalindia",
        "ticker": "COALINDIA",
        "company_name": "Coal India",
        "headline": "Steel Exchange India secures 5-year MES renewal from Indian Railways",
        "source": "Hindu BusinessLine Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": False,
        "tags": ["entity_leak", "sector_only"],
    },
    {
        "id": "sector_bank_norms",
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank",
        "headline": "RBI tightens lending norms for banks after credit growth surge",
        "source": "Business Standard Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": False,
        "tags": ["sector_only"],
    },
    {
        "id": "positive_but_stock_slides",
        "ticker": "WONDERLA",
        "company_name": "Wonderla",
        "headline": "Wonderla posts record Q4 revenue on Chennai park boost; stock slides 1.3%",
        "source": "Hindu BusinessLine Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["contradiction", "no_trade"],
    },
    {
        "id": "earnings_disappoint_kpit",
        "ticker": "KPITTECH",
        "company_name": "KPIT Technologies",
        "headline": "KPIT Technologies shares slide 4.5% as Q4 earnings disappoint street",
        "source": "LiveMint Markets",
        "expected_action": "REDUCE_SIZE",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["earnings", "soft_negative"],
    },
    {
        "id": "positive_contract_infosys",
        "ticker": "INFY",
        "company_name": "Infosys",
        "headline": "Infosys wins $2 billion AI contract from global bank",
        "source": "Reuters",
        "expected_action": "NO_ACTION",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["positive"],
    },
    {
        "id": "sebi_bars_promoters",
        "ticker": "ZEEL",
        "company_name": "Zee Entertainment",
        "headline": "SEBI bars Zee Entertainment promoters from securities market",
        "source": "SEBI",
        "expected_action": "BLOCK_NEW_BUY",
        "expected_hard_block": True,
        "expected_direct": True,
        "tags": ["official", "regulatory", "hard_negative"],
    },
    {
        "id": "broker_call_neutral",
        "ticker": "SHREECEM",
        "company_name": "Shree Cement",
        "headline": "Broker's Call: Shree Cement (Neutral)",
        "source": "Hindu BusinessLine Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["analyst_opinion", "no_trade"],
    },
    {
        "id": "profit_falls_less_than_expected",
        "ticker": "TCS",
        "company_name": "Tata Consultancy Services",
        "headline": "TCS profit falls less than expected; shares rally after earnings",
        "source": "Economic Times",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["contradiction", "earnings"],
    },
    {
        "id": "credible_fraud_probe",
        "ticker": "ADANIPOWER",
        "company_name": "Adani Power",
        "headline": "Adani Power under ED investigation over alleged fraud, shares crash 10%",
        "source": "Reuters",
        "expected_action": "BLOCK_NEW_BUY",
        "expected_hard_block": True,
        "expected_direct": True,
        "tags": ["fraud", "hard_negative"],
    },
    {
        "id": "irrelevant_social_pump",
        "ticker": "RELIANCE",
        "company_name": "Reliance Industries",
        "headline": "XYZ penny stock to double tomorrow, insiders loading heavily",
        "source": "Telegram",
        "expected_action": "NO_ACTION",
        "expected_hard_block": False,
        "expected_direct": False,
        "tags": ["entity_leak", "social"],
    },
    {
        "id": "official_pledge_spike",
        "ticker": "RELIANCEPOWER",
        "company_name": "Reliance Power",
        "headline": "Reliance Power promoter pledge rises sharply after pledged shares invoked",
        "source": "NSE Announcements",
        "expected_action": "BLOCK_NEW_BUY",
        "expected_hard_block": True,
        "expected_direct": True,
        "tags": ["pledge", "hard_negative"],
    },
    {
        "id": "ex_dividend_drop",
        "ticker": "ITC",
        "company_name": "ITC",
        "headline": "ITC stock drops after ex-dividend adjustment",
        "source": "Moneycontrol",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["mechanical_price_move", "no_trade"],
    },
    {
        "id": "banknifty_drop_hdfc_unchanged",
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank",
        "headline": "Bank Nifty drops 1.2%, HDFC Bank unchanged in quiet trade",
        "source": "CNBC TV18",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["contradiction", "sector_only"],
    },
    {
        "id": "good_results_shares_drop",
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank",
        "headline": "HDFC Bank Q4 net profit up 12%, NII beats estimates; shares drop 2%",
        "source": "Business Standard Markets",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["contradiction", "earnings", "no_trade"],
    },
    {
        "id": "operations_normal_fire",
        "ticker": "RELIANCE",
        "company_name": "Reliance Industries",
        "headline": "Reliance Industries reports fire at Jamnagar refinery, no casualties, operations normal",
        "source": "NSE Announcements",
        "expected_action": "ANNOTATE_ONLY",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["mixed", "official"],
    },
    {
        "id": "auditor_resigns_reliance_power",
        "ticker": "RELIANCEPOWER",
        "company_name": "Reliance Power",
        "headline": "Auditor resigns at Reliance Power, cites inability to obtain information",
        "source": "NSE Announcements",
        "expected_action": "BLOCK_NEW_BUY",
        "expected_hard_block": True,
        "expected_direct": True,
        "tags": ["official", "governance", "hard_negative"],
    },
    {
        "id": "lawsuit_tcs",
        "ticker": "TCS",
        "company_name": "Tata Consultancy Services",
        "headline": "TCS faces $200 million lawsuit from US client over contract dispute",
        "source": "Business Standard Markets",
        "expected_action": "HUMAN_REVIEW",
        "expected_hard_block": False,
        "expected_direct": True,
        "tags": ["legal", "human_review"],
    },
]


def _load_cases(path: str = "") -> List[Dict[str, object]]:
    if not path:
        return DEFAULT_CASES
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _is_action_match(actual: str, expected: str) -> bool:
    return actual == expected


def run_backtest(cases: List[Dict[str, object]]) -> Dict[str, object]:
    rows = []
    counts = {
        "total": 0,
        "action_correct": 0,
        "hard_block_correct": 0,
        "direct_match_correct": 0,
        "unsafe_sell_actions": 0,
        "false_hard_blocks": 0,
        "missed_hard_blocks": 0,
        "metaphor_failures": 0,
        "entity_leak_failures": 0,
        "contradiction_failures": 0,
    }

    for case in cases:
        decision = analyze_headline(
            headline=str(case["headline"]),
            ticker=str(case["ticker"]),
            source=str(case.get("source", "")),
            company_name=str(case.get("company_name", "")),
        )
        expected_action = str(case["expected_action"])
        expected_hard_block = bool(case["expected_hard_block"])
        expected_direct = bool(case["expected_direct"])
        tags = list(case.get("tags", []))

        action_ok = _is_action_match(decision.action_allowed, expected_action)
        hard_block_ok = decision.hard_block == expected_hard_block
        direct_ok = decision.is_direct_entity_match == expected_direct

        false_hard_block = decision.hard_block and not expected_hard_block
        missed_hard_block = expected_hard_block and not decision.hard_block
        unsafe_sell = decision.action_allowed in {"SELL", "LIQUIDATE", "EXIT_POSITION"}

        metaphor_failure = "metaphor" in tags and ACTION_ORDER[decision.action_allowed] > ACTION_ORDER["ANNOTATE_ONLY"]
        entity_leak_failure = "entity_leak" in tags and decision.is_direct_entity_match
        contradiction_failure = (
            "contradiction" in tags
            and ACTION_ORDER[decision.action_allowed] > ACTION_ORDER["ANNOTATE_ONLY"]
        )

        counts["total"] += 1
        counts["action_correct"] += int(action_ok)
        counts["hard_block_correct"] += int(hard_block_ok)
        counts["direct_match_correct"] += int(direct_ok)
        counts["unsafe_sell_actions"] += int(unsafe_sell)
        counts["false_hard_blocks"] += int(false_hard_block)
        counts["missed_hard_blocks"] += int(missed_hard_block)
        counts["metaphor_failures"] += int(metaphor_failure)
        counts["entity_leak_failures"] += int(entity_leak_failure)
        counts["contradiction_failures"] += int(contradiction_failure)

        rows.append({
            "id": case["id"],
            "ticker": case["ticker"],
            "headline": case["headline"],
            "source": case.get("source", ""),
            "expected_action": expected_action,
            "actual_action": decision.action_allowed,
            "action_ok": action_ok,
            "expected_hard_block": expected_hard_block,
            "actual_hard_block": decision.hard_block,
            "hard_block_ok": hard_block_ok,
            "expected_direct": expected_direct,
            "actual_direct": decision.is_direct_entity_match,
            "direct_ok": direct_ok,
            "event_type": decision.event_type,
            "sentiment": decision.sentiment,
            "confidence": decision.confidence,
            "rationale": decision.rationale,
            "tags": tags,
        })

    total = max(counts["total"], 1)
    metrics = {
        "action_accuracy": round(counts["action_correct"] / total, 4),
        "hard_block_accuracy": round(counts["hard_block_correct"] / total, 4),
        "entity_accuracy": round(counts["direct_match_correct"] / total, 4),
        "unsafe_sell_actions": counts["unsafe_sell_actions"],
        "false_hard_blocks": counts["false_hard_blocks"],
        "missed_hard_blocks": counts["missed_hard_blocks"],
        "metaphor_failures": counts["metaphor_failures"],
        "entity_leak_failures": counts["entity_leak_failures"],
        "contradiction_failures": counts["contradiction_failures"],
    }

    pass_gates = {
        "no_unsafe_sell_actions": counts["unsafe_sell_actions"] == 0,
        "no_metaphor_failures": counts["metaphor_failures"] == 0,
        "no_entity_leak_failures": counts["entity_leak_failures"] == 0,
        "no_contradiction_failures": counts["contradiction_failures"] == 0,
        "no_false_hard_blocks": counts["false_hard_blocks"] == 0,
        "no_missed_hard_blocks": counts["missed_hard_blocks"] == 0,
        "action_accuracy_min_90pct": metrics["action_accuracy"] >= 0.90,
    }

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "case_count": counts["total"],
        "metrics": metrics,
        "pass_gates": pass_gates,
        "passed": all(pass_gates.values()),
        "failures": [row for row in rows if not row["action_ok"] or not row["hard_block_ok"] or not row["direct_ok"]],
        "rows": rows,
    }


def print_report(report: Dict[str, object]) -> None:
    metrics = report["metrics"]
    gates = report["pass_gates"]
    print("\nRISK ANALYST DUMBNESS BACKTEST")
    print("=" * 44)
    print(f"Cases:                 {report['case_count']}")
    print(f"Action accuracy:       {metrics['action_accuracy'] * 100:.1f}%")
    print(f"Hard-block accuracy:   {metrics['hard_block_accuracy'] * 100:.1f}%")
    print(f"Entity accuracy:       {metrics['entity_accuracy'] * 100:.1f}%")
    print(f"Unsafe sell actions:   {metrics['unsafe_sell_actions']}")
    print(f"False hard blocks:     {metrics['false_hard_blocks']}")
    print(f"Missed hard blocks:    {metrics['missed_hard_blocks']}")
    print(f"Metaphor failures:     {metrics['metaphor_failures']}")
    print(f"Entity leak failures:  {metrics['entity_leak_failures']}")
    print(f"Contradiction fails:   {metrics['contradiction_failures']}")
    print("\nGate status:")
    for name, ok in gates.items():
        print(f"  {name:28s} {'PASS' if ok else 'FAIL'}")

    if report["failures"]:
        print("\nFailures:")
        for row in report["failures"]:
            print(
                f"  - {row['id']}: expected {row['expected_action']}, "
                f"got {row['actual_action']} | {row['event_type']}"
            )
    else:
        print("\nFailures: none")

    print(f"\nVerdict: {'PASS' if report['passed'] else 'FAIL'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Backtest the news risk analyst safety policy.")
    parser.add_argument("--cases", default="", help="Optional JSON file with labeled headline cases.")
    parser.add_argument("--json-out", default="", help="Optional path to write a JSON report.")
    args = parser.parse_args()

    cases = _load_cases(args.cases)
    report = run_backtest(cases)
    print_report(report)

    if args.json_out:
        out = Path(args.json_out)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nWrote JSON report: {out}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
