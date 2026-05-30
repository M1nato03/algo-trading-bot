"""Safety helpers for Pool A scanner trade-sheet consumers.

The Pool A daily scanner can emit a diagnostic sheet when live market data is
unavailable. Diagnostic sheets are evidence artifacts only and must not be
treated as trade, shadow-trade, or dashboard buy recommendations.
"""

from __future__ import annotations

from typing import Any


DIAGNOSTIC_TRADE_SHEET_TYPE = "DIAGNOSTIC_ONLY"
SCANNER_CANDIDATES_TRADE_SHEET_TYPE = "SCANNER_CANDIDATES_ONLY"

DIAGNOSTIC_STATUS_PREFIXES = (
    "WARN_EXTERNAL_DATA",
    "DIAGNOSTIC",
    "NO_LIVE_FEATURES",
    "NO_FEATURES",
)


def _upper(value: Any) -> str:
    return str(value or "").strip().upper()


def is_diagnostic_trade_sheet(sheet: Any) -> bool:
    """Return True when a Pool A sheet is explicitly diagnostic/non-tradable."""
    if not isinstance(sheet, dict):
        return False

    if bool(sheet.get("diagnostic_only")):
        return True

    if _upper(sheet.get("trade_sheet_type")) == DIAGNOSTIC_TRADE_SHEET_TYPE:
        return True

    status = _upper(sheet.get("status"))
    if any(status.startswith(prefix) for prefix in DIAGNOSTIC_STATUS_PREFIXES):
        return True

    return bool(sheet.get("diagnostic_reason"))


def trade_sheet_allows_shadow(sheet: Any) -> bool:
    """Return True only when a sheet can be consumed by research shadow runners."""
    if not isinstance(sheet, dict):
        return False
    if is_diagnostic_trade_sheet(sheet):
        return False
    if sheet.get("shadow_allowed") is False:
        return False
    return True


def diagnostic_block_reason(sheet: Any) -> str:
    """Human-readable reason for blocking diagnostic sheet consumption."""
    if not isinstance(sheet, dict):
        return "INVALID_OR_MISSING_POOL_A_TRADE_SHEET"
    if is_diagnostic_trade_sheet(sheet):
        return str(sheet.get("diagnostic_reason") or sheet.get("status") or DIAGNOSTIC_TRADE_SHEET_TYPE)
    if sheet.get("shadow_allowed") is False:
        return "POOL_A_TRADE_SHEET_SHADOW_NOT_ALLOWED"
    return ""
