from __future__ import annotations

import re
from typing import Dict, List, Tuple

INTENT_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    (
        "grade_simulator",
        re.compile(
            r"\b(spi|cpi|gpa|cgpa|grade\s*points?|calculate\s+my\s+(?:spi|cpi|grades?)|simulate\s+(?:spi|cpi|grades?)|"
            r"grading\s+(?:scale|simulator)|AA|AB|BB|BC|CC|CD|DD)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "faculty_matcher",
        re.compile(
            r"\b((?:find|match|suggest|recommend|list)\s+(?:a\s+|the\s+)?(?:faculty|prof(?:essor)?s?)|"
            r"faculty\s+(?:match|advisor|mentor|list|for|working)|(?:which|what)\s+prof(?:essor)?s?|"
            r"prof(?:essor)?s?\s+(?:working|research|specializ)|"
            r"btp\s+(?:advisor|mentor|guide|supervisor)|thesis\s+(?:advisor|supervisor|guide)|"
            r"research\s+(?:advisor|mentor|internship\s+under)|outreach\s+email\s+to\s+prof)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "placement",
        re.compile(
            r"\b(dream\s+company|dream\s+category|category\s+[i12]|"
            r"\d+(?:\.\d+)?\s*lpa|offer\s+rejection|reject\s+(?:an?\s+|two\s+|2\s+)?offers?|"
            r"switch\s+(?:my\s+|an?\s+)?offer|already\s+placed|"
            r"eligible\s+for\s+(?:a\s+|the\s+)?(?:dream|company|placement))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "admin_concierge",
        re.compile(
            r"\b(draft\s+(?:a\s+|an\s+|me\s+)?(?:medical\s+|exam\s+|leave\s+|id\s+card\s+)?(?:leave|application|letter|email|request)|"
            r"write\s+(?:a\s+|an\s+)?(?:leave\s+application|application\s+to\s+dean)|"
            r"application\s+template)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "events_calendar",
        re.compile(
            r"\b(\.ics|ics\s+file|calendar\s+(?:file|export|invite|reminder)|add\s+to\s+calendar|"
            r"export\s+(?:events|deadlines)|list\s+upcoming\s+deadlines?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "academic_advisor",
        re.compile(
            r"\b(prerequisites?|roadmap|degree\s+requirements?|minor\s+in|honours\s+in|"
            r"course\s+plan|semester\s+plan|electives?\s+(?:for|to\s+take)|credit\s+structure|"
            r"can\s+i\s+take\s+[A-Z]{2,4}[- ]?\d{3})\b",
            re.IGNORECASE,
        ),
    ),
]


def classify_intent(query: str) -> str:
    """
    Classify the user's query into one of the specialized agent routes or 'rag'.
    Uses ordered pattern matching so deterministic specialist tasks (e.g. SPI math,
    placement rules, faculty matching, application drafting) hit their specialist agent cleanly.
    """
    if not query or not query.strip():
        return "rag"

    for intent_name, pattern in INTENT_PATTERNS:
        if pattern.search(query):
            return intent_name

    return "rag"
