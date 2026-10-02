"""
sentiment_engine.py — Production Sentiment Scoring System for Quant Sniper
══════════════════════════════════════════════════════════════════════════════
Replaces the binary sector-veto system (news_filter.py) with a continuous,
per-stock sentiment scoring pipeline that integrates:

  1. FinBERT-India-v1 NLP model (HuggingFace) for headline scoring
  2. Source credibility weighting (NSE/SEBI > MC/ET > Reddit > Telegram)
  3. Relevance scoring (how much does an article focus on THIS stock?)
  4. Promoter pledging veto (Screener.in scrape, cached quarterly)
  5. Pump & dump detection (volume spike + extreme sentiment + no credible source)
  6. Indian Fear & Greed Index (VIX, SMA distance, A/D, Gold/NIFTY, highs/lows)
  7. Integration API: should_veto_stock() + get_position_size_multiplier()

Usage:
  python sentiment_engine.py --run       Full daily pipeline (all modules)
  python sentiment_engine.py --test      Show current scores for test stocks
  python sentiment_engine.py --fear      Show Fear & Greed Index only

Output files (all in SCRIPT_DIR):
  sentiment_scores.json           Per-stock daily sentiment scores
  fear_greed.json                 Daily macro Fear & Greed index
  pledging_data.json              Quarterly promoter pledge data
  manipulation_blacklist.json     Pump & dump flagged stocks (30-day expiry)

Schedule: Daily Mon-Fri at 15:00 IST (before paper_trader at 15:10)

Built by: Jenil (IITRAM) — Quant Sniper Algo Trading Portfolio
"""

import json
import os
import sys
import re
import time
import argparse
import warnings
from datetime import datetime, timedelta, date
from typing import Optional, Tuple

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

# ─── Load .env (GEMINI_API_KEY, etc.) ───────────────────────────────────────
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

# ─── Paths ──────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Input (reused from news_filter.py)
NEWS_CACHE_FILE = os.path.join(SCRIPT_DIR, "news_cache.json")

# Output files
SENTIMENT_SCORES_FILE     = os.path.join(SCRIPT_DIR, "sentiment_scores.json")
FEAR_GREED_FILE           = os.path.join(SCRIPT_DIR, "fear_greed.json")
PLEDGING_DATA_FILE        = os.path.join(SCRIPT_DIR, "pledging_data.json")
MANIPULATION_BLACKLIST_FILE = os.path.join(SCRIPT_DIR, "manipulation_blacklist.json")

# Cache TTLs
NEWS_CACHE_TTL_HOURS    = 24      # Re-fetch headlines after 24h
PLEDGING_REFRESH_DAYS   = 90      # Quarterly refresh of pledging data
BLACKLIST_EXPIRY_DAYS   = 30      # Pump-and-dump flags expire in 30 days

# ─── Sentiment Thresholds ───────────────────────────────────────────────────
VETO_SENTIMENT_THRESHOLD  = -0.3   # Stock sentiment < -0.3 → hard veto
PUMP_SENTIMENT_THRESHOLD  =  0.7   # Extreme positive = suspicious
PUMP_VOLUME_MULTIPLIER    =  3.0   # Volume > 3× 20-day avg
PLEDGE_VETO_PCT           = 25.0   # Promoter pledge > 25% → veto
PLEDGE_QOQ_INCREASE_VETO  =  5.0   # QoQ pledge increase > 5% → veto

# Fear & Greed thresholds (position sizing)
FG_EXTREME_FEAR   = 20    # F&G < 20 → reduce all positions by 50%
FG_EXTREME_GREED  = 80    # F&G > 80 → reduce all positions by 25%

# ─── RSS Feeds (reused from news_filter.py) ─────────────────────────────────
RSS_FEEDS = [
    {"name": "Hindu BusinessLine Markets",
     "url": "https://www.thehindubusinessline.com/markets/stock-markets/?service=rss"},
    {"name": "LiveMint Markets",
     "url": "https://www.livemint.com/rss/markets"},
    {"name": "Business Standard Markets",
     "url": "https://www.business-standard.com/rss/markets-106.rss"},
]
NSE_API_URL = "https://www.nseindia.com/api/corporate-announcements?index=equities"
LOOKBACK_DAYS = 30


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 1: FinBERT Model Loading (Lazy)
# ═══════════════════════════════════════════════════════════════════════════

# Global model references — loaded lazily on first call to score_headline()
_finbert_model = None
_finbert_tokenizer = None
_finbert_available = None   # None = not yet checked, True/False after check
_rule_fallback_used = False
_gemini_sentiment_disabled_reason = ""

RISK_ANALYSIS_KEYS = [
    "ticker",
    "event_type",
    "source_type",
    "is_metaphor_or_slang",
    "materiality",
    "confidence",
    "requires_confirmation",
    "action_allowed",
    "reason",
]
ALLOWED_RISK_ACTIONS = {
    "NO_ACTION",
    "ANNOTATE_ONLY",
    "BLOCK_NEW_BUY",
    "REDUCE_POSITION_SIZE",
    "HUMAN_REVIEW_REQUIRED",
}
ALLOWED_MATERIALITY = {"high", "medium", "low"}
ACTION_TO_LEGACY_SCORE = {
    "NO_ACTION": 0.0,
    "ANNOTATE_ONLY": 0.0,
    "BLOCK_NEW_BUY": -0.7,
    "REDUCE_POSITION_SIZE": -0.35,
    "HUMAN_REVIEW_REQUIRED": -0.15,
}
ALLOWED_SENTIMENT_LABELS = {"positive", "negative", "neutral"}
ALLOWED_SCORE_RISK_ACTIONS = {"NO_ACTION", "ANNOTATE_ONLY", "CAUTION", "BLOCK", "HUMAN_REVIEW_REQUIRED"}
RISK_ACTION_ALIASES = {
    "NONE": "NO_ACTION",
    "NO ACTION": "NO_ACTION",
    "WARN": "CAUTION",
    "WARNING": "CAUTION",
    "REDUCE_POSITION_SIZE": "CAUTION",
    "BLOCK_NEW_BUY": "BLOCK",
}
RISK_ACTION_TO_SCORE = {
    "NO_ACTION": 0.0,
    "ANNOTATE_ONLY": 0.15,
    "CAUTION": 0.55,
    "BLOCK": 0.9,
    "HUMAN_REVIEW_REQUIRED": 0.65,
}

POSITIVE_SENTIMENT_TERMS = {
    "surge": 0.45,
    "rally": 0.42,
    "gain": 0.35,
    "gains": 0.35,
    "green": 0.25,
    "rise": 0.32,
    "rises": 0.34,
    "jumps": 0.45,
    "soars": 0.55,
    "beats": 0.45,
    "beat": 0.4,
    "strong": 0.35,
    "growth": 0.35,
    "profit rises": 0.55,
    "profit jumps": 0.6,
    "net profit": 0.28,
    "record": 0.4,
    "upgrade": 0.45,
    "buy rating": 0.4,
    "headroom": 0.28,
    "positive": 0.32,
    "approval": 0.35,
    "approves": 0.35,
    "order win": 0.45,
    "wins order": 0.45,
    "dividend": 0.22,
    "bonus": 0.28,
    "expansion": 0.28,
    "awards": 0.24,
}

NEGATIVE_SENTIMENT_TERMS = {
    "slump": -0.55,
    "slumps": -0.55,
    "fall": -0.35,
    "falls": -0.38,
    "drops": -0.42,
    "decline": -0.36,
    "declines": -0.38,
    "dip": -0.25,
    "dips": -0.28,
    "profit dips": -0.55,
    "loss": -0.48,
    "weak": -0.4,
    "miss": -0.38,
    "downgrade": -0.5,
    "cautious": -0.35,
    "pressure": -0.32,
    "headwinds": -0.28,
    "outflows": -0.32,
    "weigh": -0.3,
    "weighs": -0.32,
    "shutdown": -0.35,
    "investigation": -0.65,
    "fraud": -0.85,
    "default": -0.85,
    "sebi": -0.45,
    "ban": -0.65,
    "resignation": -0.5,
    "debt stress": -0.75,
    "losing streak": -0.3,
    "fresh low": -0.42,
    "excluded": -0.35,
}


def _load_finbert():
    """
    Lazy-load the FinBERT-India-v1 model from HuggingFace.
    Sets global flags so subsequent calls skip the import.
    If torch/transformers are not installed, sets _finbert_available = False.
    """
    global _finbert_model, _finbert_tokenizer, _finbert_available

    if _finbert_available is not None:
        return _finbert_available

    try:
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification

        model_name = "Vansh180/FinBERT-India-v1"
        print(f"  🧠 Loading FinBERT model: {model_name}...")

        # Load from the local HuggingFace cache first. Without local_files_only,
        # from_pretrained asks the Hub for a newer revision even when the model is
        # fully cached, and on 2026-10-02 that request hung the 15:00 run for over
        # an hour. Go to the network only when the model is not cached yet.
        try:
            _finbert_tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
            _finbert_model = AutoModelForSequenceClassification.from_pretrained(
                model_name, local_files_only=True)
        except OSError:
            print("     (not in the local cache yet — downloading once from HuggingFace)")
            _finbert_tokenizer = AutoTokenizer.from_pretrained(model_name)
            _finbert_model = AutoModelForSequenceClassification.from_pretrained(model_name)
        _finbert_model.eval()   # inference mode — no grad tracking

        _finbert_available = True
        print(f"  ✅ FinBERT loaded successfully")
        return True

    except ImportError as e:
        print(f"  ⚠️ FinBERT unavailable (torch/transformers not installed): {e}")
        print(f"     → Falling back to Gemini API for sentiment scoring")
        _finbert_available = False
        return False

    except Exception as e:
        print(f"  ⚠️ FinBERT load failed: {e}")
        print(f"     → Falling back to Gemini API for sentiment scoring")
        _finbert_available = False
        return False


def _score_headline_finbert(text: str) -> float:
    """
    Score a single headline using FinBERT-India-v1.
    Returns a continuous score in [-1.0, +1.0].
    Formula: score = P(positive) - P(negative)

    Model output classes (standard FinBERT): [negative, neutral, positive]
    """
    return _score_headline_finbert_detail(text)["score"]


def _clamp_float(value, low: float = -1.0, high: float = 1.0, default: float = 0.0) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(low, min(high, parsed))


def _sentiment_label_from_score(score: float) -> str:
    if score > 0.1:
        return "positive"
    if score < -0.1:
        return "negative"
    return "neutral"


def _score_headline_finbert_detail(text: str) -> dict:
    """Return FinBERT numeric sentiment plus dashboard-friendly metadata."""
    import torch

    inputs = _finbert_tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=512,
        padding=True
    )

    with torch.no_grad():
        outputs = _finbert_model(**inputs)
        probs = torch.nn.functional.softmax(outputs.logits, dim=-1)

    # Read the class order from the model's own config. FinBERT-India-v1's
    # config.json says {0: positive, 1: neutral, 2: negative}; the old hardcoded
    # [negative, neutral, positive] order flipped the sign of every score.
    index = {str(lbl).lower(): int(i) for i, lbl in _finbert_model.config.id2label.items()}
    p_negative = probs[0][index["negative"]].item()
    p_neutral  = probs[0][index["neutral"]].item()
    p_positive = probs[0][index["positive"]].item()

    score = round(p_positive - p_negative, 4)
    label = _sentiment_label_from_score(score)
    confidence = {
        "positive": p_positive,
        "negative": p_negative,
        "neutral": p_neutral,
    }[label]

    return {
        "label": label,
        "score": score,
        "confidence": round(confidence, 4),
        "reason": "FinBERT numeric sentiment score.",
        "risk_action": "NO_ACTION",
        "risk_score": 0.0,
        "model": "FinBERT-India-v1",
    }


def _fallback_risk_analysis(ticker: str, reason: str) -> dict:
    """Fail closed into a non-execution risk annotation."""
    return {
        "ticker": (ticker or "UNKNOWN").upper(),
        "event_type": "unclassified",
        "source_type": "unknown",
        "is_metaphor_or_slang": False,
        "materiality": "low",
        "confidence": 0.0,
        "requires_confirmation": True,
        "action_allowed": "HUMAN_REVIEW_REQUIRED",
        "reason": reason[:240],
    }


def _extract_json_object(text: str) -> dict:
    """Parse a JSON object even if the model accidentally wraps it in fences."""
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        payload = json.loads(cleaned[start:end + 1])

    if not isinstance(payload, dict):
        raise ValueError("LLM response was not a JSON object.")
    return payload


def _coerce_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _normalize_risk_analysis(payload: dict, ticker: str) -> dict:
    """Enforce the exact institutional risk-analysis schema and enums."""
    normalized = {key: payload.get(key) for key in RISK_ANALYSIS_KEYS}
    normalized["ticker"] = str(normalized.get("ticker") or ticker or "UNKNOWN").upper()
    normalized["event_type"] = str(normalized.get("event_type") or "unclassified").strip().lower()
    normalized["source_type"] = str(normalized.get("source_type") or "unknown").strip().lower()
    normalized["is_metaphor_or_slang"] = _coerce_bool(normalized.get("is_metaphor_or_slang"))

    materiality = str(normalized.get("materiality") or "low").strip().lower()
    normalized["materiality"] = materiality if materiality in ALLOWED_MATERIALITY else "low"

    try:
        confidence = float(normalized.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
    normalized["confidence"] = round(max(0.0, min(1.0, confidence)), 4)

    normalized["requires_confirmation"] = _coerce_bool(normalized.get("requires_confirmation"))

    action = str(normalized.get("action_allowed") or "HUMAN_REVIEW_REQUIRED").strip().upper()
    if action not in ALLOWED_RISK_ACTIONS:
        action = "HUMAN_REVIEW_REQUIRED"
    normalized["action_allowed"] = action

    reason = str(normalized.get("reason") or "No usable numeric evidence supplied.").strip()
    normalized["reason"] = reason[:240]
    return normalized


def analyze_headline_risk(text: str, ticker: str = "UNKNOWN", source: str = "unknown") -> dict:
    """
    Gemini institutional risk-analysis call.

    Returns a strict JSON-compatible dict. The LLM is only allowed to classify
    risk and gate future buys; it must never output a direct buy/sell command.
    """
    clean_ticker = (ticker or "UNKNOWN").upper().replace(".NS", "").replace(".BO", "")
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return _fallback_risk_analysis(clean_ticker, "Gemini API key missing; human review required.")

    prompt = f"""
You are an institutional Indian equities Risk Analyst for Quant Sniper v8.
Analyze the news item for ticker {clean_ticker}.

Return ONLY valid JSON. Do not use markdown. Do not include comments.
The JSON object must contain exactly these keys:
{{
  "ticker": "string",
  "event_type": "string (e.g., earnings_miss, fraud_probe, macro_noise, analyst_downgrade)",
  "source_type": "string (e.g., official_filing, financial_media, social_rumor)",
  "is_metaphor_or_slang": "boolean",
  "materiality": "string (high, medium, low)",
  "confidence": "float (0.0 to 1.0)",
  "requires_confirmation": "boolean",
  "action_allowed": "string",
  "reason": "string (brief justification based on numbers vs adjectives)"
}}

Allowed action_allowed enum values:
- NO_ACTION: generic news, sector noise, or metaphors without data.
- ANNOTATE_ONLY: earnings meet expectations or minor analyst updates.
- BLOCK_NEW_BUY: severe events only: SEBI ban, fraud, auditor resignation, default.
- REDUCE_POSITION_SIZE: soft negatives: weak commentary, missed estimates, margin pressure.
- HUMAN_REVIEW_REQUIRED: contradictory data, unclear entity, unverified rumor, or ambiguous source.

Rules:
1. Numbers Beat Adjectives: Ignore dramatic words like "bomb", "crater", or "skyrocket".
   Look for actual percentages, reported figures, orders, profits, losses, margins, debt, defaults, or regulatory facts.
2. Entity Isolation: Only score the news if {clean_ticker} is the primary subject.
   Ignore general sector news and return NO_ACTION when the ticker is incidental.
3. No Liquidations: You are a risk analyst, not an execution algorithm. You cannot trigger a sell.
   Never output BUY, SELL, EXIT, LIQUIDATE, SHORT, or ADD.
4. For metaphors/slang without hard data, set is_metaphor_or_slang=true, materiality=low, action_allowed=NO_ACTION.
5. If facts conflict with the headline tone, set action_allowed=HUMAN_REVIEW_REQUIRED.

Source: {source}
Headline/Text: {text}
""".strip()

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        try:
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.0,
                    "response_mime_type": "application/json",
                },
            )
        except TypeError:
            response = model.generate_content(prompt)

        payload = _extract_json_object(response.text)
        return _normalize_risk_analysis(payload, clean_ticker)

    except Exception as exc:
        return _fallback_risk_analysis(clean_ticker, f"LLM risk parse failed: {exc}")


def _score_headline_gemini(text: str, ticker: str = "UNKNOWN", source: str = "unknown") -> float:
    """
    Legacy numeric fallback backed by a true sentiment scorer.
    Risk action is still produced for rich callers, but it no longer decides
    whether sentiment is zero.
    """
    analysis = analyze_headline_sentiment(text, ticker=ticker, source=source)
    return analysis["score"]


def _normalize_score_risk_action(value) -> str:
    action = str(value or "NO_ACTION").strip().upper()
    action = RISK_ACTION_ALIASES.get(action, action)
    if action not in ALLOWED_SCORE_RISK_ACTIONS:
        action = "HUMAN_REVIEW_REQUIRED"
    return action


def _normalize_sentiment_analysis(payload: dict, ticker: str) -> dict:
    """Validate Gemini sentiment output without letting risk flatten sentiment."""
    score = round(_clamp_float(payload.get("score"), -1.0, 1.0, 0.0), 4)
    label = str(payload.get("label") or _sentiment_label_from_score(score)).strip().lower()
    if label not in ALLOWED_SENTIMENT_LABELS:
        label = _sentiment_label_from_score(score)

    confidence = round(_clamp_float(payload.get("confidence"), 0.0, 1.0, 0.5), 4)
    risk_action = _normalize_score_risk_action(payload.get("risk_action"))
    risk_default = RISK_ACTION_TO_SCORE.get(risk_action, 0.0)
    risk_score = round(_clamp_float(payload.get("risk_score"), 0.0, 1.0, risk_default), 4)
    reason = str(payload.get("reason") or "Gemini numeric sentiment fallback.").strip()

    return {
        "label": label,
        "score": score,
        "confidence": confidence,
        "reason": reason[:240],
        "risk_action": risk_action,
        "risk_score": risk_score,
        "model": "Gemini-2.0-flash sentiment fallback",
        "ticker": (ticker or "UNKNOWN").upper(),
    }


def _rule_based_sentiment_analysis(text: str, ticker: str, reason: str) -> dict:
    """Deterministic numeric fallback when model/API scoring is unavailable."""
    global _rule_fallback_used
    _rule_fallback_used = True

    clean_ticker = (ticker or "UNKNOWN").upper()
    lowered = f" {text or ''} ".lower()
    score = 0.0
    matched_terms = []

    for term, weight in POSITIVE_SENTIMENT_TERMS.items():
        if term in lowered:
            score += weight
            matched_terms.append(term)

    for term, weight in NEGATIVE_SENTIMENT_TERMS.items():
        if term in lowered:
            score += weight
            matched_terms.append(term)

    score = round(_clamp_float(score, -0.75, 0.75, 0.0), 4)
    if matched_terms:
        confidence = round(min(0.65, 0.35 + abs(score) * 0.35), 4)
        rule_reason = f"Rule fallback matched: {', '.join(matched_terms[:5])}. {reason}"
    else:
        confidence = 0.2
        rule_reason = f"Rule fallback found no directional terms. {reason}"

    risk_action = "NO_ACTION"
    risk_score = 0.0
    severe_terms = {"fraud", "default", "investigation", "sebi", "ban", "resignation", "debt stress"}
    if any(term in matched_terms for term in severe_terms):
        risk_action = "CAUTION"
        risk_score = RISK_ACTION_TO_SCORE["CAUTION"]

    return {
        "label": _sentiment_label_from_score(score),
        "score": score,
        "confidence": confidence,
        "reason": rule_reason[:240],
        "risk_action": risk_action,
        "risk_score": risk_score,
        "model": "rule-based headline fallback",
        "ticker": clean_ticker,
    }


def _fallback_sentiment_analysis(ticker: str, reason: str, text: str = "") -> dict:
    if text:
        return _rule_based_sentiment_analysis(text, ticker, reason)

    return {
        "label": "neutral",
        "score": 0.0,
        "confidence": 0.0,
        "reason": reason[:240],
        "risk_action": "HUMAN_REVIEW_REQUIRED",
        "risk_score": RISK_ACTION_TO_SCORE["HUMAN_REVIEW_REQUIRED"],
        "model": "fallback-neutral",
        "ticker": (ticker or "UNKNOWN").upper(),
    }


def analyze_headline_sentiment(text: str, ticker: str = "UNKNOWN", source: str = "unknown") -> dict:
    """
    Gemini numeric sentiment fallback.

    This is separate from analyze_headline_risk(): sentiment answers
    bullish/bearish/neutral; risk answers dangerous enough to gate.
    """
    global _gemini_sentiment_disabled_reason

    clean_ticker = (ticker or "UNKNOWN").upper().replace(".NS", "").replace(".BO", "")
    if _gemini_sentiment_disabled_reason:
        return _fallback_sentiment_analysis(clean_ticker, _gemini_sentiment_disabled_reason, text)

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return _fallback_sentiment_analysis(clean_ticker, "Gemini API key missing.", text)

    prompt = f"""
You are an Indian equities sentiment scorer for Quant Sniper v8.
Score the headline for ticker {clean_ticker}.

Return ONLY valid JSON. Do not use markdown. Do not include comments.
The JSON object must contain exactly these keys:
{{
  "label": "positive | negative | neutral",
  "score": "float from -1.0 to 1.0",
  "confidence": "float from 0.0 to 1.0",
  "reason": "brief explanation",
  "risk_action": "NO_ACTION | ANNOTATE_ONLY | CAUTION | BLOCK | HUMAN_REVIEW_REQUIRED",
  "risk_score": "float from 0.0 to 1.0"
}}

Scoring rules:
1. Score sentiment, not trade action.
2. Positive scores mean the text is likely bullish for {clean_ticker}; negative scores mean likely bearish.
3. If {clean_ticker} is only incidental or entity relevance is weak, use label neutral, score near 0.0, and lower confidence.
4. Good orders, profit growth, sales growth, margin expansion, upgrades, approvals, or strong guidance should be positive.
5. Profit decline, weak sales, margin pressure, downgrades, debt stress, investigations, defaults, or regulatory trouble should be negative.
6. risk_action is a separate safety annotation. Do not set sentiment score to 0.0 only because risk_action is NO_ACTION.
7. Use BLOCK only for severe risk events such as fraud, default, auditor resignation, SEBI ban, or major regulatory action.

Source: {source}
Headline/Text: {text}
""".strip()

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        try:
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.0,
                    "response_mime_type": "application/json",
                },
            )
        except TypeError:
            response = model.generate_content(prompt)

        payload = _extract_json_object(response.text)
        return _normalize_sentiment_analysis(payload, clean_ticker)

    except Exception as exc:
        reason = f"Gemini sentiment parse failed: {exc}"
        reason_l = reason.lower()
        if "429" in reason_l or "quota" in reason_l or "rate limit" in reason_l:
            _gemini_sentiment_disabled_reason = (
                "Gemini sentiment disabled for this run after quota/rate-limit error."
            )
            reason = _gemini_sentiment_disabled_reason
        return _fallback_sentiment_analysis(clean_ticker, reason, text)


def score_headline_detail(text: str, ticker: str = "UNKNOWN", source: str = "unknown") -> dict:
    """Public rich API: numeric sentiment plus separate risk metadata."""
    if _load_finbert():
        try:
            return _score_headline_finbert_detail(text)
        except Exception as e:
            print(f"    ⚠️ FinBERT scoring failed: {e}, trying Gemini sentiment fallback")
            return analyze_headline_sentiment(text, ticker=ticker, source=source)
    return analyze_headline_sentiment(text, ticker=ticker, source=source)

def score_headline(text: str, ticker: str = "UNKNOWN", source: str = "unknown") -> float:
    """
    Public API: Score a headline using the best available model.
    FinBERT (primary) → Gemini API (fallback) → 0.0 (last resort)

    Returns: float in [-1.0, +1.0]
    """
    if _load_finbert():
        try:
            return _score_headline_finbert(text)
        except Exception as e:
            print(f"    ⚠️ FinBERT scoring failed: {e}, trying Gemini fallback")
            return _score_headline_gemini(text, ticker=ticker, source=source)
    else:
        return _score_headline_gemini(text, ticker=ticker, source=source)


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 2: Source Credibility Map
# ═══════════════════════════════════════════════════════════════════════════

# Credibility weights: how trustworthy is this news source?
# Higher = more reliable. Used as a multiplier on raw sentiment scores.
SOURCE_CREDIBILITY = {
    # Tier 1: Official filings (highest trust)
    "nse":              1.00,
    "nse announcements": 1.00,
    "sebi":             1.00,
    "bse":              1.00,

    # Tier 2: International wire services
    "reuters":          0.90,
    "bloomberg":        0.90,

    # Tier 3: Major Indian financial media
    "moneycontrol":     0.85,
    "economic times":   0.85,
    "et markets":       0.85,
    "livemint":         0.85,
    "livemint markets": 0.85,
    "hindu businessline": 0.85,
    "hindu businessline markets": 0.85,
    "business standard": 0.85,
    "business standard markets": 0.85,
    "ndtv profit":      0.80,
    "cnbc tv18":        0.80,

    # Tier 4: Social / Community (lower trust)
    "reddit":           0.50,
    "twitter":          0.40,
    "x":                0.40,

    # Tier 5: Manipulation-prone channels
    "telegram":         0.20,
    "whatsapp":         0.20,
}

# Default credibility for unknown sources
DEFAULT_CREDIBILITY = 0.30


def get_credibility(source_name: str) -> float:
    """
    Look up credibility weight for a news source.
    Uses case-insensitive substring matching for flexibility.

    Returns: float in [0.20, 1.00]
    """
    if not source_name:
        return DEFAULT_CREDIBILITY

    source_lower = source_name.lower().strip()

    # Exact match first
    if source_lower in SOURCE_CREDIBILITY:
        return SOURCE_CREDIBILITY[source_lower]

    # Substring match (e.g. "Hindu BusinessLine Markets" matches "hindu businessline")
    for key, weight in SOURCE_CREDIBILITY.items():
        if key in source_lower or source_lower in key:
            return weight

    return DEFAULT_CREDIBILITY


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 3: Relevance Scoring
# ═══════════════════════════════════════════════════════════════════════════

def calc_relevance(headline: str, stock_name: str, ticker: str = "") -> float:
    """
    Estimate how much a headline focuses on a specific stock vs general market.
    Uses keyword presence and simple Jaccard-like overlap.

    Args:
        headline:   The news headline text
        stock_name: Clean stock name (e.g. "RELIANCE", "HDFCBANK")
        ticker:     Full ticker (e.g. "RELIANCE.NS") — optional

    Returns: float in [0.0, 1.0]
      1.0 = headline is entirely about this stock
      0.5 = stock is mentioned but headline covers broader topic
      0.1 = general market headline, weak association
    """
    if not headline or not stock_name:
        return 0.1

    headline_upper = headline.upper()
    name_upper = stock_name.upper().replace(".NS", "").replace(".BO", "")

    # Direct mention of stock name in headline → high relevance
    if name_upper in headline_upper:
        # Check if the headline is MOSTLY about this stock
        words = headline_upper.split()
        name_words = name_upper.split()
        # If the stock name appears in the first 3 words → very relevant
        first_three = " ".join(words[:3])
        if name_upper in first_three:
            return 1.0
        return 0.8

    # Check for common variations — company short names
    # e.g. "RIL" for RELIANCE, "HDFC" for HDFCBANK, "Infosys" for INFY
    _name_variants = {
        "RELIANCE":    ["RIL", "RELIANCE INDUSTRIES", "MUKESH AMBANI"],
        "HDFCBANK":    ["HDFC BANK", "HDFC"],
        "ICICIBANK":   ["ICICI BANK", "ICICI"],
        "INFY":        ["INFOSYS"],
        "TCS":         ["TATA CONSULTANCY", "TCS"],
        "SBIN":        ["SBI", "STATE BANK"],
        "BAJFINANCE":  ["BAJAJ FINANCE", "BAJAJ FIN"],
        "HINDUNILVR":  ["HUL", "HINDUSTAN UNILEVER"],
        "ITC":         ["ITC LIMITED"],
        "KOTAKBANK":   ["KOTAK MAHINDRA", "KOTAK BANK"],
        "LT":          ["LARSEN", "L&T"],
        "MARUTI":      ["MARUTI SUZUKI"],
        "TITAN":       ["TITAN COMPANY"],
        "ADANIENT":    ["ADANI ENTERPRISES", "ADANI"],
        "ADANIPORTS":  ["ADANI PORTS"],
        "WIPRO":       ["WIPRO"],
        "TATAMOTORS":  ["TATA MOTORS"],
        "TATASTEEL":   ["TATA STEEL"],
    }

    variants = _name_variants.get(name_upper, [])
    for variant in variants:
        if variant in headline_upper:
            return 0.8

    # Sector-level mention (weak relevance)
    _sector_keywords = {
        "BANKING": ["BANK", "RBI", "CREDIT", "NPA", "LENDING"],
        "IT":      ["IT SECTOR", "TECH", "SOFTWARE", "DIGITAL"],
        "AUTO":    ["AUTO", "VEHICLE", "EV", "ELECTRIC"],
        "PHARMA":  ["PHARMA", "DRUG", "FDA", "HEALTHCARE"],
        "METALS":  ["METAL", "STEEL", "ALUMINIUM", "COPPER"],
        "ENERGY":  ["OIL", "GAS", "ENERGY", "CRUDE", "PETROLEUM"],
        "FMCG":    ["FMCG", "CONSUMER", "RETAIL"],
    }

    # Import sector map to check which sector this stock belongs to
    try:
        from sector_map import SECTOR_MAP
        stock_sector = SECTOR_MAP.get(name_upper, "OTHER")
        sector_keys = _sector_keywords.get(stock_sector, [])
        for kw in sector_keys:
            if kw in headline_upper:
                return 0.3   # sector-level, not stock-specific
    except ImportError:
        pass

    # No match at all — this headline probably isn't about this stock
    return 0.1


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 4: Per-Stock Sentiment Scoring
# ═══════════════════════════════════════════════════════════════════════════

def _load_news_cache() -> list:
    """Load cached headlines from news_cache.json (produced by news_filter.py or us)."""
    if not os.path.exists(NEWS_CACHE_FILE):
        return []
    try:
        with open(NEWS_CACHE_FILE, encoding='utf-8') as f:
            data = json.load(f)
        return data.get("headlines", [])
    except Exception:
        return []


def _is_cache_fresh(filepath: str, ttl_hours: int = 24) -> bool:
    """Check if a cached JSON file exists and is less than ttl_hours old."""
    if not os.path.exists(filepath):
        return False
    try:
        data = json.load(open(filepath, encoding='utf-8'))
        cached_at = data.get("updated_at", "")
        if not cached_at:
            return False
        cached_time = datetime.fromisoformat(cached_at)
        return datetime.now() - cached_time < timedelta(hours=ttl_hours)
    except Exception:
        return False


def fetch_headlines(force_refresh: bool = False) -> list:
    """
    Fetch headlines from RSS feeds + NSE announcements.
    Reuses the same logic as news_filter.py but saves to news_cache.json.
    """
    # Check cache first
    if not force_refresh and _is_cache_fresh(NEWS_CACHE_FILE, NEWS_CACHE_TTL_HOURS):
        print(f"  📂 Using cached headlines (< {NEWS_CACHE_TTL_HOURS}h old)")
        return _load_news_cache()

    print(f"\n🔄 Fetching fresh headlines (last {LOOKBACK_DAYS} days)...")

    headlines = []
    cutoff = datetime.now() - timedelta(days=LOOKBACK_DAYS)

    # ── RSS Feeds ────────────────────────────────────────────────────────────
    try:
        import feedparser
    except ImportError:
        print("  ⚠️ feedparser not installed. Run: pip install feedparser")
        feedparser = None

    if feedparser:
        for feed_info in RSS_FEEDS:
            feed_name = feed_info["name"]
            feed_url = feed_info["url"]
            print(f"  📡 Fetching: {feed_name}...")
            try:
                feed = feedparser.parse(feed_url)
                count = 0
                for entry in feed.entries:
                    pub_date = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        try:
                            pub_date = datetime(*entry.published_parsed[:6])
                        except Exception:
                            pub_date = datetime.now()
                    else:
                        pub_date = datetime.now()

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

    # ── NSE Corporate Announcements ──────────────────────────────────────────
    try:
        import requests
        print(f"  📡 Fetching: NSE Corporate Announcements...")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
        }
        session = requests.Session()
        session.get("https://www.nseindia.com", headers=headers, timeout=10)
        time.sleep(1)
        resp = session.get(NSE_API_URL, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            count = 0
            for item in data[:50]:
                title = item.get('desc', '').strip()
                symbol = item.get('symbol', '')
                date_str = item.get('an_dt', '')
                if not title or len(title) < 10:
                    continue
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
    except ImportError:
        print("  ⚠️ requests not installed — skipping NSE announcements")
    except Exception as e:
        print(f"    ❌ NSE fetch failed: {e}")

    # ── Deduplicate ──────────────────────────────────────────────────────────
    seen = set()
    unique = []
    for h in headlines:
        key = h["title"][:80].lower()
        if key not in seen:
            seen.add(key)
            unique.append(h)

    stale_cache = _load_news_cache()
    if not unique and stale_cache:
        print("  ⚠️ Fresh headline fetch returned 0 rows; using stale news_cache.json instead")
        return stale_cache

    # ── Save cache ───────────────────────────────────────────────────────────
    cache_data = {
        "cached_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "total_headlines": len(unique),
        "headlines": unique,
    }
    with open(NEWS_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, indent=2, ensure_ascii=False)

    print(f"  💾 Cached {len(unique)} unique headlines")
    return unique


def compute_stock_sentiment(stock_name: str, headlines: list) -> dict:
    """
    Compute the final weighted sentiment score for a single stock.

    Formula per headline:
      weighted = raw_score × credibility_weight × relevance_score

    Final stock score = mean of all weighted scores from relevant headlines.

    Returns: {
        "raw": float,          # Average raw FinBERT score
        "weighted": float,     # Average weighted score (raw × cred × rel)
        "credibility_avg": float,
        "headline_count": int,
        "headlines_used": list  # Top headlines that contributed
    }
    """
    if not headlines:
        return {"raw": 0.0, "weighted": 0.0, "credibility_avg": 0.0,
                "headline_count": 0, "headlines_used": [],
                "sentiment_score": 0.0, "sentiment_label": "neutral",
                "sentiment_confidence": 0.0, "risk_action": "NO_ACTION",
                "risk_score": 0.0}

    scores = []
    headlines_used = []

    for h in headlines:
        title = h.get("title", "")
        source = h.get("source", "")

        # Calculate relevance — skip if negligible
        relevance = calc_relevance(title, stock_name)
        if relevance < 0.2:
            continue

        # Score sentiment and keep risk as separate metadata.
        analysis = score_headline_detail(title, ticker=stock_name, source=source)
        raw_score = analysis.get("score", 0.0)
        confidence = analysis.get("confidence", 0.0)
        credibility = get_credibility(source)

        # Final weighted score for this headline
        weighted = raw_score * confidence * credibility * relevance

        scores.append({
            "raw": raw_score,
            "confidence": confidence,
            "credibility": credibility,
            "relevance": relevance,
            "weighted": weighted,
            "label": analysis.get("label", "neutral"),
            "risk_action": analysis.get("risk_action", "NO_ACTION"),
            "risk_score": analysis.get("risk_score", 0.0),
        })
        headlines_used.append({
            "title": title[:100],
            "source": source,
            "raw_score": round(raw_score, 3),
            "sentiment_label": analysis.get("label", "neutral"),
            "sentiment_confidence": round(confidence, 3),
            "weighted": round(weighted, 3),
            "risk_action": analysis.get("risk_action", "NO_ACTION"),
            "risk_score": round(analysis.get("risk_score", 0.0), 3),
            "reason": analysis.get("reason", "")[:140],
        })

    if not scores:
        return {"raw": 0.0, "weighted": 0.0, "credibility_avg": 0.0,
                "headline_count": 0, "headlines_used": [],
                "sentiment_score": 0.0, "sentiment_label": "neutral",
                "sentiment_confidence": 0.0, "risk_action": "NO_ACTION",
                "risk_score": 0.0}

    avg_raw = sum(s["raw"] for s in scores) / len(scores)
    avg_weighted = sum(s["weighted"] for s in scores) / len(scores)
    avg_cred = sum(s["credibility"] for s in scores) / len(scores)
    avg_confidence = sum(s["confidence"] for s in scores) / len(scores)
    max_risk = max(s["risk_score"] for s in scores)
    risk_action = max(scores, key=lambda s: s["risk_score"]).get("risk_action", "NO_ACTION")
    sentiment_label = _sentiment_label_from_score(avg_raw)

    return {
        "raw": round(avg_raw, 4),
        "sentiment_score": round(avg_raw, 4),
        "sentiment_label": sentiment_label,
        "sentiment_confidence": round(avg_confidence, 4),
        "weighted": round(avg_weighted, 4),
        "weighted_sentiment": round(avg_weighted, 4),
        "credibility_avg": round(avg_cred, 2),
        "risk_action": risk_action,
        "risk_score": round(max_risk, 4),
        "headline_count": len(scores),
        "headlines_used": headlines_used[:5],   # top 5 for display
    }


def compute_all_sentiment(stock_list: list, force_refresh: bool = False) -> dict:
    """
    Run sentiment scoring for a list of stocks.
    Fetches headlines, scores each stock, saves to sentiment_scores.json.

    Args:
        stock_list: List of stock names (e.g. ["RELIANCE", "HDFCBANK"])
        force_refresh: Force re-fetch of headlines

    Returns: dict of {ticker: score_dict}
    """
    print(f"\n📊 SENTIMENT SCORING — {len(stock_list)} stocks")
    print(f"{'='*60}")

    # Step 1: Fetch headlines
    headlines = fetch_headlines(force_refresh=force_refresh)
    if not headlines:
        print("  ⚠️ No headlines available — all scores default to 0.0")
        return {}

    print(f"\n  🧠 Scoring {len(stock_list)} stocks against {len(headlines)} headlines...")

    # Step 2: Score each stock (news-based)
    all_scores = {}
    for i, stock in enumerate(stock_list):
        if (i + 1) % 10 == 0:
            print(f"    ...scored {i+1}/{len(stock_list)}")
        all_scores[stock] = compute_stock_sentiment(stock, headlines)

    # Step 2.5: Load social sentiment scores (if available)
    social_scores = {}
    social_file = os.path.join(SCRIPT_DIR, "social_sentiment.json")
    if os.path.exists(social_file):
        try:
            with open(social_file, encoding='utf-8') as f:
                sdata = json.load(f)
            social_scores = sdata.get("stocks", {})
            print(f"  📱 Loaded social scores for {len(social_scores)} stocks")
        except Exception as e:
            print(f"  ⚠️  Could not load social_sentiment.json: {e}")

    # Step 2.6: Blend news + social → total_score per stock
    # Formula: total_score = news_score × 0.60 + social_score × 0.40
    for stock in all_scores:
        news_score = all_scores[stock].get("weighted", 0.0)
        social = social_scores.get(stock, {})
        social_combined = social.get("combined_social_score", 0.0)

        if social_combined != 0.0:
            total = news_score * 0.60 + social_combined * 0.40
        else:
            total = news_score  # no social data → use news only

        all_scores[stock]["news_score"] = round(news_score, 4)
        all_scores[stock]["reddit_score"] = social.get("reddit_score", 0.0)
        all_scores[stock]["telegram_score"] = social.get("telegram_score", 0.0)
        all_scores[stock]["combined_social_score"] = round(social_combined, 4)
        all_scores[stock]["total_score"] = round(total, 4)
        all_scores[stock]["pump_flag"] = social.get("pump_flag", False)

    # Step 3: Save to JSON
    output = {
        "updated_at": datetime.now().isoformat(),
        "total_stocks": len(all_scores),
        "total_headlines": len(headlines),
        "social_stocks_loaded": len(social_scores),
        "model": (
            "FinBERT-India-v1"
            if _finbert_available
            else "rule-based headline fallback"
            if _rule_fallback_used
            else "Gemini-2.0-flash (fallback)"
            if os.environ.get("GEMINI_API_KEY")
            else "rule-based headline fallback"
        ),
        "scores": all_scores,
    }
    with open(SENTIMENT_SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"  💾 Saved sentiment scores to {SENTIMENT_SCORES_FILE}")
    return all_scores


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 5: Promoter Pledging Veto (Screener.in)
# ═══════════════════════════════════════════════════════════════════════════

def _fetch_pledging_screener(stock_name: str) -> Optional[dict]:
    """
    Scrape promoter pledging percentage from Screener.in.
    Best-effort — returns None on any failure (fail-open).
    """
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        return None

    url = f"https://www.screener.in/company/{stock_name}/consolidated/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Look for "Promoter Pledging" or "Pledged percentage" in the page
        pledge_pct = None
        for li in soup.find_all("li"):
            text = li.get_text(strip=True).lower()
            if "pledg" in text and "%" in text:
                # Extract the percentage number
                match = re.search(r'([\d.]+)\s*%', li.get_text())
                if match:
                    pledge_pct = float(match.group(1))
                    break

        # Alternative: check in the shareholding table
        if pledge_pct is None:
            tables = soup.find_all("table")
            for table in tables:
                table_text = table.get_text().lower()
                if "pledg" in table_text:
                    cells = table.find_all("td")
                    for cell in cells:
                        match = re.search(r'([\d.]+)', cell.get_text())
                        if match:
                            val = float(match.group(1))
                            if 0 <= val <= 100:
                                pledge_pct = val
                                break

        if pledge_pct is not None:
            return {"pledge_pct": pledge_pct}
        return None

    except Exception:
        return None


def load_pledging_data() -> dict:
    """Load cached pledging data from pledging_data.json."""
    if os.path.exists(PLEDGING_DATA_FILE):
        try:
            with open(PLEDGING_DATA_FILE, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {"updated_at": "", "next_refresh": "", "stocks": {}}


def update_pledging_data(stock_list: list, force_refresh: bool = False) -> dict:
    """
    Fetch and cache promoter pledging data for a list of stocks.
    Only refreshes quarterly (90 days) unless force_refresh=True.

    Returns: dict with pledging info per stock
    """
    print(f"\n🏛️  PROMOTER PLEDGING CHECK — {len(stock_list)} stocks")

    data = load_pledging_data()

    # Check if refresh is needed
    if not force_refresh and data.get("next_refresh"):
        try:
            next_refresh = datetime.fromisoformat(data["next_refresh"])
            if datetime.now() < next_refresh:
                cached_count = len(data.get("stocks", {}))
                print(f"  📂 Using cached pledging data ({cached_count} stocks, refreshes {data['next_refresh'][:10]})")
                return data
        except Exception:
            pass

    print(f"  🔄 Refreshing pledging data from Screener.in...")
    stocks_data = data.get("stocks", {})

    for i, stock in enumerate(stock_list):
        if (i + 1) % 10 == 0:
            print(f"    ...checked {i+1}/{len(stock_list)}")

        result = _fetch_pledging_screener(stock)
        if result is not None:
            prev = stocks_data.get(stock, {})
            prev_pledge = prev.get("pledge_pct", 0.0)
            current_pledge = result["pledge_pct"]
            qoq_change = current_pledge - prev_pledge

            vetoed = (
                current_pledge > PLEDGE_VETO_PCT or
                qoq_change > PLEDGE_QOQ_INCREASE_VETO
            )

            stocks_data[stock] = {
                "pledge_pct": current_pledge,
                "prev_pledge_pct": prev_pledge,
                "qoq_change": round(qoq_change, 2),
                "vetoed": vetoed,
                "last_checked": datetime.now().isoformat(),
            }

            if vetoed:
                reason = []
                if current_pledge > PLEDGE_VETO_PCT:
                    reason.append(f"pledge {current_pledge:.1f}% > {PLEDGE_VETO_PCT}%")
                if qoq_change > PLEDGE_QOQ_INCREASE_VETO:
                    reason.append(f"QoQ increase {qoq_change:.1f}% > {PLEDGE_QOQ_INCREASE_VETO}%")
                print(f"    🚫 {stock}: PLEDGING VETO — {', '.join(reason)}")
        else:
            # Fail-open: can't scrape → don't veto
            if stock not in stocks_data:
                stocks_data[stock] = {
                    "pledge_pct": 0.0,
                    "prev_pledge_pct": 0.0,
                    "qoq_change": 0.0,
                    "vetoed": False,
                    "last_checked": datetime.now().isoformat(),
                    "scrape_failed": True,
                }

        # Rate limit: don't hammer Screener.in
        time.sleep(1)

    # Save
    data = {
        "updated_at": datetime.now().isoformat(),
        "next_refresh": (datetime.now() + timedelta(days=PLEDGING_REFRESH_DAYS)).isoformat(),
        "stocks": stocks_data,
    }
    with open(PLEDGING_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    vetoed_count = sum(1 for s in stocks_data.values() if s.get("vetoed"))
    print(f"  💾 Pledging data saved ({len(stocks_data)} stocks, {vetoed_count} vetoed)")
    return data


def is_pledge_vetoed(stock_name: str) -> Tuple[bool, str]:
    """
    Check if a stock is vetoed due to high promoter pledging.
    Reads from cached pledging_data.json. Never triggers a scrape.

    Returns: (vetoed: bool, reason: str)
    """
    data = load_pledging_data()
    stock_info = data.get("stocks", {}).get(stock_name, {})

    if stock_info.get("vetoed", False):
        pledge = stock_info.get("pledge_pct", 0)
        qoq = stock_info.get("qoq_change", 0)
        reasons = []
        if pledge > PLEDGE_VETO_PCT:
            reasons.append(f"Promoter pledge {pledge:.1f}% > {PLEDGE_VETO_PCT}%")
        if qoq > PLEDGE_QOQ_INCREASE_VETO:
            reasons.append(f"QoQ pledge increase {qoq:.1f}%")
        return True, "; ".join(reasons) if reasons else "Pledging veto"

    return False, ""


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 6: Pump & Dump Detection
# ═══════════════════════════════════════════════════════════════════════════

def load_blacklist() -> dict:
    """Load the manipulation blacklist from JSON."""
    if os.path.exists(MANIPULATION_BLACKLIST_FILE):
        try:
            with open(MANIPULATION_BLACKLIST_FILE, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {"updated_at": "", "blacklisted": {}}


def save_blacklist(data: dict):
    """Save manipulation blacklist atomically."""
    data["updated_at"] = datetime.now().isoformat()
    tmp = MANIPULATION_BLACKLIST_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, MANIPULATION_BLACKLIST_FILE)


def _clean_expired_blacklist(data: dict) -> dict:
    """Remove stocks whose blacklist period (30 days) has expired."""
    now = datetime.now()
    active = {}
    for stock, info in data.get("blacklisted", {}).items():
        try:
            expires = datetime.fromisoformat(info.get("expires", ""))
            if now < expires:
                active[stock] = info
            else:
                print(f"    🔓 {stock}: Blacklist expired ({info.get('expires', '')[:10]})")
        except Exception:
            active[stock] = info   # keep if can't parse
    data["blacklisted"] = active
    return data


def check_pump_dump(stock_name: str, sentiment_score: float,
                    headlines: list) -> bool:
    """
    Flag a stock as pump-and-dump if ALL 3 conditions are met:
      1. Volume spike > 3× the 20-day average
      2. Sentiment score > 0.7 (extremely positive)
      3. No credible news source (MC/ET/Reuters/Bloomberg are silent)

    Args:
        stock_name:      Clean ticker name (e.g. "XYZSTOCK")
        sentiment_score: The weighted sentiment from compute_stock_sentiment()
        headlines:       List of all fetched headlines

    Returns: True if flagged as pump-and-dump
    """
    # Condition 0 (NEW): Telegram velocity check — independent trigger
    # If Telegram shows >5 mentions in 2h AND no credible news, flag it
    try:
        social_file = os.path.join(SCRIPT_DIR, "social_sentiment.json")
        if os.path.exists(social_file):
            with open(social_file, encoding='utf-8') as f:
                sdata = json.load(f)
            stock_social = sdata.get("stocks", {}).get(stock_name, {})
            if stock_social.get("pump_flag", False):
                tg_vel = stock_social.get("telegram_velocity", {})
                max_2h = tg_vel.get("max_2h_mentions", 0)
                # Check if credible sources are silent (reuse condition 3 below)
                credible_sources = {"moneycontrol", "economic times", "et markets",
                                    "reuters", "bloomberg", "livemint", "business standard",
                                    "hindu businessline", "ndtv profit", "cnbc tv18",
                                    "nse announcements"}
                has_credible = False
                for h in headlines:
                    source_lower = h.get("source", "").lower()
                    relevance = calc_relevance(h.get("title", ""), stock_name)
                    if relevance >= 0.5:
                        for cs in credible_sources:
                            if cs in source_lower:
                                has_credible = True
                                break
                    if has_credible:
                        break
                if not has_credible:
                    print(f"    🚨 TELEGRAM PUMP ALERT: {stock_name}")
                    print(f"       {max_2h} mentions in 2h window + no credible news")
                    return True
    except Exception:
        pass  # social data unavailable — skip this check

    # Condition 2: Check extreme sentiment first (cheapest check)
    if sentiment_score <= PUMP_SENTIMENT_THRESHOLD:
        return False

    # Condition 3: Check if credible sources are covering this stock
    credible_sources = {"moneycontrol", "economic times", "et markets",
                        "reuters", "bloomberg", "livemint", "business standard",
                        "hindu businessline", "ndtv profit", "cnbc tv18",
                        "nse announcements"}
    has_credible_coverage = False
    for h in headlines:
        source_lower = h.get("source", "").lower()
        relevance = calc_relevance(h.get("title", ""), stock_name)
        if relevance >= 0.5:
            for cs in credible_sources:
                if cs in source_lower:
                    has_credible_coverage = True
                    break
        if has_credible_coverage:
            break

    if has_credible_coverage:
        return False   # credible sources are reporting → not a pump

    # Condition 1: Volume spike check
    try:
        import yfinance as yf
        df = yf.download(stock_name + ".NS", period="2mo", progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)

        if len(df) < 21:
            return False

        recent_vol = float(df["Volume"].iloc[-1])
        avg_vol_20 = float(df["Volume"].iloc[-21:-1].mean())

        if avg_vol_20 > 0 and recent_vol > PUMP_VOLUME_MULTIPLIER * avg_vol_20:
            print(f"    🚨 PUMP & DUMP ALERT: {stock_name}")
            print(f"       Volume: {recent_vol:,.0f} vs 20-day avg: {avg_vol_20:,.0f} "
                  f"({recent_vol/avg_vol_20:.1f}×)")
            print(f"       Sentiment: {sentiment_score:.2f} (> {PUMP_SENTIMENT_THRESHOLD})")
            print(f"       Credible coverage: NONE")
            return True

    except Exception as e:
        print(f"    ⚠️ Volume check failed for {stock_name}: {e}")

    return False


def run_pump_dump_scan(stock_list: list, sentiment_scores: dict,
                       headlines: list) -> dict:
    """
    Scan all stocks for pump-and-dump patterns.
    Add flagged stocks to manipulation_blacklist.json with 30-day expiry.

    Returns: updated blacklist dict
    """
    print(f"\n🕵️  PUMP & DUMP SCAN — {len(stock_list)} stocks")

    blacklist = load_blacklist()
    blacklist = _clean_expired_blacklist(blacklist)

    new_flags = 0
    for stock in stock_list:
        # Skip if already blacklisted
        if stock in blacklist.get("blacklisted", {}):
            continue

        score_data = sentiment_scores.get(stock, {})
        weighted_score = score_data.get("weighted", 0.0)

        if check_pump_dump(stock, weighted_score, headlines):
            expiry = (datetime.now() + timedelta(days=BLACKLIST_EXPIRY_DAYS)).isoformat()
            blacklist.setdefault("blacklisted", {})[stock] = {
                "flagged_date": datetime.now().isoformat(),
                "expires": expiry,
                "reason": (f"Volume spike > {PUMP_VOLUME_MULTIPLIER}× avg + "
                          f"sentiment {weighted_score:.2f} > {PUMP_SENTIMENT_THRESHOLD} + "
                          f"no credible source"),
                "sentiment_at_flag": round(weighted_score, 3),
            }
            new_flags += 1

    save_blacklist(blacklist)
    total = len(blacklist.get("blacklisted", {}))
    print(f"  💾 Blacklist updated: {new_flags} new flags, {total} total active")
    return blacklist


def is_blacklisted(stock_name: str) -> Tuple[bool, str]:
    """
    Check if a stock is on the manipulation blacklist.
    Returns: (is_blacklisted: bool, reason: str)
    """
    data = load_blacklist()
    data = _clean_expired_blacklist(data)
    info = data.get("blacklisted", {}).get(stock_name)

    if info:
        return True, info.get("reason", "Manipulation blacklist")
    return False, ""


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 7: Fear & Greed Index (Indian Markets)
# ═══════════════════════════════════════════════════════════════════════════

def _normalize_0_100(value: float, low: float, high: float,
                      invert: bool = False) -> float:
    """
    Normalize a value to the 0-100 scale.
    If invert=True, high raw values map to LOW scores (e.g. VIX → Fear).
    """
    if high == low:
        return 50.0   # midpoint if no range
    normalized = (value - low) / (high - low) * 100
    normalized = max(0.0, min(100.0, normalized))
    if invert:
        normalized = 100.0 - normalized
    return round(normalized, 1)


def _get_india_vix() -> Optional[float]:
    """Fetch India VIX from NSE via yfinance (^INDIAVIX)."""
    try:
        import yfinance as yf
        df = yf.download("^INDIAVIX", period="5d", progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        if not df.empty:
            return float(df["Close"].iloc[-1])
    except Exception:
        pass
    return None


def _get_nifty_sma_distance() -> Optional[float]:
    """Get NIFTY 50 distance from 200-SMA as a percentage."""
    try:
        from regime_manager import get_regime_from_cache
        r = get_regime_from_cache()
        if r and r.get("gap_pct") is not None:
            return r["gap_pct"]
    except ImportError:
        pass

    # Fallback: compute directly
    try:
        import yfinance as yf
        df = yf.download("^NSEI", period="18mo", progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        if len(df) >= 200:
            close = float(df["Close"].iloc[-1])
            sma200 = float(df["Close"].rolling(200).mean().iloc[-1])
            return round((close - sma200) / sma200 * 100, 2)
    except Exception:
        pass
    return None


def _get_advance_decline() -> Optional[float]:
    """
    Estimate advance/decline ratio from NIFTY 200 stocks.
    This is a proxy — true A/D data needs NSE live feed.
    Uses 1-day returns: positive return = advance, negative = decline.
    """
    try:
        import yfinance as yf
        # Use NIFTY 50 constituents as proxy
        tickers = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS",
                    "ICICIBANK.NS", "BHARTIARTL.NS", "ITC.NS", "SBIN.NS",
                    "LT.NS", "KOTAKBANK.NS", "HINDUNILVR.NS", "BAJFINANCE.NS",
                    "AXISBANK.NS", "MARUTI.NS", "TITAN.NS", "ADANIENT.NS",
                    "TATAMOTORS.NS", "SUNPHARMA.NS", "NTPC.NS", "WIPRO.NS"]

        advances = 0
        declines = 0
        for t in tickers:
            try:
                df = yf.download(t, period="5d", progress=False)
                if hasattr(df.columns, "droplevel"):
                    try:
                        df.columns = df.columns.droplevel("Ticker")
                    except (KeyError, Exception):
                        df.columns = df.columns.droplevel(-1)
                df.dropna(inplace=True)
                if len(df) >= 2:
                    ret = float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-2]) - 1
                    if ret > 0:
                        advances += 1
                    else:
                        declines += 1
            except Exception:
                continue

        total = advances + declines
        if total > 0:
            return advances / total
    except Exception:
        pass
    return None


def _get_gold_vs_nifty_14d() -> Optional[float]:
    """
    Calculate 14-day return spread: Gold return − NIFTY return.
    Positive = Gold outperforming (fear signal).
    """
    try:
        import yfinance as yf
        # Gold ETF as proxy for gold price
        gold = yf.download("GOLDBEES.NS", period="1mo", progress=False)
        nifty = yf.download("^NSEI", period="1mo", progress=False)

        for df in [gold, nifty]:
            if hasattr(df.columns, "droplevel"):
                try:
                    df.columns = df.columns.droplevel("Ticker")
                except (KeyError, Exception):
                    df.columns = df.columns.droplevel(-1)

        gold.dropna(inplace=True)
        nifty.dropna(inplace=True)

        if len(gold) >= 14 and len(nifty) >= 14:
            gold_ret = float(gold["Close"].iloc[-1]) / float(gold["Close"].iloc[-14]) - 1
            nifty_ret = float(nifty["Close"].iloc[-1]) / float(nifty["Close"].iloc[-14]) - 1
            return round((gold_ret - nifty_ret) * 100, 2)
    except Exception:
        pass
    return None


def _get_52w_highs_vs_lows() -> Optional[float]:
    """
    Estimate the ratio of stocks near 52-week highs vs lows.
    Proxy: from a sample of NIFTY 200 stocks, count how many are within
    5% of their 52-week high vs 5% of their 52-week low.
    Returns: ratio (0 = all near lows, 1.0 = all near highs)
    """
    try:
        import yfinance as yf
        sample = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS",
                   "ICICIBANK.NS", "ITC.NS", "SBIN.NS", "LT.NS",
                   "BAJFINANCE.NS", "MARUTI.NS", "TITAN.NS", "WIPRO.NS",
                   "HINDUNILVR.NS", "KOTAKBANK.NS", "AXISBANK.NS"]

        near_high = 0
        near_low = 0
        checked = 0

        for t in sample:
            try:
                df = yf.download(t, period="1y", progress=False)
                if hasattr(df.columns, "droplevel"):
                    try:
                        df.columns = df.columns.droplevel("Ticker")
                    except (KeyError, Exception):
                        df.columns = df.columns.droplevel(-1)
                df.dropna(inplace=True)
                if len(df) < 200:
                    continue

                current = float(df["Close"].iloc[-1])
                high_52 = float(df["High"].max())
                low_52 = float(df["Low"].min())

                checked += 1
                # Within 5% of 52-week high
                if current >= high_52 * 0.95:
                    near_high += 1
                # Within 5% of 52-week low
                if current <= low_52 * 1.05:
                    near_low += 1
            except Exception:
                continue

        if checked > 0:
            total_signals = near_high + near_low
            if total_signals > 0:
                return near_high / total_signals
            return 0.5   # neutral if no extremes
    except Exception:
        pass
    return None


def calc_fear_greed() -> dict:
    """
    Calculate the Indian Fear & Greed Index from 5 components.
    Each component is normalized to 0-100, equal weight.

    Components:
      1. India VIX — high VIX = fear (inverted)
      2. NIFTY vs 200-SMA distance — far below = fear
      3. Advance/Decline ratio — low = fear
      4. Gold vs NIFTY 14-day return — gold outperforming = fear (inverted)
      5. 52-week highs vs lows — more lows = fear

    Final score 0-100:
      <30  = Extreme Fear
      30-50 = Fear
      50-70 = Greed
      >70  = Extreme Greed

    Returns: dict with score, label, and all component values
    """
    print(f"\n😱📈 FEAR & GREED INDEX (Indian Markets)")
    print(f"{'='*60}")

    components = {}

    # ── Component 1: India VIX ────────────────────────────────────────────────
    print(f"  📊 Fetching India VIX...", end=" ")
    vix = _get_india_vix()
    if vix is not None:
        # VIX typically ranges 10-40 for India. Higher = more fear.
        # Invert: VIX 40 → score 0 (extreme fear), VIX 10 → score 100 (greed)
        vix_normalized = _normalize_0_100(vix, 10, 40, invert=True)
        components["vix"] = {"raw": round(vix, 2), "normalized": vix_normalized}
        print(f"VIX={vix:.1f} → {vix_normalized:.0f}/100")
    else:
        components["vix"] = {"raw": None, "normalized": 50.0}
        print(f"unavailable (using 50)")

    # ── Component 2: NIFTY vs 200-SMA distance ───────────────────────────────
    print(f"  📊 NIFTY vs 200-SMA...", end=" ")
    sma_dist = _get_nifty_sma_distance()
    if sma_dist is not None:
        # Range: -15% (severe crash) to +15% (strong bull)
        sma_normalized = _normalize_0_100(sma_dist, -15, 15)
        components["nifty_sma_distance"] = {"raw": sma_dist, "normalized": sma_normalized}
        print(f"gap={sma_dist:+.1f}% → {sma_normalized:.0f}/100")
    else:
        components["nifty_sma_distance"] = {"raw": None, "normalized": 50.0}
        print(f"unavailable (using 50)")

    # ── Component 3: Advance/Decline ratio ───────────────────────────────────
    print(f"  📊 Advance/Decline ratio...", end=" ")
    ad_ratio = _get_advance_decline()
    if ad_ratio is not None:
        # Range: 0 (all declining) to 1.0 (all advancing)
        ad_normalized = _normalize_0_100(ad_ratio, 0.2, 0.8)
        components["advance_decline"] = {"raw": round(ad_ratio, 3), "normalized": ad_normalized}
        print(f"A/D={ad_ratio:.2f} → {ad_normalized:.0f}/100")
    else:
        components["advance_decline"] = {"raw": None, "normalized": 50.0}
        print(f"unavailable (using 50)")

    # ── Component 4: Gold vs NIFTY 14-day return ─────────────────────────────
    print(f"  📊 Gold vs NIFTY 14d...", end=" ")
    gold_nifty = _get_gold_vs_nifty_14d()
    if gold_nifty is not None:
        # Range: -5% (NIFTY outperforming) to +5% (Gold outperforming = fear)
        # Invert: gold outperforming is a fear signal
        gn_normalized = _normalize_0_100(gold_nifty, -5, 5, invert=True)
        components["gold_vs_nifty"] = {"raw": gold_nifty, "normalized": gn_normalized}
        print(f"spread={gold_nifty:+.1f}% → {gn_normalized:.0f}/100")
    else:
        components["gold_vs_nifty"] = {"raw": None, "normalized": 50.0}
        print(f"unavailable (using 50)")

    # ── Component 5: 52-week highs vs lows ───────────────────────────────────
    print(f"  📊 52w Highs vs Lows...", end=" ")
    hl_ratio = _get_52w_highs_vs_lows()
    if hl_ratio is not None:
        # Range: 0 (all near lows) to 1.0 (all near highs)
        hl_normalized = _normalize_0_100(hl_ratio, 0, 1)
        components["highs_vs_lows"] = {"raw": round(hl_ratio, 3), "normalized": hl_normalized}
        print(f"ratio={hl_ratio:.2f} → {hl_normalized:.0f}/100")
    else:
        components["highs_vs_lows"] = {"raw": None, "normalized": 50.0}
        print(f"unavailable (using 50)")

    # ── Final composite score (equal weight) ─────────────────────────────────
    all_normalized = [c["normalized"] for c in components.values()]
    final_score = round(sum(all_normalized) / len(all_normalized), 1)

    # Label
    if final_score < 30:
        label = "Extreme Fear"
    elif final_score < 50:
        label = "Fear"
    elif final_score < 70:
        label = "Greed"
    else:
        label = "Extreme Greed"

    result = {
        "updated_at": datetime.now().isoformat(),
        "score": final_score,
        "label": label,
        "components": components,
    }

    # Save to JSON
    with open(FEAR_GREED_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"\n  {'='*40}")
    print(f"  FEAR & GREED INDEX: {final_score:.0f}/100 — {label}")
    print(f"  {'='*40}")
    print(f"  💾 Saved to {FEAR_GREED_FILE}")

    return result


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 8: Integration API (called by paper_trader.py & pool_b_scanner.py)
# ═══════════════════════════════════════════════════════════════════════════

def should_veto_stock(ticker: str) -> Tuple[bool, str]:
    """
    Master veto function — checks ALL veto conditions for a stock.
    Called by paper_trader.py and pool_b_scanner.py before any buy.

    Checks (in order):
      1. Manipulation blacklist (30-day ban)
      2. Promoter pledging > 25% or QoQ increase > 5%
      3. Sentiment score < -0.3

    Returns: (veto: bool, reason: str)
    Never raises — returns (False, "") on any infrastructure failure.
    """
    # Clean ticker name (strip .NS / .BO suffix)
    clean_name = ticker.replace(".NS", "").replace(".BO", "").upper()

    try:
        # Check 1: Manipulation blacklist
        blacklisted, bl_reason = is_blacklisted(clean_name)
        if blacklisted:
            return True, f"MANIPULATION BLACKLIST: {bl_reason}"

        # Check 2: Promoter pledging
        pledge_vetoed, pl_reason = is_pledge_vetoed(clean_name)
        if pledge_vetoed:
            return True, f"PLEDGING VETO: {pl_reason}"

        # Check 3: Sentiment score
        if os.path.exists(SENTIMENT_SCORES_FILE):
            try:
                with open(SENTIMENT_SCORES_FILE, encoding='utf-8') as f:
                    data = json.load(f)
                score_data = data.get("scores", {}).get(clean_name, {})
                weighted = score_data.get("weighted", 0.0)
                if weighted < VETO_SENTIMENT_THRESHOLD:
                    return True, (f"NEGATIVE SENTIMENT: score {weighted:.2f} < "
                                  f"threshold {VETO_SENTIMENT_THRESHOLD}")
            except Exception:
                pass   # Can't read sentiment → don't veto

        return False, ""

    except Exception as e:
        # Infrastructure failure → fail-open (never block trades due to bugs)
        print(f"  ⚠️ [sentiment_engine] Veto check error for {clean_name}: {e}")
        return False, ""


def get_position_size_multiplier() -> float:
    """
    Get position size adjustment based on Fear & Greed Index.
    Called by paper_trader.py to scale allocations.

    Returns:
      0.50 — if Fear & Greed < 20 (Extreme Fear → 50% reduction)
      0.75 — if Fear & Greed > 80 (Extreme Greed → 25% reduction)
      1.00 — normal conditions

    Never raises — returns 1.0 on any failure.
    """
    try:
        if not os.path.exists(FEAR_GREED_FILE):
            return 1.0

        with open(FEAR_GREED_FILE, encoding='utf-8') as f:
            data = json.load(f)

        score = data.get("score", 50)

        if score < FG_EXTREME_FEAR:
            print(f"  😱 Fear & Greed = {score:.0f} (EXTREME FEAR) → position sizes ×0.50")
            return 0.50
        elif score > FG_EXTREME_GREED:
            print(f"  🤑 Fear & Greed = {score:.0f} (EXTREME GREED) → position sizes ×0.75")
            return 0.75
        else:
            return 1.0

    except Exception:
        return 1.0


def get_full_report() -> dict:
    """
    Get a complete sentiment report for the dashboard.
    Reads all cached JSON files and assembles a summary.
    """
    report = {
        "sentiment_scores": {},
        "fear_greed": {},
        "pledging": {},
        "blacklist": {},
    }

    # Sentiment scores
    if os.path.exists(SENTIMENT_SCORES_FILE):
        try:
            with open(SENTIMENT_SCORES_FILE, encoding='utf-8') as f:
                report["sentiment_scores"] = json.load(f)
        except Exception:
            pass

    # Fear & Greed
    if os.path.exists(FEAR_GREED_FILE):
        try:
            with open(FEAR_GREED_FILE, encoding='utf-8') as f:
                report["fear_greed"] = json.load(f)
        except Exception:
            pass

    # Pledging
    if os.path.exists(PLEDGING_DATA_FILE):
        try:
            with open(PLEDGING_DATA_FILE, encoding='utf-8') as f:
                report["pledging"] = json.load(f)
        except Exception:
            pass

    # Blacklist
    if os.path.exists(MANIPULATION_BLACKLIST_FILE):
        try:
            with open(MANIPULATION_BLACKLIST_FILE, encoding='utf-8') as f:
                report["blacklist"] = json.load(f)
        except Exception:
            pass

    return report


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 9: CLI + Daily Runner
# ═══════════════════════════════════════════════════════════════════════════

def _get_stock_universe() -> list:
    """Load the approved universe of stocks to score."""
    universe_file = os.path.join(SCRIPT_DIR, "approved_universe.json")
    try:
        with open(universe_file, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        return [s.replace(".NS", "").replace(".BO", "") for s in raw]
    except Exception:
        # Fallback: default test stocks
        return ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]


def run_full_pipeline(force_refresh: bool = False):
    """
    Execute the full daily sentiment pipeline.
    Called by scheduler at 15:00 IST, before paper_trader at 15:10.

    Pipeline order:
      1. Fetch headlines (RSS + NSE)
      2. Score all stocks with FinBERT / Gemini
      3. Update promoter pledging data (quarterly)
      4. Scan for pump & dump patterns
      5. Calculate Fear & Greed Index
      6. Print summary
    """
    start_time = time.time()

    print(f"\n{'='*65}")
    print(f"  SENTIMENT ENGINE — DAILY RUN")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    print(f"{'='*65}")

    stock_list = _get_stock_universe()
    print(f"  Universe: {len(stock_list)} stocks")

    # Step 1-2: Fetch headlines & score all stocks
    headlines = fetch_headlines(force_refresh=force_refresh)

    # Step 2.5: Run social sentiment pipeline (Reddit + Telegram)
    print(f"\n📱 SOCIAL SENTIMENT MODULE")
    try:
        from social_sentiment import run_social_pipeline
        run_social_pipeline(test_mode=False)
    except ImportError:
        print("  ⚠️  social_sentiment.py not found — skipping social scores")
    except Exception as e:
        print(f"  ⚠️  Social sentiment failed (non-fatal): {e}")

    # Step 2.6: Score all stocks (will auto-load social_sentiment.json)
    sentiment_scores = compute_all_sentiment(stock_list, force_refresh=force_refresh)

    # Step 3: Promoter pledging (quarterly, cached)
    update_pledging_data(stock_list)

    # Step 4: Pump & dump scan
    run_pump_dump_scan(stock_list, sentiment_scores, headlines)

    # Step 5: Fear & Greed Index
    fg = calc_fear_greed()

    # Step 6: Summary
    elapsed = time.time() - start_time
    print(f"\n{'='*65}")
    print(f"  PIPELINE COMPLETE — {elapsed:.1f}s")
    print(f"{'='*65}")

    # Quick summary of vetoes
    veto_count = 0
    for stock in stock_list[:20]:   # check first 20 for display
        vetoed, reason = should_veto_stock(stock)
        if vetoed:
            veto_count += 1
            print(f"  🚫 {stock}: {reason}")

    print(f"\n  📊 Stocks scored:       {len(sentiment_scores)}")
    print(f"  🚫 Active vetoes:       {veto_count} (of top 20 checked)")
    print(f"  😱 Fear & Greed:        {fg.get('score', 'N/A')}/100 — {fg.get('label', 'N/A')}")
    print(f"  📐 Position multiplier: {get_position_size_multiplier():.2f}×")
    print(f"  ⏱️  Total time:          {elapsed:.1f}s")
    print(f"{'='*65}\n")


def run_test():
    """
    Test mode — score 5 stocks and display results.
    Quick diagnostic without running the full universe.
    """
    print(f"\n{'='*60}")
    print(f"  SENTIMENT ENGINE — TEST MODE")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*60}")

    test_stocks = ["RELIANCE", "HDFCBANK", "INFY", "TCS", "ICICIBANK"]

    # Score test stocks
    headlines = fetch_headlines()
    print(f"\n  🧠 Scoring {len(test_stocks)} test stocks...\n")

    for stock in test_stocks:
        result = compute_stock_sentiment(stock, headlines)
        vetoed, reason = should_veto_stock(stock)

        status = "🚫 VETOED" if vetoed else "✅ CLEAR"
        print(f"  {stock:12s} | Raw: {result['raw']:+.3f} | Weighted: {result['weighted']:+.3f} "
              f"| Headlines: {result['headline_count']} | {status}")
        if vetoed:
            print(f"  {'':12s} | Reason: {reason}")

    # Fear & Greed
    print()
    fg = calc_fear_greed()
    print(f"\n  Position size multiplier: {get_position_size_multiplier():.2f}×")
    print(f"{'='*60}\n")


def run_fear_only():
    """Show Fear & Greed Index only (quick check)."""
    calc_fear_greed()
    print(f"\n  Position size multiplier: {get_position_size_multiplier():.2f}×")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sentiment Engine — Quant Sniper")
    parser.add_argument("--run", action="store_true",
                        help="Full daily pipeline (all modules)")
    parser.add_argument("--test", action="store_true",
                        help="Score 5 test stocks + Fear & Greed")
    parser.add_argument("--fear", action="store_true",
                        help="Show Fear & Greed Index only")
    parser.add_argument("--refresh", action="store_true",
                        help="Force refresh all cached data")
    args = parser.parse_args()

    if args.run:
        run_full_pipeline(force_refresh=args.refresh)
    elif args.fear:
        run_fear_only()
    elif args.test:
        run_test()
    else:
        # Default: test mode
        run_test()
