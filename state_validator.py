"""
State Consistency Validator for Quant Sniper (v8)
Validates JSON state integrity before and after trading operations
"""

import sys
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import logging

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

logger = logging.getLogger(__name__)

class StateValidator:
    """Validates consistency across all portfolio state files"""
    
    def __init__(self, base_path: str = "."):
        self.base_path = Path(base_path)
        self.pool_a_file = self.base_path / "paper_trades.json"
        self.pool_b_file = self.base_path / "dip_buyer_trades.json"
        
    def load_state_files(self) -> Dict[str, dict]:
        """Load all state files with error handling"""
        states = {}
        
        for name, filepath in [("Pool A", self.pool_a_file), ("Pool B", self.pool_b_file)]:
            try:
                if filepath.exists():
                    with open(filepath, 'r') as f:
                        states[name] = json.load(f)
                    logger.info(f"✅ {name} state loaded: {filepath}")
                else:
                    states[name] = {"portfolio": {}, "trades": []}
                    logger.warning(f"⚠️  {name} state file not found, using defaults")
            except json.JSONDecodeError as e:
                logger.error(f"❌ {name} JSON corrupted! Error: {e}")
                states[name] = {"portfolio": {}, "trades": []}
                # Create backup of corrupted file
                backup_path = filepath.with_suffix('.corrupted.' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.json')
                Path(str(filepath)).rename(backup_path)
            except Exception as e:
                logger.error(f"❌ {name} load failed: {e}")
                states[name] = {"portfolio": {}, "trades": []}
        
        return states
    
    def validate_capital_accounting(self, state: dict, pool_name: str) -> Dict[str, any]:
        """Verify capital accounting integrity"""
        portfolio = state.get("portfolio", {})
        trades = state.get("trades", [])
        
        # Extract values
        total_capital = float(portfolio.get("total_capital", 0))
        cash_balance = float(portfolio.get("cash", 0))
        
        # Calculate deployed capital from open positions
        deployed_capital = 0.0
        for trade in trades:
            if trade.get("status") == "OPEN":
                entry_value = float(trade.get("entry_price", 0)) * int(trade.get("quantity", 0))
                deployed_capital += entry_value
        
        # Calculate realized P&L from closed trades
        realized_pnl = sum(
            float(t.get("realized_pnl", 0)) 
            for t in trades if t.get("status") == "CLOSED"
        )
        
        # Validation: total_capital should equal cash + deployed + realized_pnl (approximately)
        # Allow small tolerance for floating point and commission rounding
        expected_total = cash_balance + deployed_capital + realized_pnl
        variance = abs(total_capital - expected_total)
        variance_pct = (variance / total_capital * 100) if total_capital > 0 else 0
        
        return {
            "pool": pool_name,
            "total_capital": total_capital,
            "cash_balance": cash_balance,
            "deployed_capital": deployed_capital,
            "realized_pnl": realized_pnl,
            "calculated_total": expected_total,
            "variance": variance,
            "variance_pct": variance_pct,
            "is_valid": variance < 10.0 or variance_pct < 0.1  # Allow ₹10 tolerance
        }
    
    def detect_orphaned_trades(self, state: dict, pool_name: str) -> List[dict]:
        """Find trades that exist in one file but referenced incorrectly"""
        orphaned = []
        trades = state.get("trades", [])
        
        for trade in trades:
            issues = []
            
            # Check 1: Trade references non-existent ticker in universe
            if "ticker" in trade and not self._is_ticker_valid(trade["ticker"]):
                issues.append(f"Ticker {trade['ticker']} not in approved universe")
            
            # Check 2: Position quantity mismatch with cash accounting
            if trade.get("status") == "OPEN":
                entry_value = float(trade.get("entry_price", 0)) * int(trade.get("quantity", 0))
                if entry_value > float(state["portfolio"].get("total_capital", 100000)):
                    issues.append(f"Position value ₹{entry_value:,.2f} exceeds total capital")
            
            # Check 3: Missing required fields
            required_fields = ["ticker", "entry_price", "quantity", "status", "entry_date"]
            missing = [f for f in required_fields if f not in trade]
            if missing:
                issues.append(f"Missing fields: {', '.join(missing)}")
            
            if issues:
                orphaned.append({
                    "trade_id": trade.get("trade_id", "UNKNOWN"),
                    "ticker": trade.get("ticker", "UNKNOWN"),
                    "issues": issues
                })
        
        return orphaned
    
    def _is_ticker_valid(self, ticker: str) -> bool:
        """Check if ticker exists in approved universe"""
        universe_file = self.base_path / "approved_universe.json"
        try:
            with open(universe_file) as f:
                universe = json.load(f)
            return ticker in universe.get("tickers", [])
        except:
            return True  # Be lenient if universe file unavailable
    
    def validate_emergency_vault(self, state: dict) -> Dict[str, any]:
        """Special validation for Pool B Emergency Vault"""
        portfolio = state.get("portfolio", {})
        
        vault_balance = float(portfolio.get("vault_balance", 0))
        standard_capital = float(portfolio.get("standard_capital", 0))
        
        # Check 1: Vault should never be negative
        vault_valid = vault_balance >= 0
        
        # Check 2: T3 positions should only use vault funds
        t3_positions = [t for t in state.get("trades", []) 
                        if t.get("tranche") == "T3" and t.get("status") == "OPEN"]
        
        t3_total_value = sum(
            float(t.get("entry_price", 0)) * int(t.get("quantity", 0))
            for t in t3_positions
        )
        
        # Check 3: Vault depletion tracking
        vault_used_by_t3 = sum(
            float(t.get("vault_amount_used", 0))
            for t in t3_positions
        )
        
        # Check 4: Recharge tracking - closed T3 trades should return funds to vault
        closed_t3_trades = [t for t in state.get("trades", []) 
                            if t.get("tranche") == "T3" and t.get("status") == "CLOSED"]
        
        initial_vault = 50_000.0
        expected_vault = initial_vault - vault_used_by_t3
        
        return {
            "vault_balance": vault_balance,
            "standard_capital": standard_capital,
            "t3_positions_count": len(t3_positions),
            "t3_total_value": t3_total_value,
            "closed_t3_trades_count": len(closed_t3_trades),
            "vault_used_by_open_t3": vault_used_by_t3,
            "expected_vault_balance": expected_vault,
            "vault_variance": abs(vault_balance - expected_vault),
            "vault_valid": vault_valid,
            "is_depleted": vault_balance <= 0,
            "warning": self._generate_vault_warning(vault_balance, t3_positions)
        }
    
    def _generate_vault_warning(self, vault_balance: float, t3_positions: List[dict]) -> Optional[str]:
        """Generate contextual warnings for vault state"""
        if vault_balance < 0:
            return f"CRITICAL: Vault is NEGATIVE (₹{vault_balance:,.2f}) - Logic bug detected!"
        
        if vault_balance <= 0 and len(t3_positions) > 0:
            return "VAULT DEPLETED but T3 positions still open - Recharge mechanism needed!"
        
        if vault_balance < 10_000 and len(t3_positions) == 0:
            return f"Vault nearly depleted (₹{vault_balance:,.2f}) with no active T3 trades - Check recharge logic"
        
        return None
    
    def generate_validation_report(self) -> Dict[str, any]:
        """Run all validations and generate comprehensive report"""
        states = self.load_state_files()
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "validations": {},
            "overall_status": "HEALTHY",
            "warnings": [],
            "errors": []
        }
        
        # Validate Pool A (paper_trades.json)
        if "Pool A" in states:
            pool_a_validation = self.validate_capital_accounting(states["Pool A"], "Pool A")
            report["validations"]["pool_a"] = pool_a_validation
            
            orphaned_a = self.detect_orphaned_trades(states["Pool A"], "Pool A")
            if orphaned_a:
                report["warnings"].extend([f"Pool A: {o['issues']}" for o in orphaned_a])
        
        # Validate Pool B (dip_buyer_trades.json)
        if "Pool B" in states:
            pool_b_validation = self.validate_capital_accounting(states["Pool B"], "Pool B")
            report["validations"]["pool_b"] = pool_b_validation
            
            vault_validation = self.validate_emergency_vault(states["Pool B"])
            report["validations"]["pool_b_vault"] = vault_validation
            
            orphaned_b = self.detect_orphaned_trades(states["Pool B"], "Pool B")
            if orphaned_b:
                report["warnings"].extend([f"Pool B: {o['issues']}" for o in orphaned_b])
        
        # Determine overall status
        has_errors = any(
            not v.get("is_valid", True) 
            for v in report["validations"].values() 
            if "is_valid" in v
        )
        
        if has_errors:
            report["overall_status"] = "CRITICAL - Capital accounting mismatch detected!"
            report["errors"].append("Capital variance exceeds tolerance")
        elif report["warnings"]:
            report["overall_status"] = "WARNING - Issues detected but trading can proceed"
        
        return report
    
    def print_validation_report(self, report: Dict[str, any]):
        """Pretty-print validation report to console"""
        print("\n" + "=" * 70)
        print("📊 STATE CONSISTENCY VALIDATION REPORT")
        print("=" * 70)
        print(f"Timestamp: {report['timestamp']}")
        print(f"Status:    {report['overall_status']}")
        print("-" * 70)
        
        # Pool A Summary
        if "pool_a" in report["validations"]:
            v = report["validations"]["pool_a"]
            status_icon = "✅" if v.get("is_valid", True) else "❌"
            print(f"\n{status_icon}  POOL A (Momentum)")
            print(f"     Total Capital:    ₹{v['total_capital']:,.2f}")
            print(f"     Cash Balance:     ₹{v['cash_balance']:,.2f}")
            print(f"     Deployed Capital: ₹{v['deployed_capital']:,.2f}")
            print(f"     Realized P&L:     ₹{v['realized_pnl']:,.2f}")
            if not v.get("is_valid", True):
                print(f"     ⚠️  Variance: ₹{v['variance']:,.2f} ({v['variance_pct']:.2f}%)")
        
        # Pool B Summary
        if "pool_b" in report["validations"]:
            v = report["validations"]["pool_b"]
            status_icon = "✅" if v.get("is_valid", True) else "❌"
            print(f"\n{status_icon}  POOL B (Mean Reversion)")
            print(f"     Total Capital:    ₹{v['total_capital']:,.2f}")
            print(f"     Cash Balance:     ₹{v['cash_balance']:,.2f}")
            print(f"     Deployed Capital: ₹{v['deployed_capital']:,.2f}")
            
            # Vault details
            if "pool_b_vault" in report["validations"]:
                vault = report["validations"]["pool_b_vault"]
                print(f"     Standard Capital:   ₹{vault['standard_capital']:,.2f}")
                print(f"     Emergency Vault:    ₹{vault['vault_balance']:,.2f}")
                print(f"     T3 Positions:       {vault['t3_positions_count']}")
        
        # Warnings and Errors
        if report["warnings"]:
            print("\n⚠️  WARNINGS:")
            for w in report["warnings"]:
                print(f"     • {w}")
        
        if report["errors"]:
            print("\n❌ ERRORS (Trading ABORTED):")
            for e in report["errors"]:
                print(f"     • {e}")
        
        print("=" * 70)
        return report["overall_status"] == "HEALTHY"


# Convenience function for use in scanner scripts
def validate_state_before_trading(base_path: str = ".") -> bool:
    """Run validation and return True if trading can proceed"""
    validator = StateValidator(base_path)
    report = validator.generate_validation_report()
    
    # Print report to console (will show in GitHub Actions logs)
    is_healthy = validator.print_validation_report(report)
    
    # Save detailed report for debugging
    report_file = Path(base_path) / f"validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    return is_healthy


if __name__ == "__main__":
    # Run standalone validation test
    validator = StateValidator()
    report = validator.generate_validation_report()
    validator.print_validation_report(report)
