"""
ipo_scraper.py — IPO Data Ingestion Pipeline (Semi-Manual Playwright)
═══════════════════════════════════════════════════════════════════════════════
Scrapes historical IPO data from Chittorgarh.com using Playwright in visual 
mode (headless=False) to allow manual Cloudflare Turnstile CAPTCHA solving.

Architecture:
  1. Iterate through year-specific archive pages (2017-2026)
  2. Handle pagination within each year (25 records/page)
  3. Extract issue_price, issue_size, listing_date from the table directly
  4. For LISTED IPOs, visit the subscription sub-page for QIB/HNI/RII data
  5. Calculate listing_gain_pct using yfinance (first trading day close vs issue price)
  6. Enrich with market regime context (Nifty 200-SMA, sector momentum)
  7. Save validated records to ipo_historical.json (resumable)
"""

import os
import sys
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

import json
import time
import random
import traceback
import re
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
import yfinance as yf
import pandas as pd
import numpy as np

# ─── Constants & Configuration ────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRESS_FILE = os.path.join(SCRIPT_DIR, "ipo_scrape_progress.json")
OUTPUT_FILE = os.path.join(SCRIPT_DIR, "ipo_historical.json")
ERRORS_FILE = os.path.join(SCRIPT_DIR, "ipo_data_errors.json")

BASE_URL = "https://www.chittorgarh.com"
# Archive page with ?year= parameter for year-specific filtering
ARCHIVE_URL_TEMPLATE = "https://www.chittorgarh.com/report/ipo-in-india-list-main-board-sme/82/mainboard/?year={year}"

# Which years to backfill (oldest to newest)
SCRAPE_YEARS = list(range(2017, 2027))

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Sector index tickers for 3-month momentum calculation
SECTOR_TICKERS = {
    'Financials': '^NSEBANK', 'IT': '^CNXIT', 'Healthcare': '^CNXPHARMA',
    'Auto': '^CNXAUTO', 'FMCG': '^CNXFMCG', 'Metal': '^CNXMETAL',
    'Realty': '^CNXREALTY', 'Energy': '^CNXENERGY', 'Infrastructure': '^CNXINFRA',
    'Media': '^CNXMEDIA', 'Default': '^NSEI'
}

# ─── Utilities ────────────────────────────────────────────────────────────────

def load_json(filepath, default):
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def random_delay(lo=2.0, hi=5.0):
    time.sleep(random.uniform(lo, hi))

def extract_float(s):
    """Pull a number out of a messy string (₹, commas, %, x, Cr, etc.)."""
    if not s:
        return None
    try:
        c = s.replace('₹','').replace('Rs','').replace(',','').replace('%','')
        c = c.replace('x','').replace('Cr','').replace('cr','').replace('Crores','')
        c = c.replace('crores','').replace('(','').replace(')','').strip()
        return float(c) if c and c not in ('-', 'NA', 'TBA', '') else None
    except (ValueError, AttributeError):
        return None

def parse_date(s):
    """Parse various date formats from Chittorgarh."""
    if not s or s.strip() in ('', '-', 'TBA', 'NA', '--'):
        return None
    s = s.strip()
    for fmt in ('%b %d, %Y', '%B %d, %Y', '%d-%b-%Y', '%Y-%m-%d', '%d/%m/%Y', '%d %b %Y'):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None

# ─── Cloudflare Turnstile Handler ─────────────────────────────────────────────

def handle_turnstile(page):
    """Detect Cloudflare Turnstile and pause for manual solving."""
    title = page.title().lower()
    snippet = page.content()[:3000].lower()
    if "just a moment" in title or ("cloudflare" in snippet and "challenge" in snippet):
        print("\n🚨 CAPTCHA DETECTED! Solve it in the browser, then click 'Resume' in the Playwright inspector.\n")
        page.pause()
        try:
            page.wait_for_function("document.title.toLowerCase().indexOf('just a moment') === -1", timeout=300000)
            print("✅ CAPTCHA cleared!")
            page.wait_for_load_state("domcontentloaded", timeout=15000)
            random_delay(1, 3)
        except Exception:
            raise Exception("CAPTCHA_NOT_CLEARED")

def get_soup(page, timeout=20000):
    """Wait for a table to render, then return BeautifulSoup of the page."""
    try:
        page.wait_for_selector("table", timeout=timeout)
    except Exception:
        pass
    return BeautifulSoup(page.content(), 'html.parser')

# ─── Market Data ──────────────────────────────────────────────────────────────

def get_listing_gain(symbol, issue_price, listing_date_str):
    """Calculate listing day gain% using yfinance."""
    if not symbol or not issue_price or not listing_date_str:
        return None, None
    try:
        dt = pd.to_datetime(listing_date_str)
        start, end = dt - timedelta(days=1), dt + timedelta(days=10)
        # If symbol is numeric, try .BO, otherwise try both
        suffixes = ['.BO'] if symbol.isdigit() else ['.NS', '.BO']
        for suffix in suffixes:
            df = yf.download(symbol + suffix, start=start, end=end, progress=False)
            if hasattr(df.columns, "droplevel"):
                try: df.columns = df.columns.droplevel("Ticker")
                except: pass
            if not df.empty:
                close = float(df.iloc[0]['Close'])
                gain = round(((close / issue_price) - 1) * 100, 2)
                return close, gain
    except Exception:
        pass
    return None, None

def get_market_context(listing_date_str, sector=None):
    """Market regime (Nifty vs 200-SMA) and momentum."""
    try:
        if not listing_date_str:
            return None, None, None
        dt = pd.to_datetime(listing_date_str)
        start, end = dt - timedelta(days=350), dt + timedelta(days=5)
        
        nifty = yf.download('^NSEI', start=start, end=end, progress=False)
        if hasattr(nifty.columns, "droplevel"):
            try: nifty.columns = nifty.columns.droplevel("Ticker")
            except: pass
        if nifty.empty:
            return None, None, None
        
        nifty['SMA_200'] = nifty['Close'].rolling(200).mean()
        past = nifty[nifty.index <= dt]
        if past.empty:
            return None, None, None
        
        latest = past.iloc[-1]
        sma = latest.get('SMA_200', np.nan)
        close = latest.get('Close', np.nan)
        regime = 1 if (not pd.isna(sma) and close > sma) else 0
        
        nifty_1m = round(float(((close / past.iloc[-20]['Close']) - 1) * 100), 2) if len(past) >= 20 else None
        
        sticker = SECTOR_TICKERS.get(sector, SECTOR_TICKERS['Default'])
        sec_3m = None
        if sticker != '^NSEI':
            sdf = yf.download(sticker, start=start, end=end, progress=False)
            if hasattr(sdf.columns, "droplevel"):
                try: sdf.columns = sdf.columns.droplevel("Ticker")
                except: pass
            sp = sdf[sdf.index <= dt]
            if len(sp) >= 60:
                sec_3m = round(float(((sp.iloc[-1]['Close'] / sp.iloc[-60]['Close']) - 1) * 100), 2)
        elif len(past) >= 60:
            sec_3m = round(float(((close / past.iloc[-60]['Close']) - 1) * 100), 2)
        
        return regime, nifty_1m, sec_3m
    except Exception as e:
        return None, None, None

# ─── Table Finder ─────────────────────────────────────────────────────────────

def find_ipo_table(soup):
    """Find the main IPO list table by checking header text."""
    for tbl in soup.find_all('table'):
        ths = [th.text.strip().lower().replace('▲▼','').strip() for th in tbl.find_all('th')]
        joined = ' '.join(ths)
        if 'company' in joined and ('listing date' in joined or 'issue price' in joined):
            return tbl, ths
    return None, []

def build_col_map(headers):
    """Map column names to their indices."""
    m = {}
    for i, h in enumerate(headers):
        if 'company' in h: m['company'] = i
        elif 'opening date' in h: m['open_date'] = i
        elif 'closing date' in h: m['close_date'] = i
        elif 'listing date' in h: m['listing_date'] = i
        elif 'issue price' in h: m['issue_price'] = i
        elif 'total issue' in h or 'issue amount' in h: m['issue_size'] = i
        elif 'listing at' in h: m['listing_at'] = i
    return m

# ─── Main Pipeline ────────────────────────────────────────────────────────────

def main_scraper():
    print("🚀 Starting IPO Data Ingestion Pipeline (Semi-Manual Playwright)")
    print(f"📅 Scraping years: {SCRAPE_YEARS[0]} – {SCRAPE_YEARS[-1]}")
    
    progress = load_json(PROGRESS_FILE, {"processed_urls": [], "completed_years": [], "last_run": None})
    historical_data = load_json(OUTPUT_FILE, [])
    error_logs = load_json(ERRORS_FILE, [])
    processed_set = set(progress.get("processed_urls", []))
    completed_years = set(progress.get("completed_years", []))
    
    total_valid = 0
    total_partial = 0
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"]
        )
        context = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1920, "height": 1080})
        page = context.new_page()
        
        try:
            for year in SCRAPE_YEARS:
                if year in completed_years:
                    print(f"\n⏭️ Year {year} already completed, skipping.")
                    continue
                    
                url = ARCHIVE_URL_TEMPLATE.format(year=year)
                print(f"\n{'='*60}")
                print(f"📅 YEAR {year}")
                print(f"📡 Navigating to {url}")
                
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                handle_turnstile(page)
                soup = get_soup(page)
                
                table, headers = find_ipo_table(soup)
                if not table:
                    print(f"  ❌ No IPO table found for {year}. Skipping year.")
                    # Dump debug info
                    for i, tbl in enumerate(soup.find_all('table')[:3]):
                        ths = [th.text.strip()[:40] for th in tbl.find_all(['th','td'])[:8]]
                        print(f"    Table {i}: {ths}")
                    continue
                
                col_map = build_col_map(headers)
                rows = table.find_all('tr')[1:]  # Skip header
                print(f"  📋 Found {len(rows)} IPOs for {year}")
                
                year_valid = 0
                year_partial = 0
                
                for row in rows:
                    cols = row.find_all('td')
                    if len(cols) < 5:
                        continue
                    
                    # ── Extract company name and link ─────────────────────
                    cidx = col_map.get('company', 0)
                    link = cols[cidx].find('a')
                    if not link:
                        continue
                    
                    href = link.get('href', '')
                    ipo_url = href if href.startswith('http') else BASE_URL + href
                    company = link.text.strip()
                    
                    if ipo_url in processed_set:
                        continue
                    
                    # ── Extract listing date — skip unlisted IPOs ─────────
                    ld_idx = col_map.get('listing_date', 3)
                    listing_date_raw = cols[ld_idx].text.strip() if ld_idx < len(cols) else ''
                    listing_dt = parse_date(listing_date_raw)
                    
                    if not listing_dt or listing_dt > datetime.now():
                        # Mark as processed so we don't retry
                        processed_set.add(ipo_url)
                        continue
                    
                    # ── Extract data from the table row ───────────────────
                    ip_idx = col_map.get('issue_price', 4)
                    issue_price = extract_float(cols[ip_idx].text) if ip_idx < len(cols) else None
                    
                    is_idx = col_map.get('issue_size', 5)
                    issue_size = extract_float(cols[is_idx].text) if is_idx < len(cols) else None
                    
                    la_idx = col_map.get('listing_at', 6)
                    listing_at = cols[la_idx].text.strip() if la_idx < len(cols) else ''
                    
                    print(f"  🔍 {company} | ₹{issue_price} | {listing_date_raw}")
                    
                    # ── Visit IPO detail page for subscription data ───────
                    qib, hni, rii, total_sub = None, None, None, None
                    symbol = None
                    listing_price = None
                    listing_gain = None
                    
                    try:
                        random_delay(1.5, 3.0)
                        page.goto(ipo_url, wait_until="domcontentloaded", timeout=60000)
                        handle_turnstile(page)
                        detail_soup = BeautifulSoup(page.content(), 'html.parser')
                        
                        # Extract symbol from detail page
                        for tbl in detail_soup.find_all('table'):
                            for r in tbl.find_all('tr'):
                                cells = r.find_all('td')
                                if len(cells) >= 2:
                                    key = cells[0].text.strip().lower()
                                    val = cells[1].text.strip()
                                    if 'nse symbol' in key or 'symbol' in key:
                                        parts = [p.strip() for p in val.replace(',', '/').split('/')]
                                        # find first non-numeric part for NSE symbol, fallback to first part (BSE code)
                                        symbol = next((p for p in parts if not p.isdigit() and p), parts[0]).upper()
                                        # handle edge cases like '(suspended)' 
                                        symbol = symbol.split('(')[0].strip()
                                    elif 'listing open' in key or 'listing price' in key:
                                        listing_price = extract_float(val)
                        
                        # Find subscription link and visit it
                        sub_link = None
                        for a in detail_soup.find_all('a'):
                            ahref = a.get('href', '')
                            if 'ipo_subscription' in ahref:
                                sub_link = ahref if ahref.startswith('http') else BASE_URL + ahref
                                break
                        
                        if sub_link:
                            random_delay(1.0, 2.0)
                            page.goto(sub_link, wait_until="domcontentloaded", timeout=60000)
                            handle_turnstile(page)
                            sub_soup = BeautifulSoup(page.content(), 'html.parser')
                            
                            for tbl in sub_soup.find_all('table'):
                                txt = tbl.text.lower()
                                if ('qib' in txt or 'qualified' in txt) and ('retail' in txt):
                                    for r in tbl.find_all('tr'):
                                        cells = r.find_all('td')
                                        if len(cells) >= 2:
                                            lbl = cells[0].text.strip().lower()
                                            v = cells[-1].text.strip()
                                            if 'qib' in lbl or 'qualified' in lbl:
                                                qib = extract_float(v)
                                            elif 'nii' in lbl or 'hni' in lbl or 'non-inst' in lbl:
                                                hni = extract_float(v)
                                            elif 'retail' in lbl or 'rii' in lbl:
                                                rii = extract_float(v)
                                            elif 'total' in lbl:
                                                total_sub = extract_float(v)
                                    if total_sub is not None:
                                        break
                    except Exception as e:
                        print(f"    ⚠️ Detail page error: {e}")
                    
                    # ── Calculate listing gain ────────────────────────────
                    if listing_price and issue_price:
                        listing_gain = round(((listing_price / issue_price) - 1) * 100, 2)
                    elif symbol and issue_price:
                        listing_price, listing_gain = get_listing_gain(symbol, issue_price, listing_date_raw)
                    
                    # ── Market context ────────────────────────────────────
                    regime, nif_1m, sec_3m = get_market_context(listing_date_raw)
                    
                    # ── Build record ──────────────────────────────────────
                    rec = {
                        "company_name": company,
                        "url": ipo_url,
                        "symbol": symbol,
                        "year": year,
                        "issue_price": issue_price,
                        "issue_size_cr": issue_size,
                        "listing_date": listing_date_raw,
                        "listing_at": listing_at,
                        "listing_price": listing_price,
                        "listing_gain_pct": listing_gain,
                        "qib_subscription": qib,
                        "hni_subscription": hni,
                        "rii_subscription": rii,
                        "total_subscription": total_sub,
                        "market_regime": regime,
                        "nifty_1m_return": nif_1m,
                        "sector_3m_return": sec_3m,
                        "scraped_at": datetime.now().isoformat()
                    }
                    
                    # ── Validation (relaxed — partial data is saved) ──────
                    missing = []
                    if rec['listing_gain_pct'] is None: missing.append('listing_gain')
                    if not rec['total_subscription']: missing.append('subscription')
                    if rec['issue_price'] is None: missing.append('issue_price')
                    
                    historical_data.append(rec)
                    
                    if missing:
                        error_logs.append({"company": company, "missing": missing, "url": ipo_url})
                        print(f"    ⚠️ PARTIAL: {company} (Missing: {missing})")
                        year_partial += 1
                    else:
                        print(f"    ✅ FULL: {company} → Gain: {listing_gain}%, Sub: {total_sub}x")
                        year_valid += 1
                    
                    # ── Persist after every IPO ───────────────────────────
                    processed_set.add(ipo_url)
                    progress["processed_urls"] = list(processed_set)
                    progress["last_run"] = datetime.now().isoformat()
                    save_json(PROGRESS_FILE, progress)
                    save_json(OUTPUT_FILE, historical_data)
                    save_json(ERRORS_FILE, error_logs)
                    
                    # ── Navigate back to year page ────────────────────────
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    handle_turnstile(page)
                    soup = get_soup(page)
                    table, _ = find_ipo_table(soup)
                    if not table:
                        print(f"    ⚠️ Lost table after nav back. Breaking year {year}.")
                        break
                
                # Mark year as completed
                completed_years.add(year)
                progress["completed_years"] = list(completed_years)
                save_json(PROGRESS_FILE, progress)
                
                total_valid += year_valid
                total_partial += year_partial
                print(f"  📊 Year {year} done: {year_valid} full, {year_partial} partial")
                
        except Exception as e:
            print(f"\n❌ Pipeline Error: {e}")
            traceback.print_exc()
        finally:
            browser.close()
    
    print(f"\n{'='*60}")
    print(f"✅ Pipeline Complete.")
    print(f"📊 Fully Valid: {total_valid}")
    print(f"⚠️ Partial: {total_partial}")
    print(f"📁 Total in DB: {len(historical_data)}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main_scraper()
