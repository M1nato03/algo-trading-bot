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
