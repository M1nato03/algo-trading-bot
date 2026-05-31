import unittest

import pool_b_scanner as pool_b


class TestEmergencyVault(unittest.TestCase):
    """Pool B vault policy tests.

    Policy pinned by this test:
    - T1/new entries use standard cash only.
    - T2/T3 are add-tranches for existing positions only.
    - T2 may use vault support only inside the validated add-tranche path.
    - T3 uses the emergency vault and must never overdraw it.
    - Every executed tranche must satisfy the minimum meaningful trade value.
    - Diagnostic/report-only states cannot access Pool B capital.
    """

    def setUp(self):
        self._old_dry_run = pool_b.POOL_B_DRY_RUN
        self._old_router_ok = pool_b._ROUTER_OK
        self._old_notifier_ok = pool_b._NOTIFIER_OK
        self._old_log = pool_b.log
        self._old_hist_on_buy = pool_b._hist_on_buy
        self._old_hist_on_sell = pool_b._hist_on_sell

        pool_b.POOL_B_DRY_RUN = True
        pool_b._ROUTER_OK = False
        pool_b._NOTIFIER_OK = False
        pool_b.log = lambda *args, **kwargs: None
        pool_b._hist_on_buy = lambda *args, **kwargs: ""
        pool_b._hist_on_sell = lambda *args, **kwargs: None

        self.portfolio = {
            "cash": 200_000.0,
            "vault_balance": 50_000.0,
            "positions": {},
            "trade_history": [],
        }

    def tearDown(self):
        pool_b.POOL_B_DRY_RUN = self._old_dry_run
        pool_b._ROUTER_OK = self._old_router_ok
        pool_b._NOTIFIER_OK = self._old_notifier_ok
        pool_b.log = self._old_log
        pool_b._hist_on_buy = self._old_hist_on_buy
        pool_b._hist_on_sell = self._old_hist_on_sell

    def seed_t1_t2_position(self, ticker="TEST.NS", close=100.0):
        self.portfolio["positions"][ticker] = {
            "name": "TEST_CO",
            "ticker": ticker,
            "total_shares": 100,
            "avg_entry": close,
            "total_cost": 10_000.0,
            "t1": True,
            "t2": True,
            "t3": False,
            "shares_t1": 50,
            "shares_t2": 50,
            "shares_t3": 0,
            "entry_date": "2026-04-11",
            "days_above_sma": 0,
        }
        self.portfolio["trade_history"].append(
            {
                "action": "BUY",
                "ticker": ticker,
                "tranche": 1,
                "cost_incl_comm": 28_125.0,
            }
        )

    def test_t1_new_entry_cannot_use_vault(self):
        result = pool_b._buy_tranche(
            self.portfolio,
            "TEST.NS",
            "TEST_CO",
            1,
            100.0,
            115.0,
            30.0,
            "2026-04-11",
            std_cash=0.0,
            vault_cash=10_000.0,
        )

        self.assertFalse(result)
        self.assertNotIn("TEST.NS", self.portfolio["positions"])
        self.assertEqual(self.portfolio["vault_balance"], 50_000.0)

    def test_t1_new_entry_cannot_consume_vault_when_standard_cash_insufficient(self):
        self.portfolio["cash"] = 50_000.0
        self.portfolio["vault_balance"] = 50_000.0

        valid, reason, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 1, 100.0
        )

        self.assertFalse(valid)
        self.assertIn("Insufficient standard cash", reason)
        self.assertEqual(std_cash, 0.0)
        self.assertEqual(vault_cash, 0.0)

    def test_t2_vault_support_requires_existing_position_and_min_trade_value(self):
        self.seed_t1_t2_position(close=6_000.0)
        self.portfolio["positions"]["TEST.NS"]["t2"] = False
        self.portfolio["trade_history"][0]["cost_incl_comm"] = pool_b.SLOT_BUDGET

        valid, reason, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 2, 6_000.0
        )

        self.assertTrue(valid, reason)
        self.assertEqual(std_cash, 0.0)
        self.assertGreater(vault_cash, 0.0)
        self.assertGreaterEqual(vault_cash, 6_000.0 * 1.02)

    def test_t2_tiny_vault_topup_is_blocked_below_minimum_trade_value(self):
        self.seed_t1_t2_position(close=100.0)
        self.portfolio["positions"]["TEST.NS"]["t2"] = False
        self.portfolio["trade_history"][0]["cost_incl_comm"] = pool_b.SLOT_BUDGET

        valid, reason, _, _ = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 2, 100.0
        )

        self.assertFalse(valid)
        self.assertIn("below minimum meaningful value", reason)

    def test_t3_decrements_vault_for_existing_rescue_position(self):
        self.seed_t1_t2_position()
        initial_vault = self.portfolio["vault_balance"]
        valid, reason, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        self.assertTrue(valid, reason)

        result = pool_b._buy_tranche(
            self.portfolio,
            "TEST.NS",
            "TEST_CO",
            3,
            100.0,
            115.0,
            30.0,
            "2026-04-11",
            std_cash,
            vault_cash,
        )

        self.assertTrue(result)
        actual_vault = self.portfolio["vault_balance"]
        pos = self.portfolio["positions"]["TEST.NS"]
        self.assertLess(actual_vault, initial_vault)
        self.assertGreater(pos["vault_amount_used"], 0.0)
        self.assertAlmostEqual(actual_vault, initial_vault - pos["vault_amount_used"], places=2)
        self.assertGreaterEqual(actual_vault, 0.0)

    def test_vault_recharges_on_profitable_exit(self):
        self.seed_t1_t2_position()
        valid, _, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        self.assertTrue(valid)
        self.assertTrue(
            pool_b._buy_tranche(
                self.portfolio,
                "TEST.NS",
                "TEST_CO",
                3,
                100.0,
                115.0,
                30.0,
                "2026-04-11",
                std_cash,
                vault_cash,
            )
        )
        vault_after_buy = self.portfolio["vault_balance"]
        vault_used = self.portfolio["positions"]["TEST.NS"]["vault_amount_used"]

        pool_b._sell_position(self.portfolio, "TEST.NS", "TEST_CO", 120.0, "Profit Exit", "2026-04-11")

        actual_vault = self.portfolio["vault_balance"]
        self.assertAlmostEqual(actual_vault, min(50_000.0, vault_after_buy + vault_used), places=2)
        self.assertAlmostEqual(actual_vault, 50_000.0, places=2)

    def test_vault_not_recharged_on_loss(self):
        self.seed_t1_t2_position()
        valid, _, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        self.assertTrue(valid)
        self.assertTrue(
            pool_b._buy_tranche(
                self.portfolio,
                "TEST.NS",
                "TEST_CO",
                3,
                100.0,
                115.0,
                30.0,
                "2026-04-11",
                std_cash,
                vault_cash,
            )
        )
        vault_after_buy = self.portfolio["vault_balance"]

        pool_b._sell_position(self.portfolio, "TEST.NS", "TEST_CO", 80.0, "Stop Loss", "2026-04-11")

        self.assertAlmostEqual(self.portfolio["vault_balance"], vault_after_buy, places=2)

    def test_vault_depletion_blocks_t3(self):
        self.seed_t1_t2_position()
        self.portfolio["vault_balance"] = 0.0

        valid, reason, std_cash, vault_cash = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        result = pool_b._buy_tranche(
            self.portfolio,
            "TEST.NS",
            "TEST_CO",
            3,
            100.0,
            115.0,
            30.0,
            "2026-04-11",
            std_cash,
            vault_cash,
        )

        self.assertFalse(valid)
        self.assertIn("vault empty", reason)
        self.assertFalse(result)
        self.assertEqual(self.portfolio["vault_balance"], 0.0)

    def test_vault_balance_never_goes_negative(self):
        self.seed_t1_t2_position()
        result = pool_b._buy_tranche(
            self.portfolio,
            "TEST.NS",
            "TEST_CO",
            3,
            100.0,
            115.0,
            30.0,
            "2026-04-11",
            std_cash=0.0,
            vault_cash=60_000.0,
        )

        self.assertFalse(result)
        self.assertEqual(self.portfolio["vault_balance"], 50_000.0)

    def test_missing_or_corrupt_vault_state_fails_safely(self):
        self.seed_t1_t2_position()
        self.portfolio.pop("vault_balance")
        valid_missing, reason_missing, _, _ = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        self.assertFalse(valid_missing)
        self.assertIn("vault empty", reason_missing)

        self.portfolio["vault_balance"] = "not-a-number"
        valid_corrupt, reason_corrupt, _, _ = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )
        self.assertFalse(valid_corrupt)
        self.assertIn("vault empty", reason_corrupt)

    def test_diagnostic_or_report_only_state_cannot_access_vault(self):
        self.seed_t1_t2_position()
        self.portfolio["diagnostic_only"] = True
        valid, reason, _, _ = pool_b._validate_buy(
            self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0
        )

        self.assertFalse(valid)
        self.assertIn("diagnostic", reason.lower())


if __name__ == "__main__":
    unittest.main()
