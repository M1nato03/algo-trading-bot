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


RUNTIME_CONTROL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runtime_control.json")


def read_runtime_control() -> dict:
    """Cross-process control state written by the dashboard backend.

    A web request cannot set an environment variable inside the scheduled
    scanner process, so the dashboard's FORCE STOP writes here instead and the
    pools read it at run time. Missing/corrupt file -> empty dict (fail open to
    normal operation, never to a surprise halt-off if the env var says halt).

    SCOPE — cross-PROCESS, not cross-MACHINE. The file is matched by
    .gitignore's `*.json`, so it does not exist in the GitHub Actions checkout
    and this returns {} there: the dashboard FORCE STOP button cannot stop a
    SCHEDULED run. `trading_halted()`'s docstring used to claim it "works across
    processes", which was true locally and misleading everywhere it mattered.
    The remote kill switch is the repository variable TRADING_HALTED, which
    trading_bot.yml reads into the run env and `trading_halted()` honours.
    """
    try:
        with open(RUNTIME_CONTROL_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def trading_halted() -> tuple[bool, str]:
    """Emergency kill switch for OPENING NEW positions (exits are never gated).

    Two independent triggers, either of which halts new entries:
      1. env ``TRADING_HALTED`` = 1/true/yes/halt/stop/on
      2. ``runtime_control.json`` with ``{"halted": true}`` — written by the
         dashboard FORCE STOP button, so it works across processes.

    Safe-by-default: with neither set this returns ``(False, "")`` and normal
    paper operation is unchanged.
    """
    flag = os.getenv("TRADING_HALTED", "").strip().lower()
    if flag in {"1", "true", "yes", "halt", "halted", "stop", "on"}:
        return True, os.getenv("TRADING_HALT_REASON", "manual kill switch: TRADING_HALTED is set")

    ctl = read_runtime_control()
    if bool(ctl.get("halted")):
        who = ctl.get("source", "dashboard")
        when = ctl.get("halted_at", "")
        reason = ctl.get("reason", "FORCE STOP engaged from the dashboard")
        return True, f"{reason} (via {who}{' at ' + when if when else ''})"
    return False, ""


def risk_setting(name: str, env_var: str) -> float | None:
    """Read a risk limit from the env OR the dashboard control file.

    ``trading_halted`` already honoured both, but the drawdown and stop-loss
    limits read the env only. The override drawer wrote them to
    runtime_control.json and nothing ever read them back, so those two controls
    silently did nothing. The env still wins, so a limit set on the process
    cannot be loosened from a browser.

    UNITS. Both names end in ``_pct``/``_PCT`` but the consumers compare against
    a FRACTION: ``drawdown_halt`` computes ``dd = (peak-cur)/peak`` and prints
    ``max_dd * 100``. So the obvious reading of ``MAX_DRAWDOWN_PCT=15`` - fifteen
    percent - silently meant 1500%, and the kill switch could never fire however
    carefully it was armed. Anything above 1 is therefore read as a percentage
    and divided by 100; 0 < v <= 1 stays a fraction. Exactly 1 means 100%, which
    is the same either way.
    """
    def _norm(v: float) -> float | None:
        if v <= 0:
            return None
        return v / 100.0 if v > 1 else v

    raw = os.getenv(env_var, "").strip()
    if raw:
        try:
            return _norm(float(raw))
        except (TypeError, ValueError):
            pass
    try:
        val = float(read_runtime_control().get(name))
    except (TypeError, ValueError):
        return None
    return _norm(val)


def drawdown_halt(current_equity: float, peak_equity: float) -> tuple[bool, str]:
    """Auto kill switch: block NEW entries when drawdown from the equity high-water
    mark exceeds ``MAX_DRAWDOWN_PCT`` (env) or ``max_drawdown_pct`` (control file).

    Opt-in and safe-by-default: disabled unless a positive limit is configured
    and a valid positive ``peak_equity`` is available. Exits are never gated, so
    open positions can still be wound down while halted.
    """
    max_dd = risk_setting("max_drawdown_pct", "MAX_DRAWDOWN_PCT")
    if not max_dd:
        return False, ""
    if not peak_equity or peak_equity <= 0 or not current_equity or current_equity <= 0:
        return False, ""
    dd = (peak_equity - current_equity) / peak_equity
    if dd >= max_dd:
        src = "env" if os.getenv("MAX_DRAWDOWN_PCT", "").strip() else "dashboard"
        return True, (
            f"drawdown {dd * 100:.1f}% >= limit {max_dd * 100:.1f}% (set via {src}) "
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
