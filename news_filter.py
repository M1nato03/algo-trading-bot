"""
news_filter.py — Sector-Level News Veto for Paper Trading
══════════════════════════════════════════════════════════
Step 1: Fetch last 30 days of headlines from free RSS feeds
Step 2: Classify each headline via Gemini API (sector + sentiment)
Step 3: Veto sectors with 3+ HIGH-confidence NEGATIVE headlines
Step 4: Expose is_sector_vetoed() for paper_trader.py integration

Usage:
  python news_filter.py --test      Show current vetoed sectors
  python news_filter.py --refresh   Force re-fetch + re-classify

Env:
  GEMINI_API_KEY   Your Gemini API key (free tier is fine)

Caching:
  news_cache.json       Raw headlines (24-hour TTL)
  news_sentiment.json   Classified results (24-hour TTL)

Built by: Jenil (IITRAM) — Algo Trading Portfolio
"""

import json
import os
import sys
import time
import re
import argparse
from datetime import datetime, timedelta
from typing import Optional
import warnings

warnings.filterwarnings('ignore')

# ─── Load .env file (GEMINI_API_KEY lives here) ─────────────
try:
    from dotenv import load_dotenv
    # Load from the same directory as this script
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass  # dotenv not installed — fall back to real env vars only

# ─── Constants ──────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
NEWS_CACHE_FILE = os.path.join(SCRIPT_DIR, "news_cache.json")
SENTIMENT_FILE  = os.path.join(SCRIPT_DIR, "news_sentiment.json")
CACHE_TTL_HOURS = 24  # Re-fetch after 24 hours

# Valid sectors (must match SECTOR_MAP in paper_trader.py)
VALID_SECTORS = [
    "BANKING", "IT", "METALS", "ENERGY", "FMCG", "AUTO", "PHARMA",
    "INFRA", "POWER", "FINANCIAL", "TELECOM", "CHEMICALS", "CEMENT",
    "CONSUMER", "HEALTHCARE", "DEFENCE", "ENGINEERING", "CAPGOODS",
    "REALESTATE", "EXCHANGE", "MEDIA", "BUILDING", "OTHER"
]

# Veto threshold: 3+ HIGH-confidence NEGATIVE headlines → sector vetoed
VETO_THRESHOLD = 3
LOOKBACK_DAYS  = 30

# RSS Feeds
RSS_FEEDS = [
    {
        "name": "Hindu BusinessLine Markets",
        "url": "https://www.thehindubusinessline.com/markets/stock-markets/?service=rss",
    },
    {
        "name": "LiveMint Markets",
        "url": "https://www.livemint.com/rss/markets",
    },
    {
        "name": "Business Standard Markets",
        "url": "https://www.business-standard.com/rss/markets-106.rss",
    },
]

# NSE corporate announcements API (not RSS, needs special handling)
NSE_API_URL = "https://www.nseindia.com/api/corporate-announcements?index=equities"


# ─── Step 1: News Fetching ──────────────────────────────────
def is_cache_fresh(filepath):
    """Check if cached file exists and is less than CACHE_TTL_HOURS old."""
    if not os.path.exists(filepath):
        return False
    try:
        data = json.load(open(filepath, encoding='utf-8'))
        cached_at = data.get("cached_at", "")
        if not cached_at:
            return False
        cached_time = datetime.fromisoformat(cached_at)
        return datetime.now() - cached_time < timedelta(hours=CACHE_TTL_HOURS)
    except Exception:
        return False


def fetch_rss_headlines():
    """Fetch headlines from RSS feeds using feedparser."""
    try:
        import feedparser
    except ImportError:
        print("  ⚠️ feedparser not installed. Run: pip install feedparser")
        return []

    headlines = []
    cutoff = datetime.now() - timedelta(days=LOOKBACK_DAYS)

    for feed_info in RSS_FEEDS:
        feed_name = feed_info["name"]
        feed_url = feed_info["url"]
        print(f"  📡 Fetching: {feed_name}...")

        try:
            feed = feedparser.parse(feed_url)
            count = 0
            for entry in feed.entries:
                # Parse published date
                pub_date = None
                if hasattr(entry, 'published_parsed') and entry.published_parsed:
                    try:
                        pub_date = datetime(*entry.published_parsed[:6])
                    except Exception:
                        pub_date = datetime.now()
                else:
                    pub_date = datetime.now()

                # Only keep headlines from last 30 days
                if pub_date < cutoff:
                    continue

                title = entry.get('title', '').strip()
                if not title or len(title) < 10:
                    continue

                headlines.append({
                    "title": title,
                    "source": feed_name,
                    "date": pub_date.isoformat(),
                    "link": entry.get('link', ''),
                })
                count += 1

            print(f"    ✅ {count} headlines from {feed_name}")
        except Exception as e:
            print(f"    ❌ Error fetching {feed_name}: {e}")

    return headlines


def fetch_nse_announcements():
    """Fetch NSE corporate announcements (JSON API, not RSS).
    Requires browser-like headers to avoid 403."""
    headlines = []
    try:
        import requests
    except ImportError:
        print("  ⚠️ requests not installed, skipping NSE announcements")
        return []

    print(f"  📡 Fetching: NSE Corporate Announcements...")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
    }

    try:
        # NSE requires a session to set cookies first
        session = requests.Session()
        session.get("https://www.nseindia.com", headers=headers, timeout=10)
        time.sleep(1)

        resp = session.get(NSE_API_URL, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            count = 0
            cutoff = datetime.now() - timedelta(days=LOOKBACK_DAYS)

            for item in data[:50]:  # Limit to 50 most recent
                title = item.get('desc', '').strip()
                symbol = item.get('symbol', '')
                date_str = item.get('an_dt', '')

                if not title or len(title) < 10:
                    continue

                # Parse date
                pub_date = datetime.now()
                try:
                    pub_date = datetime.strptime(date_str, "%d-%b-%Y")
                except Exception:
                    pass

                if pub_date < cutoff:
                    continue

                full_title = f"{symbol}: {title}" if symbol else title
                headlines.append({
                    "title": full_title,
                    "source": "NSE Announcements",
                    "date": pub_date.isoformat(),
                    "link": "",
                })
                count += 1

            print(f"    ✅ {count} announcements from NSE")
        else:
            print(f"    ❌ NSE API returned status {resp.status_code}")

    except Exception as e:
        print(f"    ❌ NSE fetch failed: {e}")

    return headlines


def fetch_all_headlines(force_refresh=False):
    """Fetch from all sources, with 24-hour caching."""
    # Check cache first
    if not force_refresh and is_cache_fresh(NEWS_CACHE_FILE):
        print(f"  📂 Using cached headlines (< {CACHE_TTL_HOURS}h old)")
        data = json.load(open(NEWS_CACHE_FILE, encoding='utf-8'))
        return data.get("headlines", [])

    print(f"\n🔄 Fetching fresh headlines (last {LOOKBACK_DAYS} days)...")

    headlines = []
    headlines.extend(fetch_rss_headlines())
    headlines.extend(fetch_nse_announcements())

    # Deduplicate by title
    seen = set()
    unique = []
    for h in headlines:
        key = h["title"][:80].lower()
        if key not in seen:
            seen.add(key)
            unique.append(h)

    # Save cache
    cache_data = {
        "cached_at": datetime.now().isoformat(),
        "total_headlines": len(unique),
        "headlines": unique,
    }
    with open(NEWS_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, indent=2, ensure_ascii=False)

    print(f"  💾 Cached {len(unique)} unique headlines to {NEWS_CACHE_FILE}")
    return unique


# ─── Step 2: Gemini API Classification ─────────────────────
def classify_headlines(headlines, force_refresh=False):
    """Classify each headline's sector + sentiment using Gemini API."""
    # Check sentiment cache
    if not force_refresh and is_cache_fresh(SENTIMENT_FILE):
        print(f"  📂 Using cached sentiment (< {CACHE_TTL_HOURS}h old)")
        data = json.load(open(SENTIMENT_FILE, encoding='utf-8'))
        return data.get("results", [])

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("  ⚠️ GEMINI_API_KEY not found in .env or environment")
        print("    Add GEMINI_API_KEY=your_key to the .env file next to news_filter.py")
        return []

    try:
        import google.generativeai as genai
    except ImportError:
        print("  ⚠️ google-generativeai not installed. Run: pip install google-generativeai")
        return []

    print(f"\n🤖 Classifying {len(headlines)} headlines via Gemini API...")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-2.0-flash')

    results = []
    errors = 0

    for i, h in enumerate(headlines):
        title = h["title"]

        # Construct the exact prompt the user specified
        prompt = (
            f"Analyze this financial news headline and return JSON only: "
            f"{{\"headline\": str, \"sector\": str, \"sentiment\": "
            f"\"POSITIVE\"/\"NEGATIVE\"/\"NEUTRAL\", \"confidence\": "
            f"\"HIGH\"/\"MEDIUM\"/\"LOW\"}}. "
            f"The sector MUST be one of: {', '.join(VALID_SECTORS)}. "
            f"If unsure of sector, use OTHER. "
            f"Headline: {title}"
        )

        # Retry with exponential backoff for Gemini free-tier quota errors
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = model.generate_content(prompt)
                text = response.text.strip()

                # Extract JSON from response (may be wrapped in ```json blocks)
                json_match = re.search(r'\{[^{}]+\}', text, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group())

                    # Validate and normalize sector
                    sector = parsed.get("sector", "OTHER").upper()
                    if sector not in VALID_SECTORS:
                        sector = "OTHER"

                    # Validate sentiment
                    sentiment = parsed.get("sentiment", "NEUTRAL").upper()
                    if sentiment not in ["POSITIVE", "NEGATIVE", "NEUTRAL"]:
                        sentiment = "NEUTRAL"

                    # Validate confidence
                    confidence = parsed.get("confidence", "LOW").upper()
                    if confidence not in ["HIGH", "MEDIUM", "LOW"]:
                        confidence = "LOW"

                    result = {
                        "headline": title,
                        "source": h.get("source", ""),
                        "date": h.get("date", ""),
                        "sector": sector,
                        "sentiment": sentiment,
                        "confidence": confidence,
                    }
                    results.append(result)

                    # Progress indicator
                    if (i + 1) % 5 == 0:
                        print(f"    ...classified {i+1}/{len(headlines)}")

                else:
                    errors += 1
                break  # Success — exit retry loop

            except Exception as e:
                err_msg = str(e).lower()
                # Detect quota/rate-limit errors and back off
                if "quota" in err_msg or "rate" in err_msg or "429" in err_msg or "resource" in err_msg:
                    wait_sec = 40 * (attempt + 1)  # 40s, 80s, 120s
                    print(f"    ⏳ Rate limit hit — waiting {wait_sec}s (attempt {attempt+1}/{max_retries})")
                    time.sleep(wait_sec)
                else:
                    errors += 1
                    if errors <= 3:
                        print(f"    ⚠️ API error on headline {i+1}: {e}")
                    break

        # Base delay between calls — free tier max 15 RPM = 4s minimum
        time.sleep(5)

    # Save results
    sentiment_data = {
        "cached_at": datetime.now().isoformat(),
        "total_classified": len(results),
        "errors": errors,
        "results": results,
    }
    with open(SENTIMENT_FILE, "w", encoding="utf-8") as f:
        json.dump(sentiment_data, f, indent=2, ensure_ascii=False)

    print(f"  💾 Classified {len(results)} headlines ({errors} errors)")
    print(f"     Saved to {SENTIMENT_FILE}")
    return results


# ─── Step 3: Sector Veto Logic ──────────────────────────────
def get_vetoed_sectors(results=None):
    """Check which sectors are vetoed based on classified headlines.
    A sector is VETOED if: 3+ HIGH confidence NEGATIVE headlines in last 30 days.

    Returns: dict of {sector: {"count": N, "headlines": [...]}}
    """
    if results is None:
        # Try loading from cache
        if os.path.exists(SENTIMENT_FILE):
            try:
                data = json.load(open(SENTIMENT_FILE, encoding='utf-8'))
                results = data.get("results", [])
            except Exception:
                return {}
        else:
            return {}

    if not results:
        return {}

    cutoff = datetime.now() - timedelta(days=LOOKBACK_DAYS)

    # Count HIGH confidence NEGATIVE headlines per sector
    sector_negatives = {}
    for r in results:
        # Check date is within lookback window
        try:
            date = datetime.fromisoformat(r.get("date", ""))
            if date < cutoff:
                continue
        except Exception:
            pass  # If date parsing fails, include it anyway

        if r.get("confidence") == "HIGH" and r.get("sentiment") == "NEGATIVE":
            sector = r.get("sector", "OTHER")
            if sector not in sector_negatives:
                sector_negatives[sector] = {"count": 0, "headlines": []}
            sector_negatives[sector]["count"] += 1
            sector_negatives[sector]["headlines"].append(r.get("headline", "")[:80])

    # Filter to sectors that meet the veto threshold
    vetoed = {}
    for sector, data in sector_negatives.items():
        if data["count"] >= VETO_THRESHOLD:
            vetoed[sector] = data

    return vetoed


def is_sector_vetoed(sector_name: str) -> bool:
    """Check if a specific sector is vetoed by news sentiment.
    This is the main function called by paper_trader.py.

    Returns True if vetoed, False if safe (or if data unavailable).
    Never blocks trades due to missing data / API failure — defaults to safe.
    """
    if not sector_name:
        return False

    sector_name = sector_name.upper()

    try:
        vetoed = get_vetoed_sectors()
        return sector_name in vetoed
    except Exception:
        # If anything fails, don't veto — capital preservation via non-blocking
        return False


def get_veto_summary() -> dict:
    """Get a summary of vetoed sectors with reasons.
    Returns: {"vetoed": {sector: {count, headlines}}, "safe": [sectors], "total_headlines": N}
    """
    # Load results
    results = []
    if os.path.exists(SENTIMENT_FILE):
        try:
            data = json.load(open(SENTIMENT_FILE, encoding='utf-8'))
            results = data.get("results", [])
        except Exception:
            pass

    vetoed = get_vetoed_sectors(results)

    # Count all sectors
    sector_counts = {}
    for r in results:
        s = r.get("sector", "OTHER")
        if s not in sector_counts:
            sector_counts[s] = {"positive": 0, "negative": 0, "neutral": 0, "total": 0}
        sector_counts[s]["total"] += 1
        sentiment = r.get("sentiment", "NEUTRAL").lower()
        if sentiment in sector_counts[s]:
            sector_counts[s][sentiment] += 1

    safe_sectors = [s for s in VALID_SECTORS if s not in vetoed]

    return {
        "vetoed": vetoed,
        "safe": safe_sectors,
        "total_headlines": len(results),
        "sector_breakdown": sector_counts,
    }


# ─── Step 4: CLI Interface ─────────────────────────────────
def run_test():
    """Show current vetoed sectors (--test mode)."""
    print(f"\n{'='*60}")
    print(f"  NEWS FILTER — SECTOR VETO STATUS")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*60}")

    # Fetch + classify if needed
    headlines = fetch_all_headlines()
    if not headlines:
        print("\n  ⚠️ No headlines available")
        print("  Make sure feedparser is installed and RSS feeds are accessible")
        return

    results = classify_headlines(headlines)

    # Show summary
    summary = get_veto_summary()

    print(f"\n📊 SENTIMENT OVERVIEW")
    print(f"  Total classified headlines: {summary['total_headlines']}")

    if summary['sector_breakdown']:
        print(f"\n  {'Sector':<14} | {'Positive':>8} | {'Negative':>8} | {'Neutral':>8} | {'Total':>5}")
        print(f"  {'-'*55}")
        for sector in sorted(summary['sector_breakdown'].keys()):
            data = summary['sector_breakdown'][sector]
            veto_tag = " ❌ VETOED" if sector in summary['vetoed'] else ""
            print(f"  {sector:<14} | {data['positive']:>8} | {data['negative']:>8} | "
                  f"{data['neutral']:>8} | {data['total']:>5}{veto_tag}")

    print(f"\n🚫 VETOED SECTORS (≥{VETO_THRESHOLD} HIGH-confidence NEGATIVE):")
    if summary['vetoed']:
        for sector, data in summary['vetoed'].items():
            print(f"  ❌ {sector}: {data['count']} negative headlines")
            for h in data['headlines'][:3]:
                print(f"     → {h}")
    else:
        print("  ✅ No sectors currently vetoed — all clear!")

    print(f"\n✅ SAFE SECTORS ({len(summary['safe'])}):")
    print(f"  {', '.join(summary['safe'][:10])}")
    if len(summary['safe']) > 10:
        print(f"  ...and {len(summary['safe']) - 10} more")

    print(f"\n{'='*60}")


def run_refresh():
    """Force re-fetch and re-classify all headlines."""
    print("🔄 Forcing full refresh (ignoring cache)...")
    headlines = fetch_all_headlines(force_refresh=True)
    if headlines:
        classify_headlines(headlines, force_refresh=True)
    run_test()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="News Filter — Sector Veto System")
    parser.add_argument("--test", action="store_true",
                       help="Show current vetoed sectors")
    parser.add_argument("--refresh", action="store_true",
                       help="Force re-fetch + re-classify all headlines")
    args = parser.parse_args()

    if args.refresh:
        run_refresh()
    elif args.test:
        run_test()
    else:
        # Default: just show status
        run_test()
