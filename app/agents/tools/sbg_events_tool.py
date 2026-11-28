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

# Keywords that indicate a query is asking about live campus events / activities
EVENT_KEYWORDS = [
    r"\bevents?\b",
    r"\bfests?\b",
    r"\bsbg\b",
    r"\bclub\s+(?:events?|activit(?:y|ies)|workshops?|sessions?|competitions?|fests?|schedules?)\b",
    r"\bactivities\b",
    r"\bactivity\b",
    r"\bworkshops?\b",
    r"\bseminars?\b",
    r"\bhackathons?\b",
    r"\bhackout\b",
    r"\bsynapse\b",
    r"\bconcours\b",
    r"\bi\.?fest\b",
    r"\bcultural\b",
    r"\bsports\b",
    r"\bhappening\b",
    r"\bupcoming\b",
    r"\bcampus life\b",
]

_COMPILED_EVENT_REGEX = re.compile("|".join(EVENT_KEYWORDS), re.IGNORECASE)
_DIRECTORY_QUERY_REGEX = re.compile(
    r"\b(list\s+(?:all\s+)?(?:the\s+)?clubs?|all\s+(?:the\s+)?clubs?|how\s+many\s+clubs?|"
    r"convener\s+of|who\s+leads|committee\s+members?|what\s+clubs)\b",
    re.IGNORECASE,
)


def is_events_query(query: str) -> bool:
    """Check if the given query appears to ask about live events, fests, or workshops."""
    if not query:
        return False
    # Static directory lookups like "List all the clubs in the college" belong in Vector DB docs,
    # unless the user also asks about events/workshops/activities happening.
    has_event_signal = bool(_COMPILED_EVENT_REGEX.search(query))
    if not has_event_signal:
        return False
    if _DIRECTORY_QUERY_REGEX.search(query) and not re.search(
        r"\b(events?|workshops?|hackathons?|fests?|upcoming|happening|today|this\s+week|next\s+week|activities)\b",
        query,
        re.IGNORECASE,
    ):
        return False
    return True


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
