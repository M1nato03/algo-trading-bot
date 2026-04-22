import unittest
from pool_b_scanner import _buy_tranche, _sell_position

class TestEmergencyVault(unittest.TestCase):
    
    def setUp(self):
        # Create a mock functional portfolio state
        self.portfolio = {
            "cash": 200_000.0,
            "vault_balance": 50_000.0,
            "positions": {},
            "trade_history": []
        }
    
    def test_vault_decrements_on_t3_entry(self):
        """Verify vault is decremented and amount is recorded when T3 position opened"""
        initial_vault = self.portfolio["vault_balance"]
        
        # Simulate T3 entry for a new stock bypassing T1/T2 checks for testing
        _buy_tranche(self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0, 115.0, 30.0, "2026-04-11")
        
        actual_vault = self.portfolio["vault_balance"]
        pos = self.portfolio["positions"]["TEST.NS"]
        
        # Checking that vault_balance went down and vault_amount_used is recorded
        self.assertLess(actual_vault, initial_vault)
        self.assertAlmostEqual(actual_vault, initial_vault - pos["vault_amount_used"], places=2)
    
    def test_vault_recharges_on_profitable_exit(self):
        """Verify vault recharges when T3 exits profitably"""
        _buy_tranche(self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0, 115.0, 30.0, "2026-04-11")
        
        vault_after_buy = self.portfolio["vault_balance"]
        pos = self.portfolio["positions"]["TEST.NS"]
        vault_used = pos["vault_amount_used"]
        
        # Exit at profit (₹120)
        _sell_position(self.portfolio, "TEST.NS", "TEST_CO", 120.0, "Profit Exit", "2026-04-11")
        
        actual_vault = self.portfolio["vault_balance"]
        self.assertAlmostEqual(actual_vault, vault_after_buy + vault_used, places=2)
        # Should be capped at 50,000.
        self.assertAlmostEqual(actual_vault, 50_000.0, places=2)
    
    def test_vault_not_recharged_on_loss(self):
        """Verify vault does NOT recharge when T3 exits at loss"""
        _buy_tranche(self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0, 115.0, 30.0, "2026-04-11")
        
        vault_after_buy = self.portfolio["vault_balance"]
        
        # Exit at loss (₹80)
        _sell_position(self.portfolio, "TEST.NS", "TEST_CO", 80.0, "Stop Loss", "2026-04-11")
        
        actual_vault = self.portfolio["vault_balance"]
        
        # Vault balance should remain at the depleted level
        self.assertAlmostEqual(actual_vault, vault_after_buy, places=2)
    
    def test_vault_depletion_blocks_new_t3(self):
        """Verify new T3 entries blocked when vault depleted"""
        self.portfolio["vault_balance"] = 0.0  # Zero balance
        
        result = _buy_tranche(self.portfolio, "TEST.NS", "TEST_CO", 3, 100.0, 115.0, 30.0, "2026-04-11")
        
        self.assertFalse(result)  # Entry blocked due to insufficient vault

if __name__ == "__main__":
    unittest.main()
