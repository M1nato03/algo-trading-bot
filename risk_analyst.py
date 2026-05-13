"""
risk_analyst.py - Safety policy layer for news-driven trading risk.

This module is intentionally conservative. The ML/news sentiment score can be
wrong, so this layer converts headlines into allowed actions with hard limits:
it may annotate, reduce size, block a fresh buy, or request human review.
It never recommends selling or liquidation from a headline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Optional


ACTION_ORDER = {
    "NO_ACTION": 0,
    "ANNOTATE_ONLY": 1,
    "REDUCE_SIZE": 2,
    "HUMAN_REVIEW": 3,
    "BLOCK_NEW_BUY": 4,
}

OFFICIAL_SOURCES = ("nse", "bse", "sebi", "exchange", "company filing")
HIGH_CRED_SOURCES = (
    "reuters",
    "bloomberg",
    "moneycontrol",
    "economic times",
    "et markets",
    "livemint",
    "hindu businessline",
    "business standard",
    "ndtv profit",
    "cnbc",
)

SEVERE_PATTERNS = {
    "fraud_regulatory": [
        r"\bfraud\b",
        r"\bsebi\b.*\b(bar|bars|barred|ban|bans|banned|restrain|restrains|penalt|probe|investigation)\b",
        r"\bforensic audit\b",
        r"\bed\b.*\b(raid|probe|investigation)\b",
        r"\bsfio\b",
    ],
    "solvency": [
        r"\bdefault\b",
        r"\binsolvenc",
        r"\bbankrupt",
        r"\bnclt\b",
        r"\bdebt restructuring\b",
        r"\bwilful defaulter\b",
    ],
    "governance": [
        r"\bauditor resign",
        r"\bresigns as auditor\b",
        r"\bgovernance concern",
        r"\bunable to obtain information\b",
    ],
    "pledge_stress": [
        r"\bpledge\b.*\b(rises|rise|increases|increase|invoked|sharp)\b",
        r"\bpledged shares\b.*\binvoked\b",
    ],
}

EARNINGS_NEGATIVE_PATTERNS = [
    r"\bmiss(es|ed)? estimates\b",
    r"\bearnings disappoint",
    r"\bprofit (falls|declines|drops|slumps)\b",
    r"\bmargin(s)? narrow",
    r"\bweak guidance\b",
    r"\bguidance cut\b",
]

MARKET_MOVE_ONLY_PATTERNS = [
    r"\bshares? (slide|slips|drop|fall|crash|tumble)",
    r"\bstock (slide|slips|drop|fall|crash|tumble)",
]

POSITIVE_FACT_PATTERNS = [
    r"\brecord\b",
    r"\bprofit (jumps|rises|up|beats)\b",
    r"\brevenue (jumps|rises|up|beats)\b",
    r"\bbeats estimates\b",
    r"\bwins? .* (order|contract|deal)\b",
]

MIXED_CONTEXT_PATTERNS = [
    r"\bdespite\b",
    r"\bless than expected\b",
    r"\bunchanged\b",
    r"\boperations normal\b",
    r"\bno casualties\b",
    r"\bex-dividend\b",
    r"\bbroker'?s call\b",
    r"\bneutral\b",
]

METAPHOR_PATTERNS = [
    r"\bdrops? a bomb\b",
    r"\bbombshell\b",
    r"\bfireworks\b",
    r"\bshock(er)?\b",
]

LAWSUIT_PATTERNS = [
    r"\blawsuit\b",
    r"\blegal notice\b",
    r"\bclass action\b",
]

SECTOR_ONLY_WORDS = [
    "bank nifty",
    "banks",
    "banking",
    "it sector",
    "software stocks",
    "auto sector",
    "metals",
    "steel",
    "aluminium",
    "pharma",
    "fmcg",
]

ALIASES: Dict[str, List[str]] = {
    "ADANIPOWER": ["adani power"],
    "COALINDIA": ["coal india"],
    "HDFCBANK": ["hdfc bank", "hdfc"],
    "ICICIBANK": ["icici bank", "icici"],
    "INFY": ["infosys"],
    "KPITTECH": ["kpit technologies", "kpit"],
    "RELIANCE": ["reliance industries", "reliance", "ril"],
    "RELIANCEPOWER": ["reliance power"],
    "SHREECEM": ["shree cement"],
    "TCS": ["tata consultancy", "tcs"],
    "WONDERLA": ["wonderla"],
    "YESBANK": ["yes bank", "yesbank"],
    "ZEEL": ["zee entertainment", "zee"],
}


@dataclass
class RiskAnalystDecision:
    ticker: str
    headline: str
    source: str
    action_allowed: str
    event_type: str
    sentiment: str
    materiality: str
    confidence: float
    relevance: float
    source_weight: float
    is_direct_entity_match: bool
    is_metaphor_or_slang: bool
    requires_confirmation: bool
    hard_block: bool
    rationale: str

    def to_dict(self) -> dict:
        return asdict(self)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _norm(text))


def _any_regex(patterns: Iterable[str], text: str) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _first_event(pattern_map: Dict[str, List[str]], text: str) -> Optional[str]:
    for event_type, patterns in pattern_map.items():
        if _any_regex(patterns, text):
            return event_type
    return None


def source_weight(source: str) -> float:
    s = _norm(source)
    if any(key in s for key in OFFICIAL_SOURCES):
        return 1.0
    if any(key in s for key in HIGH_CRED_SOURCES):
        return 0.85
    if "telegram" in s or "whatsapp" in s:
        return 0.2
    if "twitter" in s or s == "x":
        return 0.4
    return 0.3


def entity_relevance(headline: str, ticker: str, company_name: str = "") -> Dict[str, object]:
    text = _norm(headline)
    compact_text = _compact(headline)
    clean_ticker = ticker.replace(".NS", "").replace(".BO", "").upper()

    candidates = [clean_ticker.lower()]
    candidates.extend(ALIASES.get(clean_ticker, []))
    if company_name:
        candidates.append(company_name)

    direct_hits = []
    for candidate in candidates:
        c = _norm(candidate)
        if not c:
            continue
        if " " in c and c in text:
            direct_hits.append(c)
        elif _compact(c) and _compact(c) in compact_text:
            direct_hits.append(c)

    if direct_hits:
        return {"relevance": 1.0, "direct": True, "matched": sorted(set(direct_hits))}

    if any(word in text for word in SECTOR_ONLY_WORDS):
        return {"relevance": 0.3, "direct": False, "matched": ["sector_only"]}

    return {"relevance": 0.0, "direct": False, "matched": []}


def analyze_headline(
    headline: str,
    ticker: str,
    source: str = "",
    company_name: str = "",
) -> RiskAnalystDecision:
    """
    Classify a headline into a safe trading action.

    This function does not attempt to be an oracle. Its job is to stop dumb
    reactions to text while allowing severe, confirmed events to block new buys.
    """
    text = _norm(headline)
    clean_ticker = ticker.replace(".NS", "").replace(".BO", "").upper()
    src_weight = source_weight(source)
    rel = entity_relevance(headline, clean_ticker, company_name)
    relevance = float(rel["relevance"])
    direct = bool(rel["direct"])

    is_metaphor = _any_regex(METAPHOR_PATTERNS, text)
    is_mixed = _any_regex(MIXED_CONTEXT_PATTERNS, text)
    has_positive_fact = _any_regex(POSITIVE_FACT_PATTERNS, text)
    severe_event = _first_event(SEVERE_PATTERNS, text)
    earnings_negative = _any_regex(EARNINGS_NEGATIVE_PATTERNS, text)
    market_move_only = _any_regex(MARKET_MOVE_ONLY_PATTERNS, text)
    lawsuit = _any_regex(LAWSUIT_PATTERNS, text)

    if not direct:
        action = "ANNOTATE_ONLY" if relevance > 0 else "NO_ACTION"
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed=action,
            event_type="sector_or_unrelated",
            sentiment="neutral",
            materiality="low",
            confidence=0.75 if relevance == 0 else 0.6,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=False,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=True,
            hard_block=False,
            rationale="No direct company match; stock-level action is not allowed.",
        )

    if severe_event:
        official = src_weight >= 1.0
        action = "BLOCK_NEW_BUY" if official or src_weight >= 0.85 else "HUMAN_REVIEW"
        confidence = 0.92 if official else 0.82 if src_weight >= 0.85 else 0.65
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed=action,
            event_type=severe_event,
            sentiment="negative",
            materiality="high",
            confidence=confidence,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=not official,
            hard_block=action == "BLOCK_NEW_BUY",
            rationale="Severe risk event detected; only fresh buys may be blocked.",
        )

    if lawsuit:
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed="HUMAN_REVIEW",
            event_type="legal_risk",
            sentiment="negative",
            materiality="medium",
            confidence=0.72,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=True,
            hard_block=False,
            rationale="Legal risk is material but needs confirmation before blocking buys.",
        )

    if is_metaphor and not earnings_negative:
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed="ANNOTATE_ONLY",
            event_type="market_color_or_metaphor",
            sentiment="mixed",
            materiality="low",
            confidence=0.7,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=True,
            requires_confirmation=True,
            hard_block=False,
            rationale="Dramatic wording without a confirmed material event.",
        )

    if earnings_negative:
        if is_mixed or has_positive_fact:
            return RiskAnalystDecision(
                ticker=clean_ticker,
                headline=headline,
                source=source,
                action_allowed="ANNOTATE_ONLY",
                event_type="earnings_mixed",
                sentiment="mixed",
                materiality="medium",
                confidence=0.66,
                relevance=relevance,
                source_weight=src_weight,
                is_direct_entity_match=True,
                is_metaphor_or_slang=is_metaphor,
                requires_confirmation=True,
                hard_block=False,
                rationale="Negative wording is contradicted by positive or mixed context.",
            )
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed="REDUCE_SIZE",
            event_type="earnings_negative",
            sentiment="negative",
            materiality="medium",
            confidence=0.74,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=True,
            hard_block=False,
            rationale="Earnings weakness detected; sizing can be reduced but buys are not hard-blocked.",
        )

    if market_move_only:
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed="ANNOTATE_ONLY",
            event_type="price_move_only",
            sentiment="mixed" if has_positive_fact or is_mixed else "negative",
            materiality="low",
            confidence=0.62,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=True,
            hard_block=False,
            rationale="Price-move language alone is not a company risk event.",
        )

    if has_positive_fact:
        return RiskAnalystDecision(
            ticker=clean_ticker,
            headline=headline,
            source=source,
            action_allowed="NO_ACTION",
            event_type="positive_company_event",
            sentiment="positive",
            materiality="low",
            confidence=0.7,
            relevance=relevance,
            source_weight=src_weight,
            is_direct_entity_match=True,
            is_metaphor_or_slang=is_metaphor,
            requires_confirmation=False,
            hard_block=False,
            rationale="Positive company event; no risk block needed.",
        )

    return RiskAnalystDecision(
        ticker=clean_ticker,
        headline=headline,
        source=source,
        action_allowed="ANNOTATE_ONLY",
        event_type="unclassified_company_news",
        sentiment="neutral",
        materiality="low",
        confidence=0.55,
        relevance=relevance,
        source_weight=src_weight,
        is_direct_entity_match=True,
        is_metaphor_or_slang=is_metaphor,
        requires_confirmation=True,
        hard_block=False,
        rationale="Company was matched, but no clear material risk event was found.",
    )
