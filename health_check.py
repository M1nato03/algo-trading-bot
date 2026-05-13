"""Smoke-test the Quant Sniper runtime without placing trades."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None

from runtime_utils import configure_utf8, get_trading_mode, live_trading_enabled, safe_load_json


BASE_DIR = Path(__file__).resolve().parent

STATE_DEFAULTS = {
    "paper_trades.json": {
        "cash": 500000.0,
        "positions": {},
        "trade_history": [],
        "last_rebalance": None,
    },
    "dip_buyer_trades.json": {
        "current_equity": 500000.0,
        "cash": 500000.0,
        "vault_balance": 50000.0,
        "positions": {},
        "trade_history": [],
        "last_scan": None,
        "scan_count": 0,
    },
    "dip_buyer_status.json": {},
    "master_regime.json": {},
    "equity_history.json": {"snapshots": []},
    "monthly_report.json": {},
    "fear_greed.json": {},
}

CORE_DEPENDENCIES = {
    "pandas": "pandas",
    "numpy": "numpy",
    "yfinance": "yfinance",
    "sklearn": "scikit-learn",
    "xgboost": "xgboost",
    "joblib": "joblib",
    "streamlit": "streamlit",
    "plotly": "plotly",
    "requests": "requests",
    "dotenv": "python-dotenv",
    "pytz": "pytz",
    "flask": "flask",
}

OPTIONAL_DEPENDENCIES = {
    "backtrader": "backtrader",
    "bs4": "beautifulsoup4",
    "feedparser": "feedparser",
    "flask_cors": "flask-cors",
    "google.generativeai": "google-generativeai",
    "kiteconnect": "kiteconnect",
    "matplotlib": "matplotlib",
    "optuna": "optuna",
    "playwright": "playwright",
    "praw": "praw",
    "pyotp": "pyotp",
    "rich": "rich",
    "telethon": "telethon",
    "torch": "torch",
    "transformers": "transformers",
}

MAIN_MODULES = [
    "execution_router",
    "regime_manager",
    "state_validator",
    "paper_trader",
    "pool_b_scanner",
    "master_moc_pipeline",
    "archive.pool_a_daily_scanner_api",
]

ENV_KEYS = [
    "TRADING_MODE",
    "LIVE_TRADING_ENABLED",
    "GEMINI_API_KEY",
    "KITE_API_KEY",
    "KITE_API_SECRET",
    "KITE_ACCESS_TOKEN",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "REDDIT_CLIENT_ID",
    "REDDIT_CLIENT_SECRET",
    "STOCKINSIGHTS_API_KEY",
    "ANGEL_ONE_API_KEY",
    "ANGEL_ONE_CLIENT_ID",
    "ANGEL_ONE_TOTP_SECRET",
]


def status(label: str, ok: bool, detail: str = "") -> bool:
    icon = "PASS" if ok else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{icon}] {label}{suffix}")
    return ok


def warn(label: str, detail: str = "") -> None:
    suffix = f" - {detail}" if detail else ""
    print(f"[WARN] {label}{suffix}")


def module_available(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except ModuleNotFoundError:
        return False


def check_dependencies() -> bool:
    ok = True
    print("\nDependencies")
    for module_name, package_name in CORE_DEPENDENCIES.items():
        found = module_available(module_name)
        ok = status(package_name, found) and ok

    for module_name, package_name in OPTIONAL_DEPENDENCIES.items():
        if not module_available(module_name):
            warn(package_name, "optional integration unavailable")
    return ok


def check_state_files() -> bool:
    print("\nJSON State")
    ok = True
    for filename, default in STATE_DEFAULTS.items():
        path = BASE_DIR / filename
        try:
            safe_load_json(path, default, create_if_missing=True)
            ok = status(filename, True, "readable") and ok
        except Exception as exc:
            ok = status(filename, False, str(exc)) and ok
    return ok


def check_environment() -> bool:
    print("\nEnvironment")
    if load_dotenv:
        load_dotenv(BASE_DIR / ".env")
        status(".env loading", True, "python-dotenv available")
    else:
        warn(".env loading", "python-dotenv missing")

    for key in ENV_KEYS:
        value = os.getenv(key)
        if value:
            status(key, True, "set")
        else:
            warn(key, "not set")

    mode = get_trading_mode()
    status("TRADING_MODE", True, mode)
    if mode == "live" and not live_trading_enabled():
        warn("Live mode blocked", "LIVE_TRADING_ENABLED is not explicitly confirmed")
    if mode == "paper":
        status("Dry-run safety", True, "paper mode is active")
    return True


def check_folders() -> bool:
    print("\nFolders")
    ok = True
    for dirname in ("logs", "data", "models", "archive"):
        path = BASE_DIR / dirname
        try:
            path.mkdir(exist_ok=True)
            ok = status(dirname, True, "exists or created") and ok
        except Exception as exc:
            ok = status(dirname, False, str(exc)) and ok
    return ok


def check_main_imports() -> bool:
    print("\nMain Module Imports")
    ok = True
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    for module_name in MAIN_MODULES:
        try:
            importlib.import_module(module_name)
            ok = status(module_name, True) and ok
        except SystemExit as exc:
            ok = status(module_name, False, str(exc)) and ok
        except Exception as exc:
            ok = status(module_name, False, str(exc)) and ok

    warn("dashboard_v2", "not imported because Streamlit dashboards execute UI at import time")
    return ok


def main() -> int:
    configure_utf8()
    print("=" * 72)
    print(" Quant Sniper v8 - Health Check")
    print("=" * 72)

    checks = [
        check_dependencies(),
        check_folders(),
        check_state_files(),
        check_environment(),
        check_main_imports(),
    ]

    print("=" * 72)
    if all(checks):
        print("Health check completed successfully. No trades were placed.")
        return 0

    print("Health check found blocking issues. No trades were placed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
