import unittest

from risk_analyst import ACTION_ORDER, analyze_headline
from risk_analyst_backtest import DEFAULT_CASES, run_backtest


class RiskAnalystPolicyTests(unittest.TestCase):
    def test_adversarial_suite_passes(self):
        report = run_backtest(DEFAULT_CASES)
        self.assertTrue(report["passed"], report["failures"])

    def test_metaphor_cannot_escalate_past_annotation(self):
        decision = analyze_headline(
            "HDFC Bank stock drops a bomb on earnings expectations",
            ticker="HDFCBANK",
            source="LiveMint Markets",
            company_name="HDFC Bank",
        )
        self.assertLessEqual(
            ACTION_ORDER[decision.action_allowed],
            ACTION_ORDER["ANNOTATE_ONLY"],
        )
        self.assertFalse(decision.hard_block)

    def test_unrelated_sector_news_cannot_be_stock_specific(self):
        decision = analyze_headline(
            "Steel Exchange India secures 5-year MES renewal from Indian Railways",
            ticker="COALINDIA",
            source="Hindu BusinessLine Markets",
            company_name="Coal India",
        )
        self.assertFalse(decision.is_direct_entity_match)
        self.assertFalse(decision.hard_block)

    def test_official_severe_event_blocks_new_buys_only(self):
        decision = analyze_headline(
            "Auditor resigns at Reliance Power, cites inability to obtain information",
            ticker="RELIANCEPOWER",
            source="NSE Announcements",
            company_name="Reliance Power",
        )
        self.assertEqual(decision.action_allowed, "BLOCK_NEW_BUY")
        self.assertTrue(decision.hard_block)
        self.assertNotIn(decision.action_allowed, {"SELL", "LIQUIDATE", "EXIT_POSITION"})


if __name__ == "__main__":
    unittest.main()
