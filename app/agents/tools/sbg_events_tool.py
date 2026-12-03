"""
SBG Events Tool for LangGraph Agent
===================================
Provides a tool that fetches campus events from the SBG DA-IICT / DAU website
(sbg.dau.ac.in) and formats them for the LLM agent or API endpoints.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from app.services.sbg_scraper import format_events_as_context, scraper

LOGGER = logging.getLogger(__name__)

# Keywords that indicate a query is asking about live campus events / schedules
EVENT_KEYWORDS = [
    r"\bevents?\b",
    r"\bfests?\b",
    r"\bsbg\s+(?:events?|calendar|schedule|updates?)\b",
    r"\bclub\s+(?:events?|activit(?:y|ies)|workshops?|sessions?|competitions?|fests?|schedules?)\b",
    r"\bworkshops?\b",
    r"\bseminars?\b",
    r"\bhackathons?\b",
    r"\bhackout\b",
    r"\bsynapse\b",
    r"\bconcours\b",
    r"\bi\.?fest\b",
    r"\bhappening\s+(?:today|this\s+week|next\s+week|on\s+campus|now)\b",
    r"\bupcoming\s+(?:events?|fests?|workshops?|seminars?|hackathons?|competitions?)\b",
]

_COMPILED_EVENT_REGEX = re.compile("|".join(EVENT_KEYWORDS), re.IGNORECASE)
_STATIC_FACILITY_OR_POLICY_REGEX = re.compile(
    r"\b(list\s+(?:all\s+)?(?:the\s+)?clubs?|all\s+(?:the\s+)?clubs?|how\s+many\s+clubs?|"
    r"convener\s+of|who\s+leads|committee\s+members?|what\s+clubs|"
    r"sports\s+(?:playing\s+)?facilit(?:y|ies)|gym|library|laborator(?:y|ies)|operating\s+hours|"
    r"report\s+a\s+problem|complaint|internship|attendance|relaxation|what\s+is\s+(?:sbg|rbg))\b",
    re.IGNORECASE,
)


def is_events_query(query: str) -> bool:
    """Check if the given query genuinely asks about live campus events, fests, or workshops."""
    if not query:
        return False
    if _STATIC_FACILITY_OR_POLICY_REGEX.search(query) and not re.search(
        r"\b(upcoming|happening|today|this\s+week|next\s+week|schedule\s+of\s+events)\b",
        query,
        re.IGNORECASE,
    ):
        return False
    return bool(_COMPILED_EVENT_REGEX.search(query))


def fetch_sbg_events(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Fetch structured SBG events list using the scraper service."""
    try:
        return scraper.fetch_events_sync(force_refresh=force_refresh)
    except Exception as exc:
        LOGGER.error("Error fetching SBG events: %s", exc)
        return []


async def fetch_sbg_events_async(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Asynchronously fetch structured SBG events list."""
    try:
        return await scraper.fetch_events(force_refresh=force_refresh)
    except Exception as exc:
        LOGGER.error("Error asynchronously fetching SBG events: %s", exc)
        return []


def refresh_sbg_events() -> List[Dict[str, Any]]:
    """Force refresh the SBG events cache."""
    try:
        return scraper.refresh_sync()
    except Exception as exc:
        LOGGER.error("Error refreshing SBG events cache: %s", exc)
        return []


@tool
def get_sbg_events(query: str = "") -> str:
    """Fetches latest campus events, fests, club activities, and workshops from
    the Student Body Government (SBG) website of DA-IICT / DAU Gandhinagar (sbg.dau.ac.in).
    
    Use this tool whenever the user asks about:
    - Upcoming or ongoing campus events, fests, or hackathons
    - Student club activities, workshops, or competitions
    - Cultural fest (Synapse), Sports fest (Concours), Tech fest (i.Fest)
    - What is happening on campus or student life activities
    """
    LOGGER.info("Executing get_sbg_events tool with query: %s", query)
    events = fetch_sbg_events()
    return format_events_as_context(events)
