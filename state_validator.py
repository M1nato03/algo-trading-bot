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
                "vault_balance": 50000.0,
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
        
        # Calculate realized P&L from trade history
        trade_history = state.get("trade_history", [])
        realized_pnl = sum(
            float(t.get("pnl", 0)) 
            for t in trade_history if "exit_price" in t or t.get("action") == "SELL"
        )
        
        # Validation: the recorded equity should roughly equal cash + market value
        expected_total = cash_balance + (market_value if market_value > 0 else deployed_capital)

        # `current_equity` is the INDEPENDENT figure this check exists to test
        # against. Pool A's paper_trades.json does not carry it (its keys are
        # cash / positions / trade_history / last_rebalance), so the old code
        # took total_capital == 0, overwrote it with expected_total, and then
        # compared expected_total to itself: variance 0, shrinkage check
        # `expected_total < total_capital - 500` always False, unconditional
        # PASS. A pool with no recorded equity was reported as verified.
        #
        # Absence of the number to check against is not a pass. Say so instead.
        capital_verifiable = "current_equity" in state and float(state.get("current_equity") or 0) > 0

        if capital_verifiable:
            variance = abs(total_capital - expected_total)
            variance_pct = (variance / total_capital * 100) if total_capital > 0 else 0
            # allow growth, flag capital going missing
            is_valid = not (expected_total < (total_capital - 500))
            note = ""
        else:
            total_capital = expected_total
            variance = 0.0
            variance_pct = 0.0
            is_valid = True          # cannot fail a check with nothing to check
            note = (f"{pool_name} has no recorded 'current_equity'; capital "
                    f"accounting is UNVERIFIED, not verified")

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
            "is_valid": is_valid,
            "capital_verifiable": capital_verifiable,
            "note": note,
        }
    
    def detect_orphaned_trades(self, state: dict, pool_name: str) -> List[dict]:
        """Find open positions that are malformed or inconsistent with capital.

        This read `state.get("trades", [])` and neither state file has a
        `trades` key — Pool A's is cash/positions/trade_history/last_rebalance,
        Pool B's adds current_equity/vault_balance. So the loop body never ran
        and this always returned []. Every check inside it was dead, in the
        stage marked critical=True. It also dereferenced `state["portfolio"]`,
        which does not exist either, so the first real trade would have raised
        KeyError rather than reporting an issue.

        Open positions live in `positions` (a dict keyed by ticker); completed
        trades live in `trade_history` (a list). Both are checked.
        """
        orphaned: List[dict] = []

        cash = float(state.get("cash", 0) or 0)
        recorded_equity = float(state.get("current_equity", 0) or 0)
        positions = state.get("positions", {}) or {}
        capital_ceiling = recorded_equity or (cash + sum(
            float(p.get("entry_price", p.get("avg_entry", 0)) or 0)
            * int(p.get("shares", p.get("total_shares", 0)) or 0)
            for p in positions.values() if isinstance(p, dict)
        ))

        for ticker, pos in positions.items():
            if not isinstance(pos, dict):
                orphaned.append({"trade_id": "UNKNOWN", "ticker": ticker,
                                 "issues": ["position record is not an object"]})
                continue
            issues = []

            # Universe membership is deliberately NOT an error here. Pool B's
            # real universe is the live NIFTY-200 fetch and approved_universe.json
            # (78 symbols, last written 2026-05-13) is only its fallback; Pool A
            # holds GOLDBEES/EBBETF0430 by design during defensive rotation. A
            # first pass flagged all three as orphaned, which is the gate crying
            # wolf — as useless as one that never fires. Structural corruption is
            # what this can actually judge.
            shares = int(pos.get("shares", pos.get("total_shares", 0)) or 0)
            entry = float(pos.get("entry_price", pos.get("avg_entry", 0)) or 0)
            entry_value = entry * shares
            if capital_ceiling and entry_value > capital_ceiling:
                issues.append(f"Position value Rs{entry_value:,.2f} exceeds "
                              f"capital Rs{capital_ceiling:,.2f}")

            if shares <= 0:
                issues.append("open position holds no shares")
            if entry <= 0:
                issues.append("open position has no entry price")
            if not (pos.get("entry_date") or pos.get("date")):
                issues.append("open position has no entry date")

            if issues:
                orphaned.append({"trade_id": pos.get("trade_id", "UNKNOWN"),
                                 "ticker": ticker, "issues": issues})

        # Pool A's history records key the instrument as `symbol`, Pool B's as
        # `ticker`. A first pass required `ticker` and flagged all 25 Pool A
        # records — the same wrong-key-name bug this function was written to fix,
        # committed again. Accept either.
        for i, trade in enumerate(state.get("trade_history", []) or []):
            if not isinstance(trade, dict):
                continue
            missing = [f for f in ("action", "date") if not trade.get(f)]
            if not (trade.get("ticker") or trade.get("symbol")):
                missing.append("ticker/symbol")
            if missing:
                orphaned.append({
                    "trade_id": trade.get("trade_id", f"history[{i}]"),
                    "ticker": trade.get("ticker") or trade.get("symbol") or "UNKNOWN",
                    "issues": [f"Missing fields: {', '.join(missing)}"],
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
        
        initial_vault = 50_000.0
        
        return {
            "vault_balance": vault_balance,
            "t3_positions_count": t3_count,
            "t3_total_value": t3_total_value,
            "closed_t3_trades_count": len(closed_t3_trades),
            "vault_valid": vault_valid,
            "is_depleted": vault_balance <= 0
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

        # `is_valid` was hardcoded True, so this could never say no. Blocking on
        # these checks would be wrong — they compare DERIVED display files
        # (dip_buyer_status.json, pool_b_analytics.json) against the source of
        # truth, and a stale dashboard file is not a trading hazard: the scanner
        # reads dip_buyer_trades.json directly. Halting a book because a display
        # file is old would be the wrong trade.
        #
        # But a hardcoded True reads as "state verified" when nothing was
        # verified. So it now reflects an actual check — the SOURCE's own
        # internal consistency — while display drift stays a warning, and the
        # returned dict says which is which.
        source_errors = []
        for tkr, pos in (positions or {}).items():
            if not isinstance(pos, dict):
                source_errors.append(f"{tkr}: position record is not an object")
                continue
            shares = pos.get("total_shares", 0) or 0
            tranche_sum = sum(int(pos.get(k, 0) or 0)
                              for k in ("shares_t1", "shares_t2", "shares_t3"))
            if tranche_sum and shares and tranche_sum != shares:
                source_errors.append(
                    f"{tkr}: total_shares {shares} != t1+t2+t3 {tranche_sum}")

        return {
            "source_open_positions": source_count,
            "status_open_positions": status_open,
            "analytics_open_trades": analytics_open,
            "source_symbols": source_symbols,
            "status_symbols": status_symbols,
            "warnings": warnings,
            "source_errors": source_errors,
            "checks": "source integrity gates; derived-file drift only warns",
            "is_valid": not source_errors,
        }
    
    def _generate_vault_warning(self, vault_balance: float, t3_positions: List[dict]) -> Optional[str]:
        """Generate contextual warnings for vault state"""
        if vault_balance < 0:
            return f"CRITICAL: Vault is NEGATIVE (₹{vault_balance:,.2f}) - Logic bug detected!"
        
        if vault_balance <= 0 and len(t3_positions) > 0:
            return "VAULT DEPLETED but T3 positions still open - Recharge mechanism needed!"
        
        if vault_balance < 10_000 and len(t3_positions) == 0:
            return f"Vault nearly depleted (₹{vault_balance:,.2f}) with no active T3 trades - Check recharge logic"

        # The state the book is ACTUALLY in, and the case this function did not
        # cover: nearly empty AND T3 rescues live. Once the balance falls under
        # MIN_TRADE_VALUE the next rescue cannot be funded at all, so the
        # facility is dead while the positions relying on it are still open.
        if vault_balance < 10_000 and len(t3_positions) > 0:
            return (f"Vault nearly depleted (₹{vault_balance:,.2f}) with "
                    f"{len(t3_positions)} T3 position(s) still open - the next "
                    f"rescue cannot be funded")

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

            # _generate_vault_warning has always existed and was never called, so
            # the emergency vault drained to Rs3,761 of Rs50,000 (92.5%) with
            # nothing saying so. Wire it in.
            t3_open = [p for p in (states["Pool B"].get("positions") or {}).values()
                       if isinstance(p, dict) and p.get("t3", False)]
            vault_warning = self._generate_vault_warning(
                float(states["Pool B"].get("vault_balance", 0) or 0), t3_open)
            if vault_warning:
                report["warnings"].append(vault_warning)

        # A pool with no independently recorded equity is UNVERIFIED, not
        # healthy. Surface it rather than letting silence read as a pass.
        for key, val in report["validations"].items():
            if isinstance(val, dict) and val.get("capital_verifiable") is False:
                report["warnings"].append(val.get("note") or f"{key}: capital UNVERIFIED")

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
