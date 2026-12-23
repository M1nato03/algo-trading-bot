"""
social_sentiment.py — Social Media Sentiment for Quant Sniper
═══════════════════════════════════════════════════════════════
Scrapes Reddit (PRAW) and Telegram (Telethon) for stock mentions,
scores them via FinBERT, and produces a combined social sentiment
score per stock in approved_universe.json.

Usage:
  python social_sentiment.py --run       Full pipeline
  python social_sentiment.py --test      Score 5 test stocks
  python social_sentiment.py --auth      One-time Telegram OTP login

Output: social_sentiment.json

Schedule: Daily Mon-Fri at 15:20 IST (before sentiment_engine at 15:30)

Built by: Jenil (IITRAM) — Quant Sniper Algo Trading Portfolio
"""

import json
import os
import re
import sys
import time
import argparse
import warnings
from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ─── Load .env ───────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

# ─── Paths ───────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
UNIVERSE_FILE = os.path.join(SCRIPT_DIR, "approved_universe.json")
OUTPUT_FILE = os.path.join(SCRIPT_DIR, "social_sentiment.json")
BLACKLIST_FILE = os.path.join(SCRIPT_DIR, "manipulation_blacklist.json")
SESSION_FILE = os.path.join(SCRIPT_DIR, "quant_sniper_telegram")

# ─── Reddit Config ───────────────────────────────────────────
REDDIT_SUBREDDITS = [
    "IndiaInvestments",
    "IndianStockMarket",
    "DalalStreetTalks",
]
REDDIT_POSTS_PER_SUB = 500       # Batch: pull top N, parse locally
REDDIT_LOOKBACK_HOURS = 48

# ─── Telegram Config ────────────────────────────────────────
# Public Indian stock market groups (read-only scraping)
TELEGRAM_GROUPS = [
    "CapitalVia",
    "INDIAN_STOCK_MSRKET_SR_BHARTIYA",
    "BankNifty_Hero_Zero_Nifty",
    "Nifty_Sensex_Intraday_Options",
    "Stock_Nifty_Calls_Market",
]
TELEGRAM_LOOKBACK_HOURS = 24
TELEGRAM_CREDIBILITY = 0.20
PUMP_MENTION_THRESHOLD = 5       # >5 mentions in 2h = pump signal
PUMP_WINDOW_HOURS = 2

# ─── Blend Weights ───────────────────────────────────────────
REDDIT_BLEND_WEIGHT = 0.70
TELEGRAM_BLEND_WEIGHT = 0.30

# ─── Short tickers that are common English words ─────────────
# These need stricter matching (require $ prefix or .NS suffix)
AMBIGUOUS_TICKERS = {
    "IDEA", "BEL", "SAIL", "PVR", "CAN", "CARE", "PAGE",
    "RAIN", "STAR", "SUN", "YES", "MAX", "JUST", "HAL",
    "NAM", "GET", "ACE", "RUN", "KEY", "BIG", "MAN",
}


# ═══════════════════════════════════════════════════════════════
# SECTION 1: Universe Loading & Ticker Regex
# ═══════════════════════════════════════════════════════════════

def load_universe() -> list:
    """Load stock tickers from approved_universe.json, clean suffixes."""
    try:
        with open(UNIVERSE_FILE, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        # Strip .NS / .BO / BSE code prefixes
        cleaned = []
        for s in raw:
            name = s.replace(".NS", "").replace(".BO", "")
            # Handle BSE code format like "532714.BO" → skip numeric-only
            if name.isdigit():
                continue
            cleaned.append(name.upper())
        return cleaned
    except Exception:
        return ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]


def build_ticker_patterns(tickers: list) -> dict:
    """
    Build strict regex patterns per ticker to avoid false positives.
    
    For normal tickers (len >= 4): \\bTICKER\\b (case-insensitive)
    For ambiguous/short tickers: require $TICKER or TICKER.NS context
    """
    patterns = {}
    for ticker in tickers:
        if ticker in AMBIGUOUS_TICKERS or len(ticker) <= 2:
            # Strict: only match $TICKER, TICKER.NS, or TICKER.BO
            pat = re.compile(
                rf'(?:\$|#){re.escape(ticker)}\b|'
                rf'\b{re.escape(ticker)}\.(?:NS|BO)\b',
                re.IGNORECASE
            )
        else:
            # Standard word-boundary match + cashtag
            pat = re.compile(
                rf'\b{re.escape(ticker)}\b|'
                rf'(?:\$|#){re.escape(ticker)}\b',
                re.IGNORECASE
            )
        patterns[ticker] = pat
    return patterns


def find_mentions(text: str, patterns: dict) -> list:
    """Find all ticker mentions in a text string. Returns list of tickers."""
    if not text:
        return []
    found = []
    for ticker, pat in patterns.items():
        if pat.search(text):
            found.append(ticker)
    return found


# ═══════════════════════════════════════════════════════════════
# SECTION 2: Reddit Scraper (PRAW — Batch-First)
# ═══════════════════════════════════════════════════════════════

def scrape_reddit(patterns: dict) -> dict:
    """
    Batch-first Reddit scraping:
    1. Pull top 500 hot posts from each subreddit (3 API calls total)
    2. Parse all post text locally for ticker mentions
    3. Return {ticker: [list of post dicts]}
    
    Each post dict: {text, upvote_ratio, num_comments, created_utc, subreddit}
    """
    # Check credentials
    client_id = os.environ.get("REDDIT_CLIENT_ID", "")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
    username = os.environ.get("REDDIT_USERNAME", "QuantSniper")

    if not client_id or not client_secret:
        print("  ⚠️  Reddit credentials missing (REDDIT_CLIENT_ID/SECRET)")
        print("     → Skipping Reddit scraping")
        return {}

    try:
        import praw
    except ImportError:
        print("  ⚠️  praw not installed. Run: pip install praw")
        return {}

    print(f"\n📱 REDDIT SCRAPER — {len(REDDIT_SUBREDDITS)} subreddits")

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=f"QuantSniper/1.0 by u/{username}",
        )
        reddit.read_only = True
    except Exception as e:
        print(f"  ❌ Reddit auth failed: {e}")
        return {}

    cutoff = datetime.now(timezone.utc) - timedelta(hours=REDDIT_LOOKBACK_HOURS)
    cutoff_ts = cutoff.timestamp()

    # {ticker: [post_dicts]}
    mentions = {t: [] for t in patterns}
    total_posts = 0
    matched_posts = 0

    for sub_name in REDDIT_SUBREDDITS:
        print(f"  📡 r/{sub_name}...", end=" ")
        try:
            subreddit = reddit.subreddit(sub_name)
            posts = list(subreddit.hot(limit=REDDIT_POSTS_PER_SUB))
            sub_matched = 0

            for post in posts:
                # Skip posts older than lookback window
                if post.created_utc < cutoff_ts:
                    continue

                total_posts += 1
                # Combine title + selftext for matching
                full_text = f"{post.title} {post.selftext or ''}"
                found_tickers = find_mentions(full_text, patterns)

                if found_tickers:
                    matched_posts += 1
                    sub_matched += 1
                    post_data = {
                        "text": full_text[:500],  # truncate for storage
                        "upvote_ratio": post.upvote_ratio,
                        "num_comments": post.num_comments,
                        "created_utc": post.created_utc,
                        "subreddit": sub_name,
                        "source": "reddit",
                    }
                    for ticker in found_tickers:
                        mentions[ticker].append(post_data)

            print(f"✅ {len(posts)} posts, {sub_matched} matched")

        except Exception as e:
            print(f"❌ Error: {e}")

        # Rate limit: respect PRAW's built-in limits + small buffer
        time.sleep(2)

    print(f"  📊 Total: {total_posts} recent posts, {matched_posts} with mentions")
    return mentions


# ═══════════════════════════════════════════════════════════════
# SECTION 3: Telegram Scraper (Telethon — Time-Bound)
# ═══════════════════════════════════════════════════════════════

def authenticate_telegram():
    """
    One-time interactive Telegram authentication.
    Run this ONCE manually before attaching to Task Scheduler:
        python social_sentiment.py --auth
    
    This creates a persistent .session file in the project directory.
    After this, all future runs will use the saved session automatically.
    """
    api_id = os.environ.get("TELEGRAM_API_ID", "")
    api_hash = os.environ.get("TELEGRAM_API_HASH", "")

    if not api_id or not api_hash:
        print("❌ TELEGRAM_API_ID and TELEGRAM_API_HASH required in .env")
        print("   Get them from https://my.telegram.org")
        return False

    try:
        from telethon.sync import TelegramClient
    except ImportError:
        print("❌ telethon not installed. Run: pip install telethon")
        return False

    print("🔐 Telegram Authentication")
    print("   You will receive an OTP on your Telegram app.")
    print(f"   Session will be saved to: {SESSION_FILE}.session")

    try:
        client = TelegramClient(SESSION_FILE, int(api_id), api_hash)
        client.start()
        me = client.get_me()
        print(f"   ✅ Authenticated as: {me.first_name} ({me.phone})")
        client.disconnect()
        return True
    except Exception as e:
        print(f"   ❌ Authentication failed: {e}")
        return False


def scrape_telegram(patterns: dict) -> tuple:
    """
    Time-bound Telegram scraping using Telethon:
    1. Connect using persistent .session file
    2. For each public group, fetch messages from last 24h using offset_date
    3. Parse for ticker mentions
    4. Track mention velocity (per 2-hour window) for pump detection
    
    Returns: (mentions_dict, velocity_dict)
      mentions: {ticker: [msg_dicts]}
      velocity: {ticker: {"max_2h_mentions": int, "is_pump": bool}}
    """
    api_id = os.environ.get("TELEGRAM_API_ID", "")
    api_hash = os.environ.get("TELEGRAM_API_HASH", "")

    if not api_id or not api_hash:
        print("  ⚠️  Telegram credentials missing (TELEGRAM_API_ID/HASH)")
        return {}, {}

    session_path = SESSION_FILE + ".session"
    if not os.path.exists(session_path):
        print("  ⚠️  Telegram session not found. Run: python social_sentiment.py --auth")
        return {}, {}

    try:
        from telethon.sync import TelegramClient
    except ImportError:
        print("  ⚠️  telethon not installed. Run: pip install telethon")
        return {}, {}

    print(f"\n📲 TELEGRAM SCRAPER — {len(TELEGRAM_GROUPS)} groups")

    mentions = {t: [] for t in patterns}
    # For velocity tracking: {ticker: {hour_bucket: count}}
    velocity_raw = {t: {} for t in patterns}

    try:
        client = TelegramClient(SESSION_FILE, int(api_id), api_hash)
        # Non-interactive: never call client.start() here. start() asks for a
        # phone/OTP on the console and hangs the scheduler when the session has
        # expired. If the session is not logged in, skip Telegram (scores = 0).
        client.connect()
        if not client.is_user_authorized():
            print("  ⚠️  Telegram session not logged in — skipping Telegram "
                  "(run: python social_sentiment.py --auth to re-login)")
            client.disconnect()
            return {}, {}
    except Exception as e:
        print(f"  ❌ Telegram connect failed: {e}")
        return {}, {}

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(hours=TELEGRAM_LOOKBACK_HOURS)
    total_msgs = 0
    matched_msgs = 0

    for group_name in TELEGRAM_GROUPS:
        print(f"  📡 @{group_name}...", end=" ")
        try:
            # Use iter_messages with offset_date to get only last 24h
            entity = client.get_entity(group_name)
            msg_count = 0
            grp_matched = 0

            for msg in client.iter_messages(entity, offset_date=cutoff, reverse=True):
                if msg.text is None:
                    continue
                # Stop if message is newer than now (shouldn't happen, safety)
                if msg.date and msg.date > now_utc:
                    break

                msg_count += 1
                total_msgs += 1
                found_tickers = find_mentions(msg.text, patterns)

                if found_tickers:
                    matched_msgs += 1
                    grp_matched += 1
                    msg_data = {
                        "text": msg.text[:500],
                        "created_utc": msg.date.timestamp() if msg.date else time.time(),
                        "group": group_name,
                        "source": "telegram",
                    }
                    for ticker in found_tickers:
                        mentions[ticker].append(msg_data)

                        # Velocity tracking: bucket by 2-hour windows
                        if msg.date:
                            bucket = msg.date.strftime("%Y-%m-%d_%H")
                            # Round to 2h bucket
                            hour = msg.date.hour
                            bucket_2h = f"{msg.date.strftime('%Y-%m-%d')}_{hour // 2 * 2:02d}"
                            velocity_raw[ticker][bucket_2h] = \
                                velocity_raw[ticker].get(bucket_2h, 0) + 1

            print(f"✅ {msg_count} msgs, {grp_matched} matched")

        except Exception as e:
            err_str = str(e)
            if "Could not find" in err_str or "No user" in err_str:
                print(f"⚠️  Group not found (may be private)")
            else:
                print(f"❌ Error: {e}")

        # Rate limit: 1 second between groups
        time.sleep(1)

    try:
        client.disconnect()
    except Exception:
        pass

    # Compute velocity summary per ticker
    velocity = {}
    for ticker in patterns:
        buckets = velocity_raw.get(ticker, {})
        max_2h = max(buckets.values()) if buckets else 0
        velocity[ticker] = {
            "max_2h_mentions": max_2h,
            "is_pump": max_2h >= PUMP_MENTION_THRESHOLD,
        }

    pump_flags = [t for t, v in velocity.items() if v["is_pump"]]
    if pump_flags:
        print(f"  🚨 PUMP SIGNALS: {', '.join(pump_flags)}")

    print(f"  📊 Total: {total_msgs} messages, {matched_msgs} with mentions")
    return mentions, velocity


# ═══════════════════════════════════════════════════════════════
# SECTION 4: Sentiment Scoring & EWMA Aggregation
# ═══════════════════════════════════════════════════════════════

def _get_scorer():
    """Import the FinBERT scorer from sentiment_engine.py."""
    try:
        from sentiment_engine import score_headline
        return score_headline
    except ImportError:
        print("  ⚠️  sentiment_engine.py not found — using neutral scores")
        return lambda text: 0.0


def score_mentions(mentions: dict, source: str, credibility_fn=None) -> dict:
    """
    Score all mentions for a source using FinBERT.
    
    Args:
        mentions: {ticker: [post/msg dicts]}
        source: "reddit" or "telegram"
        credibility_fn: function(post_dict) -> float (0-1)
    
    Returns: {ticker: {"score": float, "count": int, "scored_items": list}}
    """
    scorer = _get_scorer()
    results = {}

    total_to_score = sum(len(posts) for posts in mentions.values())
    if total_to_score == 0:
        return {}

    print(f"\n  🧠 Scoring {total_to_score} {source} mentions via FinBERT...")
    scored_count = 0

    for ticker, posts in mentions.items():
        if not posts:
            continue

        scored_items = []
        for post in posts:
            text = post.get("text", "")
            if len(text) < 10:
                continue

            # Score via FinBERT
            raw_score = scorer(text[:512])  # truncate to model max

            # Credibility weight
            if credibility_fn:
                cred = credibility_fn(post)
            else:
                cred = TELEGRAM_CREDIBILITY if source == "telegram" else 0.5

            weighted = raw_score * cred

            scored_items.append({
                "raw": raw_score,
                "credibility": round(cred, 3),
                "weighted": round(weighted, 4),
                "created_utc": post.get("created_utc", 0),
            })
            scored_count += 1

            if scored_count % 25 == 0:
                print(f"    ...scored {scored_count}/{total_to_score}")

        if scored_items:
            results[ticker] = {
                "scored_items": scored_items,
                "count": len(scored_items),
            }

    print(f"  ✅ Scored {scored_count} items")
    return results


def compute_ewma(scored_items: list, span_hours: float) -> float:
    """
    Compute Exponential Weighted Moving Average of sentiment scores.
    More recent posts get higher weight.
    
    Args:
        scored_items: list of dicts with 'weighted' and 'created_utc'
        span_hours: EWMA span in hours (e.g. 12h for Reddit, 6h for Telegram)
    
    Returns: EWMA score (float)
    """
    if not scored_items:
        return 0.0

    # Sort by time (oldest first)
    sorted_items = sorted(scored_items, key=lambda x: x.get("created_utc", 0))
    scores = [item["weighted"] for item in sorted_items]

    if len(scores) == 1:
        return scores[0]

    # EWMA with pandas-style alpha
    # alpha = 2 / (span + 1), where span = number of items scaled by time
    span = max(2, len(scores) * (span_hours / 24))
    alpha = 2.0 / (span + 1.0)

    ewma = scores[0]
    for s in scores[1:]:
        ewma = alpha * s + (1 - alpha) * ewma

    return round(ewma, 4)


def aggregate_scores(reddit_scored: dict, telegram_scored: dict,
                     velocity: dict, tickers: list) -> dict:
    """
    Aggregate per-ticker scores from Reddit and Telegram into
    combined social sentiment scores.
    
    Returns: {ticker: {reddit_score, telegram_score, combined, pump_flag, ...}}
    """
    results = {}

    for ticker in tickers:
        # Reddit EWMA (48h lookback, 12h span)
        reddit_data = reddit_scored.get(ticker, {})
        reddit_items = reddit_data.get("scored_items", [])
        reddit_score = compute_ewma(reddit_items, span_hours=12)
        reddit_count = reddit_data.get("count", 0)

        # Telegram EWMA (24h lookback, 6h span)
        tg_data = telegram_scored.get(ticker, {})
        tg_items = tg_data.get("scored_items", [])
        telegram_score = compute_ewma(tg_items, span_hours=6)
        tg_count = tg_data.get("count", 0)

        # Combined social score
        combined = (reddit_score * REDDIT_BLEND_WEIGHT +
                    telegram_score * TELEGRAM_BLEND_WEIGHT)

        # Pump flag from Telegram velocity
        vel = velocity.get(ticker, {})
        pump_flag = vel.get("is_pump", False)

        # Only include stocks that have at least 1 mention
        if reddit_count > 0 or tg_count > 0:
            results[ticker] = {
                "reddit_score": round(reddit_score, 4),
                "reddit_posts": reddit_count,
                "telegram_score": round(telegram_score, 4),
                "telegram_messages": tg_count,
                "combined_social_score": round(combined, 4),
                "pump_flag": pump_flag,
                "telegram_velocity": {
                    "max_2h_mentions": vel.get("max_2h_mentions", 0),
                },
            }

    return results


# ═══════════════════════════════════════════════════════════════
# SECTION 5: Output, Pump Flagging & CLI
# ═══════════════════════════════════════════════════════════════

def flag_pump_stocks(results: dict):
    """Add pump-flagged stocks to manipulation_blacklist.json."""
    pump_stocks = [t for t, d in results.items() if d.get("pump_flag")]
    if not pump_stocks:
        return

    print(f"\n  🚨 PUMP & DUMP FLAGS FROM TELEGRAM: {', '.join(pump_stocks)}")

    # Load existing blacklist
    blacklist = {"updated_at": "", "blacklisted": {}}
    if os.path.exists(BLACKLIST_FILE):
        try:
            with open(BLACKLIST_FILE, encoding='utf-8') as f:
                blacklist = json.load(f)
        except Exception:
            pass

    now = datetime.now()
    for stock in pump_stocks:
        if stock not in blacklist.get("blacklisted", {}):
            vel = results[stock].get("telegram_velocity", {})
            blacklist.setdefault("blacklisted", {})[stock] = {
                "flagged_date": now.isoformat(),
                "expires": (now + timedelta(days=30)).isoformat(),
                "reason": (f"Telegram pump signal: {vel.get('max_2h_mentions', 0)} "
                          f"mentions in 2h window + social score "
                          f"{results[stock].get('combined_social_score', 0):.2f}"),
                "source": "social_sentiment",
            }
            print(f"    🚫 {stock} → Added to 30-day blacklist")

    blacklist["updated_at"] = now.isoformat()
    tmp = BLACKLIST_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(blacklist, f, indent=2, ensure_ascii=False)
    os.replace(tmp, BLACKLIST_FILE)


def save_results(results: dict):
    """Save social sentiment results to social_sentiment.json."""
    output = {
        "updated_at": datetime.now().isoformat(),
        "total_stocks_with_mentions": len(results),
        "stocks": results,
    }
    tmp = OUTPUT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    os.replace(tmp, OUTPUT_FILE)
    print(f"\n  💾 Saved to {OUTPUT_FILE}")


def run_social_pipeline(test_mode: bool = False) -> dict:
    """
    Full social sentiment pipeline.
    Called standalone or imported by sentiment_engine.py.
    
    Returns: {ticker: social_score_dict}
    """
    start = time.time()
    print(f"\n{'='*60}")
    print(f"  SOCIAL SENTIMENT — {'TEST' if test_mode else 'DAILY'} RUN")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    print(f"{'='*60}")

    # Load universe
    if test_mode:
        tickers = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]
    else:
        tickers = load_universe()
    print(f"  Universe: {len(tickers)} stocks")

    # Build regex patterns
    patterns = build_ticker_patterns(tickers)

    # ── Reddit ────────────────────────────────────────────────
    reddit_mentions = scrape_reddit(patterns)

    # Score Reddit mentions (credibility = upvote_ratio)
    reddit_scored = score_mentions(
        reddit_mentions, "reddit",
        credibility_fn=lambda post: post.get("upvote_ratio", 0.5)
    )

    # ── Telegram ──────────────────────────────────────────────
    telegram_mentions, velocity = scrape_telegram(patterns)

    # Score Telegram mentions (fixed credibility = 0.20)
    telegram_scored = score_mentions(
        telegram_mentions, "telegram",
        credibility_fn=lambda _: TELEGRAM_CREDIBILITY
    )

    # ── Aggregate ─────────────────────────────────────────────
    results = aggregate_scores(reddit_scored, telegram_scored,
                               velocity, tickers)

    # ── Pump & Dump flagging ──────────────────────────────────
    flag_pump_stocks(results)

    # ── Save ──────────────────────────────────────────────────
    save_results(results)

    # ── Summary ───────────────────────────────────────────────
    elapsed = time.time() - start
    mentioned = len(results)
    pumps = sum(1 for d in results.values() if d.get("pump_flag"))

    print(f"\n{'='*60}")
    print(f"  SOCIAL SENTIMENT COMPLETE — {elapsed:.1f}s")
    print(f"  Stocks with mentions: {mentioned}/{len(tickers)}")
    print(f"  Pump flags: {pumps}")
    if results:
        top = sorted(results.items(),
                     key=lambda x: abs(x[1].get("combined_social_score", 0)),
                     reverse=True)[:5]
        print(f"\n  Top 5 by |social score|:")
        for t, d in top:
            print(f"    {t:12s} | Reddit: {d['reddit_score']:+.3f} "
                  f"({d['reddit_posts']}p) | TG: {d['telegram_score']:+.3f} "
                  f"({d['telegram_messages']}m) | Combined: "
                  f"{d['combined_social_score']:+.3f}"
                  f"{' 🚨PUMP' if d['pump_flag'] else ''}")
    print(f"{'='*60}\n")

    return results


# ─── CLI ──────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Social Sentiment — Quant Sniper"
    )
    parser.add_argument("--run", action="store_true",
                        help="Full social sentiment pipeline")
    parser.add_argument("--test", action="store_true",
                        help="Score 5 test stocks only")
    parser.add_argument("--auth", action="store_true",
                        help="One-time Telegram OTP authentication")
    args = parser.parse_args()

    if args.auth:
        authenticate_telegram()
    elif args.run:
        run_social_pipeline(test_mode=False)
    elif args.test:
        run_social_pipeline(test_mode=True)
    else:
        run_social_pipeline(test_mode=True)
