"""
kite_executor.py — Zerodha Kite Connect Broker Hook
════════════════════════════════════════════════════
Lazy-authenticated broker for Pool B live execution.
Authentication happens ONCE on the first method call, then is cached
via self._is_authenticated for the remainder of the session.

SAFETY: LIVE_TRADING = False prevents any real order from firing.
"""

import os
import json
import logging
from dotenv import load_dotenv

from runtime_utils import configure_utf8, live_trading_enabled

try:
    from kiteconnect import KiteConnect
except ImportError:
    KiteConnect = None

configure_utf8()
load_dotenv()

# ── THE ULTIMATE SAFETY SWITCH ──────────────────────────────────────────────
# Flip to True ONLY when you are ready to send real money orders to Zerodha.
LIVE_TRADING = live_trading_enabled()


class KiteBroker:
    """
    Zerodha Kite Connect integration hook.
    Authenticates lazily — only on the FIRST call to any public method.
    All subsequent calls reuse the cached session.
    """

    def __init__(self):
        # Credentials loaded from .env (never hardcoded)
        self.api_key      = os.environ.get("KITE_API_KEY", "")
        self.api_secret   = os.environ.get("KITE_API_SECRET", "")
        self.access_token = os.environ.get("KITE_ACCESS_TOKEN", "")

        # Internal state — authentication is deferred until first use
        self._kite: object = None
        self._is_authenticated: bool = False

    def _ensure_authenticated(self) -> bool:
        """
        Lazy authentication gate.
        Returns True if the session is live-ready, False otherwise.
        Called internally before every SDK operation — but only does
        real work on the FIRST invocation.
        """
        # ── Fast path: already authenticated this session ──
        if self._is_authenticated and self._kite is not None:
            return True

        # ── First-time authentication ──
        print("📡 [KITE BROKER] First-time authentication requested.")

        if not KiteConnect:
            print("  ⚠️  kiteconnect SDK not installed (pip install kiteconnect). Operating in simulation mode.")
            return False

        if not self.api_key or not self.access_token:
            print("  ⚠️  Missing KITE_API_KEY or KITE_ACCESS_TOKEN in .env. Operating in simulation mode.")
            return False

        try:
            self._kite = KiteConnect(api_key=self.api_key)
            self._kite.set_access_token(self.access_token)
            self._is_authenticated = True
            print("  ✅ [KITE BROKER] Authenticated successfully. Session cached.")
            return True
        except Exception as e:
            print(f"  ❌ Kite Auth Error: {e}")
            self._kite = None
            self._is_authenticated = False
            return False

    # ── Public Methods ───────────────────────────────────────────────────────

    def get_positions(self) -> dict:
        """Fetch current live positions from Zerodha."""
        if not self._ensure_authenticated():
            return {"net": []}

        try:
            return self._kite.positions()
        except Exception as e:
            print(f"  ❌ Failed to fetch positions: {e}")
            return {"net": []}

    def place_order(
        self,
        symbol: str,
        qty: int,
        transaction_type: str,
        product: str = "CNC",
        price: float = None,
    ) -> str | None:
        """
        Place an order via Zerodha Kite.
        transaction_type: 'BUY' or 'SELL'
        product: 'CNC' (Delivery) or 'MIS' (Intraday)
        price: Limit price (None → MARKET order)
        """
        order_type = "LIMIT" if price else "MARKET"
        price_str  = f" @ ₹{price:.2f}" if price else ""

        # Build the exact payload Kite expects
        payload = {
            "tradingsymbol":   symbol,
            "exchange":        "NSE",
            "transaction_type": transaction_type,
            "quantity":        qty,
            "order_type":      order_type,
            "product":         product,
            "variety":         "regular",
        }
        if price:
            payload["price"] = price

        # Always print the payload for auditability
        print(f"\n  ⚡ [ZERODHA KITE] PREPARED PAYLOAD:")
        print(json.dumps(payload, indent=2))

        # ── SAFETY SWITCH: block live execution if disabled ──
        if not LIVE_TRADING:
            print(f"  🛑 [SAFETY SWITCH] LIVE_TRADING is False. Order NOT sent.")
            print(f"  ⚡ [ZERODHA KITE] SIMULATED: {transaction_type} {qty} shares of {symbol} | {order_type} | {product}{price_str}")
            return "simulated_order_id_00000"

        # ── Authenticate (once per session) before firing ──
        if not self._ensure_authenticated():
            print(f"  ❌ Broker not connected. Cannot execute live order.")
            return None

        try:
            order_id = self._kite.place_order(**payload)
            print(f"  ✅ [ZERODHA KITE] LIVE ORDER CONFIRMED: {transaction_type} {qty} of {symbol} | OrderID: {order_id}")
            return order_id
        except Exception as e:
            print(f"  ❌ Kite Order Execution Failed: {e}")
            return None
