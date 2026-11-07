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

from runtime_utils import configure_utf8, safe_load_json, safe_write_json

configure_utf8()

logger = logging.getLogger(__name__)

def _min_trade_value() -> float:
    """Pool B's minimum meaningful trade, imported late for the same reason."""
    try:
        from pool_b_scanner import MIN_TRADE_VALUE
        return float(MIN_TRADE_VALUE)
    except Exception:
        return 5_000.0


def _emergency_vault() -> float:
    """Pool B's own reserve constant, imported late.

    `pool_b_scanner` imports this module at module scope, so importing it back at
    module scope here is a cycle. Reading it inside the function keeps the single
    source of truth without one, and falls back to the documented value if the
    import is unavailable (a test importing this file alone, for instance).
    """
    try:
        from pool_b_scanner import EMERGENCY_VAULT
        return float(EMERGENCY_VAULT)
    except Exception:
        return 50_000.0


class StateValidator:
    """Validates consistency across all portfolio state files"""
    
    def __init__(self, base_path: str = "."):
        self.base_path = Path(base_path)
        self.pool_a_file = self.base_path / "paper_trades.json"
        self.pool_b_file = self.base_path / "dip_buyer_trades.json"
        self.pool_b_status_file = self.base_path / "dip_buyer_status.json"
        self.pool_b_analytics_file = self.base_path / "pool_b_analytics.json"
        
    def load_state_files(self) -> Dict[str, dict]:
        """Load all state files with error handling"""
        states = {}
        defaults = {
            "Pool A": {"cash": 500000.0, "positions": {}, "trade_history": []},
            "Pool B": {
                "current_equity": 500000.0,
                "cash": 500000.0,
                # Read the constant that documents this reserve rather than
                # a literal beside it. `state_validator` runs BEFORE
                # `pool_b_scanner` in the CI pipeline and creates the book
                # from these defaults, so `_fresh_portfolio` -- the function
                # that does read EMERGENCY_VAULT -- never runs on a fresh
                # book, and changing the constant changed nothing. The two
                # agree at Rs 50,000 today, so this is latent, not live; it
                # is here because a counterfactual measuring "what if the
                # vault were 3x larger" returned +0.00% with zero changed
                # trades, and the experiment had to be re-run.
                "vault_balance": _emergency_vault(),
                "positions": {},
                "trade_history": [],
            },
        }

        for name, filepath in [("Pool A", self.pool_a_file), ("Pool B", self.pool_b_file)]:
            try:
                existed = filepath.exists()
                states[name] = safe_load_json(filepath, defaults[name], create_if_missing=True)
                if existed:
                    logger.info(f"✅ {name} state loaded: {filepath}")
                else:
                    logger.warning(f"⚠️  {name} state file not found, created defaults")
            except Exception as e:
                logger.error(f"❌ {name} load failed: {e}")
                states[name] = defaults[name].copy()

        return states
    
    def validate_capital_accounting(self, state: dict, pool_name: str) -> Dict[str, any]:
        """Verify capital accounting integrity using actual JSON schema"""
        # Pool A uses 'cash', Pool B uses 'cash' + 'vault_balance'
        cash_balance = float(state.get("cash", 0))
        
        # Handle Pool B specific 'current_equity' or calculate it
        total_capital = float(state.get("current_equity", 0))
        
        # Positions are in 'positions' (dict) or 'trade_history' (list)
        positions = state.get("positions", {})
        
        # Calculate deployed capital and mark-to-market value from open positions
        deployed_capital = 0.0
        market_value = 0.0
        for ticker, pos in positions.items():
            shares = int(pos.get("shares", pos.get("total_shares", 0)))
            price = float(pos.get("entry_price", pos.get("avg_entry", 0)))
            current_price = float(pos.get("current_price", price) or price)
            deployed_capital += (shares * price)
            pos_market_value = pos.get("market_value")
            if pos_market_value in (None, 0):
                pos_market_value = shares * current_price
            market_value += float(pos_market_value or 0)

        # JAMBVANT J1 (2026-11-07): Pool B's BULL-sweep ETFs live in `sweep_etfs`, not in
        # `positions`; they are part of current_equity, so they are part of this check.
        for etf in (state.get("sweep_etfs") or {}).values():
            etf_shares = int(etf.get("shares", 0) or 0)
            etf_entry = float(etf.get("avg_entry", 0) or 0)
            etf_price = float(etf.get("current_price", etf_entry) or etf_entry)
            deployed_capital += etf_shares * etf_entry
            market_value += float(etf.get("market_value") or etf_shares * etf_price)

        # Calculate realized P&L from trade history
        trade_history = state.get("trade_history", [])
        realized_pnl = sum(
            float(t.get("pnl", 0)) 
            for t in trade_history if "exit_price" in t or t.get("action") == "SELL"
        )
        
        # Validation: total_capital should roughly equal cash + deployed
        # Note: In Pool B, current_equity often lags until next rebalance
        expected_total = cash_balance + (market_value if market_value > 0 else deployed_capital)
        
        if total_capital == 0:
            total_capital = expected_total
            
        variance = abs(total_capital - expected_total)
        variance_pct = (variance / total_capital * 100) if total_capital > 0 else 0
        
        # Validation: Capital should not disappear (be lower than starting/equity)
        # We allow for growth (expected_total > total_capital) but flag major shrinkage
        is_valid = True
        if expected_total < (total_capital - 500): # Flag if >₹500 missing
            is_valid = False
            
        return {
            "pool": pool_name,
            "total_capital": total_capital,
            "cash_balance": cash_balance,
            "deployed_capital": deployed_capital,
            "market_value": market_value,
            "realized_pnl": realized_pnl,
            "calculated_total": expected_total,
            "variance": variance,
            "variance_pct": variance_pct,
            "is_valid": is_valid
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
            universe = safe_load_json(universe_file, [], create_if_missing=False)
            clean_ticker = ticker.replace(".NS", "").replace(".BO", "").upper()

            if isinstance(universe, list):
                approved = universe
            elif isinstance(universe, dict):
                approved = universe.get("tickers", universe.get("symbols", []))
            else:
                approved = []

            approved_clean = {
                str(item).replace(".NS", "").replace(".BO", "").upper()
                for item in approved
            }
            return clean_ticker in approved_clean
        except Exception:
            return True  # Be lenient if universe file unavailable
    
    def validate_emergency_vault(self, state: dict) -> Dict[str, any]:
        """Special validation for Pool B Emergency Vault"""
        vault_balance = float(state.get("vault_balance", 0))
        
        # Check 1: Vault should never be negative
        vault_valid = vault_balance >= 0
        
        # Tranche tracking
        positions = state.get("positions", {})
        t3_total_value = 0.0
        t3_count = 0
        
        for tkr, pos in positions.items():
            if pos.get("t3", False):
                t3_count += 1
                t3_total_value += float(pos.get("total_cost", 0))
        
        # Recharge tracking - closed T3 trades in history
        trade_history = state.get("trade_history", [])
        closed_t3_trades = [t for t in trade_history 
                            if t.get("tranche") == 3 and t.get("action") == "SELL"]
        
        # This was `initial_vault = 50_000.0`, assigned and never used, so the
        # only test the vault ever faced was `vault_balance >= 0`. That is why the
        # reserve could drain 92.5% while every health check reported the book
        # healthy.
        initial_vault = float(state.get("initial_vault") or _emergency_vault())
        depleted_pct = (1 - vault_balance / initial_vault) if initial_vault else 0.0

        # "Non-zero" and "usable" are not the same thing. MIN_TRADE_VALUE is a
        # fixed rupee floor and the vault it guards is a balance that drains, so
        # below roughly Rs 5,100 the reserve still EXISTS and can no longer ACT --
        # the crash-rescue facility is present and inert. Reported as its own
        # state because nothing else in the system can see the difference.
        #
        # Reporting only. Do NOT pair this with enlarging the vault: that was
        # replayed at four sizes and lost 6% in-sample and 6.4% held out.
        min_trade = _min_trade_value()
        usable_floor = min_trade * 1.02          # 2% slippage on the fill estimate
        is_usable = vault_balance >= usable_floor

        return {
            "vault_balance": vault_balance,
            "initial_vault": initial_vault,
            "depleted_pct": round(depleted_pct, 4),
            "t3_positions_count": t3_count,
            "t3_total_value": t3_total_value,
            "closed_t3_trades_count": len(closed_t3_trades),
            "vault_valid": vault_valid,
            "is_depleted": vault_balance <= 0,
            "is_usable": is_usable,
            "usable_floor": round(usable_floor, 2),
            # present but inert -- the state that had no name before
            "is_present_but_unusable": (vault_balance > 0) and not is_usable,
        }

    def validate_pool_b_sync_state(self, state: dict) -> Dict[str, any]:
        """
        Check derived Pool B dashboard files against dip_buyer_trades.json.

        This is a warning-level sync check. Trading should not be blocked if
        the source-of-truth accounting is valid, but the warning makes stale
        dashboard/runtime files visible in Actions logs.
        """
        positions = state.get("positions", {})
        source_symbols = sorted(
            ticker
            for ticker, pos in positions.items()
            if isinstance(pos, dict) and pos.get("total_shares", 0) > 0
        )
        source_count = len(source_symbols)

        warnings = []
        status_open = None
        status_symbols = []
        analytics_open = None

        if self.pool_b_status_file.exists():
            status = safe_load_json(self.pool_b_status_file, {}, create_if_missing=False)
            status_open = int(status.get("open_positions", 0) or 0)
            status_symbols = sorted(
                pos.get("ticker", "")
                for pos in status.get("positions", [])
                if isinstance(pos, dict) and pos.get("ticker")
            )
            if status_open != source_count:
                warnings.append(
                    f"Pool B status open_positions={status_open}, source positions={source_count}"
                )
            if status_symbols and status_symbols != source_symbols:
                warnings.append("Pool B status symbols differ from dip_buyer_trades.json")

        if self.pool_b_analytics_file.exists():
            analytics = safe_load_json(self.pool_b_analytics_file, {}, create_if_missing=False)
            analytics_open = int(analytics.get("open_trades", 0) or 0)
            if analytics_open != source_count:
                warnings.append(
                    f"Pool B analytics open_trades={analytics_open}, source positions={source_count}"
                )

        return {
            "source_open_positions": source_count,
            "status_open_positions": status_open,
            "analytics_open_trades": analytics_open,
            "source_symbols": source_symbols,
            "status_symbols": status_symbols,
            "warnings": warnings,
            "is_valid": True,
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

            pool_b_sync = self.validate_pool_b_sync_state(states["Pool B"])
            report["validations"]["pool_b_sync"] = pool_b_sync
            if pool_b_sync.get("warnings"):
                report["warnings"].extend(pool_b_sync["warnings"])
            
            orphaned_b = self.detect_orphaned_trades(states["Pool B"], "Pool B")
            if orphaned_b:
                report["warnings"].extend([f"Pool B: {o['issues']}" for o in orphaned_b])
        
        # Determine overall status
        errors = [v for v in report["validations"].values() if "is_valid" in v and not v["is_valid"]]
        
        if errors:
            report["overall_status"] = "CRITICAL - Capital accounting mismatch detected!"
            report["errors"].append("Capital variance exceeds tolerance")
        elif report["warnings"]:
            report["overall_status"] = "WARNING - Minor issues detected"
        else:
            report["overall_status"] = "HEALTHY"
        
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
                print(f"     Emergency Vault:    ₹{vault['vault_balance']:,.2f}")
                print(f"     T3 Positions:       {vault['t3_positions_count']}")
                if vault.get("t3_total_value", 0) > 0:
                    print(f"     T3 Deployed:        ₹{vault['t3_total_value']:,.2f}")
        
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
        # Return True if status is HEALTHY or WARNING (allows trading with warnings)
        return report["overall_status"] in ["HEALTHY", "WARNING - Minor issues detected"]


# Convenience function for use in scanner scripts
def validate_state_before_trading(base_path: str = ".") -> bool:
    """Run validation and return True if trading can proceed"""
    validator = StateValidator(base_path)
    report = validator.generate_validation_report()
    
    # Print report to console (will show in GitHub Actions logs)
    is_healthy = validator.print_validation_report(report)
    
    # Save detailed report for debugging
    report_file = Path(base_path) / f"validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    safe_write_json(report_file, report)
    
    return is_healthy


if __name__ == "__main__":
    # Run standalone validation test
    validator = StateValidator()
    report = validator.generate_validation_report()
    validator.print_validation_report(report)
