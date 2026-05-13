"""
screener_scraper.py - Quant Sniper v8 Fundamental Scraper Engine

Scrapes selected fundamentals from Screener.in consolidated pages:
    https://www.screener.in/company/{ticker}/consolidated/

Metrics:
    - Market Cap (Rs Cr)
    - ROCE (%)
    - Debt to Equity
    - Promoter Holding (%)

The scraper is defensive by design: missing pages, missing consolidated data,
and missing metrics return NaN instead of killing the whole universe loop.
"""

from __future__ import annotations

import math
import re
import sys
import time
import warnings
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

warnings.filterwarnings("ignore")

ARCHIVE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = ARCHIVE_DIR / "fundamental_screen.csv"

BASE_URL = "https://www.screener.in/company/{ticker}/consolidated/"
TEST_TICKERS = ["RELIANCE", "TCS", "HDFCBANK", "SUZLON"]
REQUEST_TIMEOUT = 20
REQUEST_DELAY_SECONDS = 1.0

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
}


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def warn(ticker: str, message: str) -> None:
    print(f"WARN [{ticker}]: {message}")


def normalize_ticker(ticker: str) -> str:
    return str(ticker).strip().upper().replace(".NS", "").replace(".BO", "")


def clean_label(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "")
    text = text.replace("\xa0", " ")
    return text.strip().lower()


def parse_number(text: str) -> float:
    """
    Convert Screener values such as 'Rs 19,36,235 Cr.', '10.5 %', and '0.32'
    into plain floats. Missing/invalid values return NaN.
    """
    if text is None:
        return np.nan

    cleaned = (
        str(text)
        .replace("\xa0", " ")
        .replace(",", "")
        .replace("\u20b9", "")
        .replace("%", "")
        .replace("Cr.", "")
        .replace("Cr", "")
        .strip()
    )
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return np.nan

    try:
        value = float(match.group(0))
        return value if math.isfinite(value) else np.nan
    except ValueError:
        return np.nan


def first_valid(*values: float) -> float:
    for value in values:
        if pd.notna(value):
            return value
    return np.nan


def fetch_company_html(session: requests.Session, ticker: str) -> Optional[str]:
    url = BASE_URL.format(ticker=ticker)
    try:
        response = session.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if response.status_code == 404:
            warn(ticker, "invalid ticker or Screener page not found")
            return None
        if response.status_code == 403:
            warn(ticker, "403 blocked by Screener; try a longer delay or authenticated session")
            return None
        response.raise_for_status()
        return response.text
    except requests.RequestException as exc:
        warn(ticker, f"request failed: {exc}")
        return None


def extract_top_ratios(soup: BeautifulSoup) -> dict[str, float]:
    """
    Extract the summary ratio box. Screener usually stores labels in span.name
    and values in span.number, but we also keep a text fallback.
    """
    ratios: dict[str, float] = {}

    for item in soup.select("li"):
        name_node = item.select_one(".name")
        value_node = item.select_one(".number")

        if name_node and value_node:
            label = clean_label(name_node.get_text(" ", strip=True))
            value_text = value_node.get_text(" ", strip=True)
        else:
            text = item.get_text(" ", strip=True)
            label_match = re.match(r"([A-Za-z /&.-]+)\s+(.+)", text)
            if not label_match:
                continue
            label = clean_label(label_match.group(1))
            value_text = label_match.group(2)

        if label:
            ratios[label] = parse_number(value_text)

    return ratios


def find_table_row_values(soup: BeautifulSoup, row_label_candidates: list[str]) -> list[float]:
    """
    Return numeric values from the first table row whose first cell matches one
    of the requested labels. This works for Balance Sheet, Ratios, and
    Shareholding Pattern tables.
    """
    wanted = [clean_label(label) for label in row_label_candidates]

    for row in soup.select("tr"):
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue

        label = clean_label(cells[0].get_text(" ", strip=True)).replace("+", "").strip()
        if not any(label.startswith(candidate) for candidate in wanted):
            continue

        values = [parse_number(cell.get_text(" ", strip=True)) for cell in cells[1:]]
        return [value for value in values if pd.notna(value)]

    return []


def latest_table_value(soup: BeautifulSoup, row_label_candidates: list[str]) -> float:
    values = find_table_row_values(soup, row_label_candidates)
    return values[-1] if values else np.nan


def extract_debt_to_equity(soup: BeautifulSoup, top_ratios: dict[str, float]) -> float:
    # Some Screener users expose this in top ratios via custom ratio settings.
    for label in ["debt to equity", "debt/equity", "debt equity", "d/e"]:
        if label in top_ratios:
            return top_ratios[label]

    # Prefer a direct ratios-table row if present.
    direct = latest_table_value(soup, ["Debt to Equity", "Debt / Equity", "Debt Equity"])
    if pd.notna(direct):
        return direct

    # Fallback: latest borrowings / latest equity base from the balance sheet.
    borrowings = latest_table_value(soup, ["Borrowings", "Total Debt"])
    equity_capital = latest_table_value(soup, ["Equity Capital"])
    reserves = latest_table_value(soup, ["Reserves"])
    equity = np.nan
    if pd.notna(equity_capital) and pd.notna(reserves):
        equity = equity_capital + reserves

    if pd.notna(borrowings) and pd.notna(equity) and equity != 0:
        return round(borrowings / equity, 4)
    return np.nan


def extract_promoter_holding(soup: BeautifulSoup) -> float:
    return latest_table_value(soup, ["Promoters", "Promoter"])


def scrape_ticker(session: requests.Session, ticker: str) -> dict:
    ticker = normalize_ticker(ticker)
    result = {
        "Ticker": ticker,
        "Market_Cap_Cr": np.nan,
        "ROCE_Pct": np.nan,
        "Debt_to_Equity": np.nan,
        "Promoter_Holding_Pct": np.nan,
        "Status": "OK",
    }

    html = fetch_company_html(session, ticker)
    if html is None:
        result["Status"] = "FAILED"
        return result

    try:
        soup = BeautifulSoup(html, "html.parser")
        page_text = soup.get_text(" ", strip=True)
        if "Consolidated Figures" not in page_text:
            warn(ticker, "consolidated figures marker not found; parsing available page anyway")

        top_ratios = extract_top_ratios(soup)
        result["Market_Cap_Cr"] = first_valid(
            top_ratios.get("market cap", np.nan),
            top_ratios.get("market capitalization", np.nan),
        )
        result["ROCE_Pct"] = first_valid(
            top_ratios.get("roce", np.nan),
            latest_table_value(soup, ["ROCE %", "ROCE"]),
        )
        result["Debt_to_Equity"] = extract_debt_to_equity(soup, top_ratios)
        result["Promoter_Holding_Pct"] = extract_promoter_holding(soup)

        for metric in ["Market_Cap_Cr", "ROCE_Pct", "Debt_to_Equity", "Promoter_Holding_Pct"]:
            if pd.isna(result[metric]):
                warn(ticker, f"missing metric: {metric}")

    except Exception as exc:
        warn(ticker, f"parse failed: {exc}")
        result["Status"] = "FAILED"

    return result


def run_screen(tickers: list[str]) -> pd.DataFrame:
    session = requests.Session()
    rows = []

    for idx, ticker in enumerate(tickers, start=1):
        clean = normalize_ticker(ticker)
        print(f"[{idx}/{len(tickers)}] Scraping {clean}...")
        rows.append(scrape_ticker(session, clean))
        time.sleep(REQUEST_DELAY_SECONDS)

    columns = [
        "Ticker",
        "Market_Cap_Cr",
        "ROCE_Pct",
        "Debt_to_Equity",
        "Promoter_Holding_Pct",
        "Status",
    ]
    return pd.DataFrame(rows, columns=columns)


def main() -> None:
    configure_stdout()
    print("=" * 72)
    print(" Quant Sniper v8 - Screener Fundamental Scraper")
    print("=" * 72)

    df = run_screen(TEST_TICKERS)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)

    print("\nFundamental screen:")
    print(df.to_string(index=False))
    print(f"\nSaved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
