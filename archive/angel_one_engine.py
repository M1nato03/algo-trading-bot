"""
angel_one_engine.py - Quant Sniper v8 Angel One SmartAPI Data Engine

Phase 1 Hybrid Data Foundation adapter for Angel One SmartAPI.

This script:
    - Loads credentials from environment variables or a .env file.
    - Generates Angel One's mandatory TOTP token with pyotp.
    - Authenticates through SmartConnect.
    - Extracts jwtToken and feedToken into an in-memory session object.
    - Pulls daily historical candles via getCandleData.
    - Applies a throttle to respect Angel One API rate limits.
    - Saves a Reliance smoke-test extract to archive/angel_reliance_test.csv.

Never hardcode credentials in this file.
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time, timedelta
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd
import pyotp

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None

try:
    from SmartApi.smartConnect import SmartConnect
except ModuleNotFoundError as exc:
    raise SystemExit(
        "Missing Angel One SmartAPI SDK. Install it with: "
        "pip install smartapi-python pyotp python-dotenv pandas"
    ) from exc


ARCHIVE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ARCHIVE_DIR.parent
OUTPUT_FILE = ARCHIVE_DIR / "angel_reliance_test.csv"

DEFAULT_EXCHANGE = "NSE"
DEFAULT_INTERVAL = "ONE_DAY"
RELIANCE_SYMBOL_TOKEN = "2885"
REQUEST_THROTTLE_SECONDS = 0.40
HISTORICAL_CHUNK_DAYS = 365


@dataclass(frozen=True)
class AngelCredentials:
    api_key: str
    client_id: str
    pin: str
    totp_secret: str


@dataclass(frozen=True)
class AngelAuthSession:
    client: SmartConnect
    jwt_token: str
    feed_token: str
    refresh_token: Optional[str]


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def load_env_files() -> None:
    if load_dotenv is None:
        return

    # Project-level .env is the normal location. Archive-local .env is allowed
    # for isolated experiments but should also stay out of git.
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(ARCHIVE_DIR / ".env", override=False)


def first_env(names: Iterable[str]) -> Optional[str]:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return None


def require_env(label: str, names: Iterable[str]) -> str:
    value = first_env(names)
    if value:
        return value
    joined = ", ".join(names)
    raise RuntimeError(f"Missing {label}. Set one of these environment variables: {joined}")


def load_credentials() -> AngelCredentials:
    load_env_files()
    return AngelCredentials(
        api_key=require_env(
            "Angel One API key",
            ["ANGEL_ONE_API_KEY", "ANGEL_API_KEY", "SMARTAPI_API_KEY"],
        ),
        client_id=require_env(
            "Angel One client ID",
            ["ANGEL_ONE_CLIENT_ID", "ANGEL_CLIENT_ID", "SMARTAPI_CLIENT_ID"],
        ),
        pin=require_env(
            "Angel One PIN",
            ["ANGEL_ONE_PIN", "ANGEL_PIN", "SMARTAPI_PIN"],
        ),
        totp_secret=require_env(
            "Angel One TOTP base32 secret",
            ["ANGEL_ONE_TOTP_SECRET", "ANGEL_TOTP_SECRET", "SMARTAPI_TOTP_SECRET"],
        ),
    )


def generate_totp(secret: str) -> str:
    normalized_secret = secret.replace(" ", "").strip()
    return pyotp.TOTP(normalized_secret).now()


def authenticate(credentials: AngelCredentials) -> AngelAuthSession:
    client = SmartConnect(api_key=credentials.api_key)
    totp = generate_totp(credentials.totp_secret)
    response = client.generateSession(credentials.client_id, credentials.pin, totp)

    if not isinstance(response, dict):
        raise RuntimeError(f"Unexpected login response type: {type(response).__name__}")
    if response.get("status") is not True:
        message = response.get("message") or response.get("errorcode") or response
        raise RuntimeError(f"Angel One login failed: {message}")

    data = response.get("data") or {}
    jwt_token = data.get("jwtToken")
    refresh_token = data.get("refreshToken")
    feed_token = data.get("feedToken")

    if not feed_token:
        feed_token = client.getfeedToken()

    if not jwt_token or not feed_token:
        raise RuntimeError("Angel One login succeeded but jwtToken/feedToken was missing.")

    return AngelAuthSession(
        client=client,
        jwt_token=jwt_token,
        feed_token=feed_token,
        refresh_token=refresh_token,
    )


def parse_date(value: str | date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def format_smartapi_datetime(value: date, market_time: dt_time) -> str:
    return datetime.combine(value, market_time).strftime("%Y-%m-%d %H:%M")


def iter_date_chunks(from_date: date, to_date: date, chunk_days: int) -> Iterable[tuple[date, date]]:
    cursor = from_date
    while cursor <= to_date:
        chunk_end = min(cursor + timedelta(days=chunk_days - 1), to_date)
        yield cursor, chunk_end
        cursor = chunk_end + timedelta(days=1)


def normalize_candle_frame(
    candles: list,
    stock_token: str,
    exchange: str,
    interval: str,
) -> pd.DataFrame:
    columns = ["Datetime", "Open", "High", "Low", "Close", "Volume"]
    df = pd.DataFrame(candles, columns=columns)
    if df.empty:
        return df

    df["Datetime"] = pd.to_datetime(df["Datetime"], errors="coerce")
    try:
        df["Datetime"] = df["Datetime"].dt.tz_convert(None)
    except TypeError:
        df["Datetime"] = df["Datetime"].dt.tz_localize(None)

    for col in ["Open", "High", "Low", "Close", "Volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["Date"] = df["Datetime"].dt.strftime("%Y-%m-%d")
    df["SymbolToken"] = str(stock_token)
    df["Exchange"] = exchange
    df["Interval"] = interval

    df = df.dropna(subset=["Datetime", "Open", "High", "Low", "Close"])
    df = df.drop_duplicates(subset=["Datetime"], keep="last")
    df = df.sort_values("Datetime").reset_index(drop=True)
    return df[
        [
            "Date",
            "Datetime",
            "Open",
            "High",
            "Low",
            "Close",
            "Volume",
            "SymbolToken",
            "Exchange",
            "Interval",
        ]
    ]


def get_candle_data(
    client: SmartConnect,
    stock_token: str,
    exchange: str,
    interval: str,
    from_date: str | date | datetime,
    to_date: str | date | datetime,
    throttle_seconds: float = REQUEST_THROTTLE_SECONDS,
) -> pd.DataFrame:
    """
    Pull one Angel One historical candle request through getCandleData.

    Angel One expects fromdate/todate as 'YYYY-MM-DD HH:MM'. For daily candles,
    09:15 to 15:30 captures the regular NSE session.
    """
    start = parse_date(from_date)
    end = parse_date(to_date)
    if start > end:
        raise ValueError(f"from_date {start} is after to_date {end}")

    payload = {
        "exchange": exchange,
        "symboltoken": str(stock_token),
        "interval": interval,
        "fromdate": format_smartapi_datetime(start, dt_time(9, 15)),
        "todate": format_smartapi_datetime(end, dt_time(15, 30)),
    }

    response = client.getCandleData(payload)
    time.sleep(throttle_seconds)

    if not isinstance(response, dict):
        raise RuntimeError(f"Unexpected candle response type: {type(response).__name__}")
    if response.get("status") is not True:
        message = response.get("message") or response.get("errorcode") or response
        raise RuntimeError(f"Angel One getCandleData failed: {message}")

    candles = response.get("data") or []
    return normalize_candle_frame(candles, stock_token, exchange, interval)


def fetch_historical_data(
    client: SmartConnect,
    stock_token: str,
    exchange: str = DEFAULT_EXCHANGE,
    interval: str = DEFAULT_INTERVAL,
    from_date: str | date | datetime | None = None,
    to_date: str | date | datetime | None = None,
    throttle_seconds: float = REQUEST_THROTTLE_SECONDS,
) -> pd.DataFrame:
    end = parse_date(to_date or date.today())
    start = parse_date(from_date or safe_year_back(end, years=3))

    frames = []
    for chunk_start, chunk_end in iter_date_chunks(start, end, HISTORICAL_CHUNK_DAYS):
        print(f"Fetching {stock_token} {interval}: {chunk_start} -> {chunk_end}")
        chunk = get_candle_data(
            client=client,
            stock_token=stock_token,
            exchange=exchange,
            interval=interval,
            from_date=chunk_start,
            to_date=chunk_end,
            throttle_seconds=throttle_seconds,
        )
        frames.append(chunk)

    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(subset=["Datetime"], keep="last")
    df = df.sort_values("Datetime").reset_index(drop=True)
    return df


def safe_year_back(anchor: date, years: int) -> date:
    try:
        return anchor.replace(year=anchor.year - years)
    except ValueError:
        return anchor.replace(month=2, day=28, year=anchor.year - years)


def mask_token(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def main() -> None:
    configure_stdout()
    print("=" * 72)
    print(" Quant Sniper v8 - Angel One SmartAPI Data Engine")
    print("=" * 72)

    credentials = load_credentials()
    session = authenticate(credentials)
    print("Login successful. Session tokens received and kept in memory only.")

    today = date.today()
    from_date = safe_year_back(today, years=3)
    df = fetch_historical_data(
        client=session.client,
        stock_token=RELIANCE_SYMBOL_TOKEN,
        exchange=DEFAULT_EXCHANGE,
        interval=DEFAULT_INTERVAL,
        from_date=from_date,
        to_date=today,
    )

    if df.empty:
        raise RuntimeError("No Reliance candles were returned by Angel One.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)

    print("\nHistorical extraction complete.")
    print(f"Rows:       {len(df):,}")
    print(f"Date range: {df['Date'].min()} -> {df['Date'].max()}")
    print(f"Output:     {OUTPUT_FILE}")

    try:
        session.client.terminateSession(credentials.client_id)
    except Exception:
        pass


if __name__ == "__main__":
    main()
