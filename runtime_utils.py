"""Shared runtime safety helpers for the trading system.

These utilities intentionally stay small and dependency-free so active scripts
can use them without changing strategy behavior.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def configure_utf8() -> None:
    """Best-effort UTF-8 stdout/stderr setup for Windows terminals."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except Exception:
                pass


def _clone_default(default: Any) -> Any:
    return copy.deepcopy(default)


def safe_load_json(
    path: str | os.PathLike[str],
    default: Any,
    *,
    create_if_missing: bool = False,
    backup_corrupt: bool = True,
) -> Any:
    """Load JSON safely, optionally creating defaults for missing/corrupt files."""
    json_path = Path(path)
    if not json_path.exists():
        value = _clone_default(default)
        if create_if_missing:
            safe_write_json(json_path, value)
        return value

    try:
        with json_path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError:
        if backup_corrupt:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = json_path.with_suffix(json_path.suffix + f".corrupt.{timestamp}")
            try:
                json_path.replace(backup_path)
                print(f"WARN: Backed up corrupt JSON {json_path} -> {backup_path}")
            except OSError as exc:
                print(f"WARN: Could not backup corrupt JSON {json_path}: {exc}")

        value = _clone_default(default)
        if create_if_missing:
            safe_write_json(json_path, value)
        return value


def safe_write_json(
    path: str | os.PathLike[str],
    data: Any,
    *,
    indent: int = 2,
    sort_keys: bool = False,
) -> None:
    """Atomically write JSON using a temp file and os.replace."""
    json_path = Path(path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = json_path.with_name(f"{json_path.name}.tmp")

    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=indent, ensure_ascii=False, sort_keys=sort_keys)

    os.replace(tmp_path, json_path)


def get_trading_mode() -> str:
    """Return normalized trading mode. Defaults to paper for safety."""
    mode = os.getenv("TRADING_MODE", "paper").strip().lower()
    return "live" if mode == "live" else "paper"


def live_trading_enabled() -> bool:
    """Require two explicit env switches before any live broker route is allowed."""
    if get_trading_mode() != "live":
        return False
    flag = os.getenv("LIVE_TRADING_ENABLED", "").strip().lower()
    return flag in {"1", "true", "yes", "confirm", "confirmed"}


def trading_halted() -> tuple[bool, str]:
    """Emergency kill switch for OPENING NEW positions (exits are never gated).

    Set env ``TRADING_HALTED`` to 1/true/yes/halt/stop/on to block all new
    entries across the pools. Safe-by-default: if the var is unset, this always
    returns ``(False, "")`` so normal paper operation is unchanged.
    """
    flag = os.getenv("TRADING_HALTED", "").strip().lower()
    if flag in {"1", "true", "yes", "halt", "halted", "stop", "on"}:
        # `or`, not a getenv default. The workflow sets this from
        # `${{ vars.TRADING_HALT_REASON }}`, which yields an env var that is
        # PRESENT BUT EMPTY when the repository variable is unset - and a
        # getenv default only fires when the name is ABSENT. The result was a
        # blank reason at exactly the moment the kill switch fired, which is
        # when an operator most needs it. Same guard shape as the negative-age
        # and droplevel defects: one edge covered, the adjacent one not.
        return True, (os.getenv("TRADING_HALT_REASON")
                      or "manual kill switch: TRADING_HALTED is set")
    return False, ""


def drawdown_halt(current_equity: float, peak_equity: float) -> tuple[bool, str]:
    """Auto kill switch: block NEW entries when drawdown from the equity high-water
    mark exceeds ``MAX_DRAWDOWN_PCT`` (env, e.g. ``0.25`` for 25%).

    Opt-in and safe-by-default: disabled unless ``MAX_DRAWDOWN_PCT`` parses to a
    positive float and a valid positive ``peak_equity`` is available. Exits are
    never gated, so open positions can still be wound down while halted.
    """
    raw = os.getenv("MAX_DRAWDOWN_PCT", "").strip()
    try:
        max_dd = float(raw)
    except (TypeError, ValueError):
        return False, ""
    if max_dd <= 0:
        return False, ""
    if not peak_equity or peak_equity <= 0 or not current_equity or current_equity <= 0:
        return False, ""
    dd = (peak_equity - current_equity) / peak_equity
    if dd >= max_dd:
        return True, (
            f"drawdown {dd * 100:.1f}% >= MAX_DRAWDOWN_PCT {max_dd * 100:.1f}% "
            f"(peak {peak_equity:,.0f} -> {current_equity:,.0f})"
        )
    return False, ""


def get_logger(name: str, log_file: str | os.PathLike[str] | None = None) -> logging.Logger:
    """Create a basic UTF-8 aware logger without duplicating handlers."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
