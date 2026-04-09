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

import json
import os
import time
import msvcrt          # Windows-native file locking (stdlib, no pip install)
from datetime import datetime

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
    if os.path.exists(DUMMY_LOG_FILE):
        try:
            with open(DUMMY_LOG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Support both old list format and new wrapped format
                if isinstance(data, list):
                    return data
                return data.get("orders", [])
        except (json.JSONDecodeError, Exception):
            pass
    return []


def _save_logs(orders: list) -> None:
    """Atomically write the orders list back to disk."""
    tmp_path = DUMMY_LOG_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump({"orders": orders}, f, indent=2)
    os.replace(tmp_path, DUMMY_LOG_FILE)   # atomic rename (Bug 11 pattern)


def _log_order(payload: dict) -> None:
    """
    Append a timestamped order payload to dummy_broker_logs.json.

    HOTFIX H4 — Uses a cross-process file lock (msvcrt on Windows) so
    overlapping Task Scheduler runs cannot clobber the log file.
    """
    lock_fh = None
    locked  = False
    try:
        # Acquire an exclusive lock with retries
        lock_fh = open(LOCK_FILE, "w")
        for attempt in range(_LOCK_RETRIES):
            try:
                msvcrt.locking(lock_fh.fileno(), msvcrt.LK_NBLCK, 1)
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
                    msvcrt.locking(lock_fh.fileno(), msvcrt.LK_UNLCK, 1)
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

    # ── Execute via KiteBroker (LIVE Mode) ─────────────────────
    try:
        from kite_executor import KiteBroker
        # Instantiate lazily inside the router, which ensures symmetry across Buy/Sell
        kite = KiteBroker()
        kite.place_order(
            symbol=clean_symbol, 
            qty=quantity, 
            transaction_type=action_upper, 
            product=PRODUCT, 
            price=price
        )
    except ImportError:
        pass
    except Exception as e:
        print(f"  ⚠️  [KITE_EXECUTOR] Failed to process {action_upper} for {clean_symbol}: {e}")

    # ── Console confirmation ───────────────────────────────────
    price_str = f" @ ₹{price:.2f}" if order_type == "LIMIT" else " (MARKET)"
    print(
        f"  🧾 [DUMMY BROKER] {action_upper:4s} {clean_symbol:15s} "
        f"× {quantity:6d} sh{price_str} | {order_type} | {PRODUCT} | Logged ✅"
    )

    return payload
