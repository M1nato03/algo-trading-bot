"""
execution_router.py — Quant Sniper Dummy Broker Integration
════════════════════════════════════════════════════════════
Translates internal system signals (symbol, action, quantity, price)
into the exact JSON schema required by the Zerodha Kite Connect
`place_order` API.

In DUMMY mode (current): logs are saved to dummy_broker_logs.json
instead of hitting the live exchange. This makes it a zero-risk
dry run that validates the entire order pipeline before going live.

When you are ready to go live, replace the _log_order() call
with kite.place_order(...) using the same payload dict.

Zerodha Kite Connect docs reference:
  https://kite.trade/docs/connect/v3/orders/
"""

import os
import time
from datetime import datetime

# Cross-process file locking. This imported `msvcrt` unconditionally, and msvcrt
# does not exist on Linux — so on the GitHub Actions runner the whole module
# failed to import, `pool_b_scanner`'s `except ImportError` at :69 set
# `_ROUTER_OK = False`, and `dummy_broker_logs.json` was never written by a
# scheduled run. The dashboard blotter it feeds has been frozen at whatever the
# last LOCAL run produced since 2026-07-30.
try:                                    # Windows
    import msvcrt

    def _lock(fh):
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(fh):
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
except ImportError:                     # POSIX
    import fcntl

    def _lock(fh):
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(fh):
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

from runtime_utils import configure_utf8, live_trading_enabled, safe_load_json, safe_write_json

configure_utf8()

# ── Config ─────────────────────────────────────────────────────
SCRIPT_DIR       = os.path.dirname(os.path.abspath(__file__))
DUMMY_LOG_FILE   = os.path.join(SCRIPT_DIR, "dummy_broker_logs.json")
LOCK_FILE        = DUMMY_LOG_FILE + ".lock"
_LOCK_RETRIES    = 10          # max attempts to acquire the lock
_LOCK_WAIT_SEC   = 0.3         # pause between retries

# Kite Connect constants
EXCHANGE    = "NSE"
PRODUCT     = "CNC"     # Cash and Carry (Delivery)
VALIDITY    = "DAY"


# ── Internal logger ────────────────────────────────────────────

def _load_logs() -> list:
    """Load existing log entries from dummy_broker_logs.json."""
    data = safe_load_json(DUMMY_LOG_FILE, {"orders": []}, create_if_missing=True)
    # Support both old list format and new wrapped format
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("orders", [])
    return []


def _save_logs(orders: list) -> None:
    """Atomically write the orders list back to disk."""
    safe_write_json(DUMMY_LOG_FILE, {"orders": orders})


def _log_order(payload: dict) -> None:
    """
    Append a timestamped order payload to dummy_broker_logs.json.

    HOTFIX H4 — Uses a cross-process file lock (msvcrt on Windows, fcntl on
    POSIX) so overlapping scheduled runs cannot clobber the log file.
    """
    lock_fh = None
    locked  = False
    try:
        # Acquire an exclusive lock with retries
        lock_fh = open(LOCK_FILE, "w")
        for attempt in range(_LOCK_RETRIES):
            try:
                _lock(lock_fh)
                locked = True
                break
            except (IOError, OSError):
                time.sleep(_LOCK_WAIT_SEC)

        if not locked:
            print("  ⚠️  [HOTFIX H4] Could not acquire log lock — writing anyway (best effort)")

        # Critical section: read → append → atomic write
        orders = _load_logs()
        entry  = {
            "timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status":      "DUMMY_LOGGED",   # would be 'LIVE' in production
            "order":       payload,
        }
        orders.append(entry)
        _save_logs(orders)

    finally:
        # Release the lock
        if lock_fh is not None:
            if locked:
                try:
                    _unlock(lock_fh)
                except (IOError, OSError):
                    pass
            lock_fh.close()


# ── Public API ─────────────────────────────────────────────────

def route_dummy_order(
    symbol:      str,
    action:      str,
    quantity:    int,
    price_type:  str  = "MARKET",
    price:       float = 0.0,
) -> dict:
    """
    Translate an internal signal into a Zerodha Kite Connect
    `place_order` compatible payload, then log it locally.

    Parameters
    ----------
    symbol      : Stock ticker WITHOUT .NS/.BO suffix  (e.g. "RELIANCE")
    action      : "BUY" or "SELL"
    quantity    : Integer number of shares
    price_type  : "MARKET" (default) or "LIMIT"
    price       : Limit price (only meaningful when price_type="LIMIT")

    Returns
    -------
    dict : The Kite-compatible order payload that was logged.
           Caller may inspect it for verification.

    Usage
    -----
    >>> route_dummy_order("RELIANCE", "BUY", 10)
    >>> route_dummy_order("TCS", "SELL", 5, price_type="LIMIT", price=3800.0)
    """
    # ── Sanitise inputs ────────────────────────────────────────
    # Strip any exchange suffixes so the symbol is always clean
    clean_symbol = (
        symbol
        .replace(".NS", "")
        .replace(".BO", "")
        .strip()
        .upper()
    )

    action_upper = action.strip().upper()
    if action_upper not in ("BUY", "SELL"):
        raise ValueError(f"route_dummy_order: action must be 'BUY' or 'SELL', got '{action}'")

    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError(f"route_dummy_order: quantity must be > 0, got {quantity}")

    # Determine order type from price_type argument and price value
    if price_type.upper() == "LIMIT" or price > 0.0:
        order_type = "LIMIT"
    else:
        order_type = "MARKET"

    # ── Build Kite Connect payload ─────────────────────────────
    # Field names match kite.place_order() kwargs exactly so this dict
    # can be unpacked directly: kite.place_order(**payload)
    payload = {
        "exchange":          EXCHANGE,
        "tradingsymbol":     clean_symbol,
        "transaction_type":  action_upper,         # "BUY" | "SELL"
        "order_type":        order_type,            # "MARKET" | "LIMIT"
        "quantity":          quantity,
        "price":             round(price, 2) if order_type == "LIMIT" else 0,
        "product":           PRODUCT,               # "CNC"
        "validity":          VALIDITY,              # "DAY"
    }

    # ── Log locally (dummy mode) ───────────────────────────────
    _log_order(payload)

    # ── Execute via KiteBroker only when live trading is explicitly armed ──
    if live_trading_enabled():
        try:
            from kite_executor import KiteBroker
            # Instantiate lazily inside the router, which ensures symmetry across Buy/Sell
            kite = KiteBroker()
            kite.place_order(
                symbol=clean_symbol,
                qty=quantity,
                transaction_type=action_upper,
                product=PRODUCT,
                price=price,
            )
        except ImportError:
            print("  [KITE_EXECUTOR] kite_executor import failed. Order remains dummy-logged only.")
        except Exception as e:
            print(f"  [KITE_EXECUTOR] Failed to process {action_upper} for {clean_symbol}: {e}")
    else:
        print("  [SAFETY] TRADING_MODE is paper or live flag is disabled. Order not sent to broker.")

    # ── Console confirmation ───────────────────────────────────
    price_str = f" @ ₹{price:.2f}" if order_type == "LIMIT" else " (MARKET)"
    print(
        f"  🧾 [DUMMY BROKER] {action_upper:4s} {clean_symbol:15s} "
        f"× {quantity:6d} sh{price_str} | {order_type} | {PRODUCT} | Logged ✅"
    )

    return payload
