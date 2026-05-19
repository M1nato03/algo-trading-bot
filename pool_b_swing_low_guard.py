"""
Pool B swing-low structural guard.

Pure calculation module. It does not import broker/execution code, place orders,
send alerts, or write state. The scanner uses it only for shadow reporting by
default.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import math
import os

import pandas as pd


STRUCTURE_OK = "STRUCTURE_OK"
STRUCTURE_WEAK = "STRUCTURE_WEAK"
STRUCTURE_BROKEN = "STRUCTURE_BROKEN"
RECOVERING = "RECOVERING"


@dataclass(frozen=True)
class SwingLowGuardConfig:
    enabled: bool = False
    shadow_mode: bool = True
    pivot_n: int = 2
    atr_buffer: float = 0.5
    confirm_closes: int = 2


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int, min_value: int | None = None) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except Exception:
        value = default
    if min_value is not None:
        value = max(value, min_value)
    return value


def _env_float(name: str, default: float, min_value: float | None = None) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except Exception:
        value = default
    if min_value is not None:
        value = max(value, min_value)
    return value


def config_from_env() -> SwingLowGuardConfig:
    return SwingLowGuardConfig(
        enabled=_env_bool("POOL_B_SWING_LOW_GUARD_ENABLED", False),
        shadow_mode=_env_bool("POOL_B_SWING_LOW_SHADOW_MODE", True),
        pivot_n=_env_int("POOL_B_SWING_LOW_PIVOT_N", 2, min_value=1),
        atr_buffer=_env_float("POOL_B_SWING_LOW_ATR_BUFFER", 0.5, min_value=0.0),
        confirm_closes=_env_int("POOL_B_SWING_LOW_CONFIRM_CLOSES", 2, min_value=1),
    )


def _safe_float(value: Any, default: float = math.nan) -> float:
    try:
        out = float(value)
        return out if math.isfinite(out) else default
    except Exception:
        return default


def add_atr14(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    out = df.copy()
    if "ATR14" in out.columns:
        return out
    high = pd.to_numeric(out["High"], errors="coerce")
    low = pd.to_numeric(out["Low"], errors="coerce")
    close = pd.to_numeric(out["Close"], errors="coerce")
    prev_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["ATR14"] = true_range.rolling(period).mean()
    return out


def _normalise_df(df: pd.DataFrame | None) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        try:
            out.columns = out.columns.droplevel("Ticker")
        except Exception:
            out.columns = out.columns.droplevel(-1)
    required = {"High", "Low", "Close"}
    if not required.issubset(set(out.columns)):
        return pd.DataFrame()
    out = out.sort_index()
    if out.index.tz is not None:
        out.index = out.index.tz_localize(None)
    return add_atr14(out)


def _entry_date_from_position(position: dict[str, Any] | None) -> pd.Timestamp | None:
    if not position:
        return None
    raw = position.get("entry_date") or position.get("date")
    if not raw:
        return None
    try:
        return pd.Timestamp(raw).tz_localize(None)
    except Exception:
        return None


def _confirmed_pivot_low(df: pd.DataFrame, pivot_pos: int, n: int) -> bool:
    if pivot_pos - n < 0 or pivot_pos + n >= len(df):
        return False
    low = _safe_float(df.iloc[pivot_pos]["Low"])
    window = pd.to_numeric(df.iloc[pivot_pos - n : pivot_pos + n + 1]["Low"], errors="coerce")
    if not math.isfinite(low) or window.isna().any():
        return False
    return low < float(window.drop(window.index[n]).min())


def _latest_confirmed_swing_low(
    df: pd.DataFrame,
    entry_date: pd.Timestamp | None,
    pivot_n: int,
) -> dict[str, Any] | None:
    if len(df) < (pivot_n * 2 + 15):
        return None
    last_pivot_pos = len(df) - pivot_n - 1
    if last_pivot_pos <= pivot_n:
        return None

    latest: dict[str, Any] | None = None
    for pivot_pos in range(pivot_n, last_pivot_pos + 1):
        pivot_date = pd.Timestamp(df.index[pivot_pos])
        if entry_date is not None and pivot_date <= entry_date:
            continue
        if not _confirmed_pivot_low(df, pivot_pos, pivot_n):
            continue
        low = _safe_float(df.iloc[pivot_pos]["Low"])
        atr = _safe_float(df.iloc[pivot_pos]["ATR14"])
        if not math.isfinite(low) or not math.isfinite(atr) or atr <= 0:
            continue
        latest = {
            "swing_low": low,
            "swing_low_date": pivot_date.date().isoformat(),
            "atr14_at_swing": atr,
        }
    return latest


def _consecutive_closes_below_stop(df: pd.DataFrame, stop: float) -> int:
    closes = pd.to_numeric(df["Close"], errors="coerce").dropna()
    count = 0
    for close in reversed(closes.tolist()):
        if close < stop:
            count += 1
        else:
            break
    return count


def _had_recent_broken_streak(df: pd.DataFrame, stop: float, confirm_closes: int, lookback: int = 20) -> bool:
    closes = pd.to_numeric(df["Close"], errors="coerce").dropna().tail(lookback)
    streak = 0
    for close in closes.tolist():
        if close < stop:
            streak += 1
            if streak >= confirm_closes:
                return True
        else:
            streak = 0
    return False


def evaluate_swing_low_guard(
    df: pd.DataFrame | None,
    position: dict[str, Any] | None = None,
    target_tranche: int | None = None,
    config: SwingLowGuardConfig | None = None,
) -> dict[str, Any]:
    cfg = config or SwingLowGuardConfig()
    out = {
        "guard_enabled": cfg.enabled,
        "shadow_mode": cfg.shadow_mode,
        "pivot_n": cfg.pivot_n,
        "atr_buffer": cfg.atr_buffer,
        "confirm_closes": cfg.confirm_closes,
        "latest_swing_low": None,
        "latest_swing_low_date": None,
        "atr14_at_swing": None,
        "structural_stop": None,
        "consecutive_closes_below_stop": 0,
        "structure_state": STRUCTURE_OK,
        "would_block_add": False,
        "enforced_block": False,
        "affected_tranche": target_tranche if target_tranche in {2, 3} else None,
        "reason": "NO_CONFIRMED_SWING_LOW",
    }

    data = _normalise_df(df)
    if data.empty:
        out["structure_state"] = STRUCTURE_WEAK
        out["reason"] = "MISSING_OHLCV"
        return out

    entry_date = _entry_date_from_position(position)
    swing = _latest_confirmed_swing_low(data, entry_date, cfg.pivot_n)
    if not swing:
        return out

    swing_low = _safe_float(swing["swing_low"])
    atr14 = _safe_float(swing["atr14_at_swing"])
    stop = swing_low - cfg.atr_buffer * atr14
    latest_close = _safe_float(data["Close"].iloc[-1])
    below_count = _consecutive_closes_below_stop(data, stop)
    had_broken = _had_recent_broken_streak(data, stop, cfg.confirm_closes)

    if below_count >= cfg.confirm_closes:
        state = STRUCTURE_BROKEN
        reason = "CONFIRMED_CLOSES_BELOW_STRUCTURAL_STOP"
    elif had_broken and latest_close >= stop and latest_close < swing_low:
        state = RECOVERING
        reason = "RECLAIMED_STOP_BUT_NOT_SWING_LOW"
    elif below_count > 0 or latest_close < swing_low:
        state = STRUCTURE_WEAK
        reason = "PRICE_BELOW_SWING_LOW_OR_STOP_WATCH"
    else:
        state = STRUCTURE_OK
        reason = "STRUCTURE_HOLDING"

    would_block = bool(target_tranche in {2, 3} and state in {STRUCTURE_WEAK, STRUCTURE_BROKEN, RECOVERING})
    enforced = bool(cfg.enabled and not cfg.shadow_mode and would_block)

    out.update(
        {
            "latest_swing_low": round(swing_low, 4),
            "latest_swing_low_date": swing["swing_low_date"],
            "atr14_at_swing": round(atr14, 4),
            "structural_stop": round(stop, 4),
            "consecutive_closes_below_stop": below_count,
            "structure_state": state,
            "would_block_add": would_block,
            "enforced_block": enforced,
            "reason": reason,
        }
    )
    return out


def next_add_tranche_for_position(position: dict[str, Any] | None) -> int | None:
    if not position or _safe_float(position.get("total_shares"), 0.0) <= 0:
        return None
    if position.get("t1") and not position.get("t2"):
        return 2
    if position.get("t2") and not position.get("t3"):
        return 3
    return None
