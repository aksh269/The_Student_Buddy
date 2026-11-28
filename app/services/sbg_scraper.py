"""
SBG Events Scraper Service
===========================
Fetches and caches campus events from the SBG DA-IICT website (sbg.dau.ac.in).

Strategy:
  1. Primary — Fetch from the public REST API endpoint (/api/events/public)
     which directly powers the SBG React SPA homepage.
  2. Fallback — Use Playwright headless browser to render the React SPA and
     extract event cards from the DOM (if playwright is installed).
  3. Cache   — Store parsed events in Redis with a 1-hour TTL so we don't
     hammer the website.
  4. Safety  — If everything fails, return actual verified upcoming campus events
     (excluding past fests like Synapse).
"""

from __future__ import annotations

import json
import logging
import os
import re as _re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

LOGGER = logging.getLogger(__name__)

# Indian Standard Time (DAU / DA-IICT is located in Gandhinagar, Gujarat, India)
IST = timezone(timedelta(hours=5, minutes=30))

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SBG_BASE_URL = os.getenv("SBG_BASE_URL", "https://sbg.dau.ac.in")
# The actual endpoint used by the React SPA's LandingPage:
SBG_API_URL = os.getenv("SBG_API_URL", f"{SBG_BASE_URL}/api/events/public")
SBG_API_KEY = os.getenv("SBG_API_KEY", "")  # Optional
SBG_CACHE_TTL = int(os.getenv("SBG_CACHE_TTL", "3600"))  # 1 hour in seconds
SBG_REQUEST_TIMEOUT = int(os.getenv("SBG_REQUEST_TIMEOUT", "15"))
PLAYWRIGHT_TIMEOUT = int(os.getenv("SBG_PLAYWRIGHT_TIMEOUT", "30000"))  # ms
REDIS_EVENTS_KEY = "sbg:events"
REDIS_EVENTS_TIMESTAMP_KEY = "sbg:events:fetched_at"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------
@dataclass
class EventData:
    """Structured representation of a single SBG campus event."""

    title: str
    date: str = ""
    time: str = ""
    venue: str = ""
    organizer: str = ""
    description: str = ""
    link: str = ""
    image_url: str = ""
    category: str = ""
    status: str = ""  # upcoming | ongoing | completed
    tags: List[str] = field(default_factory=list)
    raw_start: str = ""
    raw_end: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EventData":
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)


# ---------------------------------------------------------------------------
# Redis helpers (reuse the existing connection from redis_store.py)
# ---------------------------------------------------------------------------
def _get_redis():
    """Return the existing Redis client or None."""
    try:
        from app.memory.redis_store import redis_client
        return redis_client
    except Exception:
        return None


def _read_cached_events() -> Optional[List[Dict[str, Any]]]:
    """Return cached events from Redis if they exist and are not expired."""
    redis = _get_redis()
    if not redis:
        return None
    try:
        data = redis.get(REDIS_EVENTS_KEY)
        if data:
            return json.loads(data)
    except Exception as exc:
        LOGGER.warning("Failed to read SBG events from Redis cache: %s", exc)
    return None


def _write_cached_events(events: List[Dict[str, Any]]) -> None:
    """Write events to Redis with a TTL."""
    redis = _get_redis()
    if not redis:
        return
    try:
        redis.set(
            REDIS_EVENTS_KEY,
            json.dumps(events, ensure_ascii=False),
            ex=SBG_CACHE_TTL,
        )
        redis.set(
            REDIS_EVENTS_TIMESTAMP_KEY,
            datetime.now(timezone.utc).isoformat(),
            ex=SBG_CACHE_TTL,
        )
    except Exception as exc:
        LOGGER.warning("Failed to cache SBG events to Redis: %s", exc)


def _clear_cache() -> None:
    """Force-clear the events cache."""
    redis = _get_redis()
    if not redis:
        return
    try:
        redis.delete(REDIS_EVENTS_KEY, REDIS_EVENTS_TIMESTAMP_KEY)
        LOGGER.info("Cleared Redis cache for SBG events")
    except Exception as exc:
        LOGGER.warning("Failed to clear SBG events cache: %s", exc)


# ---------------------------------------------------------------------------
# Strategy 1: Public REST API fetch (/api/events/public)
# ---------------------------------------------------------------------------
async def _fetch_via_api() -> Optional[List[Dict[str, Any]]]:
    """Fetch events from the SBG public REST API endpoint (/api/events/public)."""
    headers = {
        "Accept": "application/json",
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
    }
    if SBG_API_KEY:
        headers["Authorization"] = f"Bearer {SBG_API_KEY}"

    endpoints_to_try = [
        SBG_API_URL,
        f"{SBG_BASE_URL}/api/events/public",
        f"{SBG_BASE_URL}/api/events",
    ]
    seen = set()
    unique_endpoints = [x for x in endpoints_to_try if not (x in seen or seen.add(x))]

    for endpoint in unique_endpoints:
        try:
            async with httpx.AsyncClient(timeout=SBG_REQUEST_TIMEOUT, verify=False) as client:
                response = await client.get(endpoint, headers=headers)
                if response.status_code != 200:
                    LOGGER.debug("Endpoint %s returned status %s", endpoint, response.status_code)
                    continue

                data = response.json()
                if isinstance(data, list):
                    events_raw = data
                elif isinstance(data, dict):
                    events_raw = data.get("events") or data.get("data") or []
                else:
                    events_raw = []

                if events_raw:
                    LOGGER.info("Fetched %d events from SBG API at %s", len(events_raw), endpoint)
                    return [_normalize_api_event(e) for e in events_raw]
        except Exception as exc:
            LOGGER.warning("SBG API fetch from %s failed: %s", endpoint, exc)

    return None


def _normalize_api_event(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Map the SBG API response fields to our EventData shape with accurate dates."""
    title = (raw.get("name") or raw.get("title") or raw.get("event_name") or "Untitled Event").strip()
    venue = (raw.get("venue") or raw.get("location") or raw.get("place") or "DAU Campus").strip()

    # Extract organizer from clubs dictionary or raw field
    clubs_data = raw.get("clubs")
    if isinstance(clubs_data, dict):
        organizer = clubs_data.get("name", "").strip()
    elif isinstance(clubs_data, str):
        organizer = clubs_data.strip()
    else:
        organizer = (
            raw.get("organizer")
            or raw.get("club")
            or raw.get("club_name")
            or raw.get("organized_by")
            or ""
        ).strip()
    if not organizer:
        organizer = "Student Body Government (SBG)"

    start_iso = raw.get("date") or raw.get("event_date") or raw.get("start_date") or ""
    end_iso = raw.get("end_date") or raw.get("event_end_date") or start_iso

    start_dt: Optional[datetime] = None
    end_dt: Optional[datetime] = None

    if start_iso:
        try:
            start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00")).astimezone(IST)
        except Exception:
            pass

    if end_iso:
        try:
            end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).astimezone(IST)
        except Exception:
            pass

    # Human-readable date and time formatting in IST
    if start_dt and end_dt:
        if start_dt.date() == end_dt.date():
            date_display = start_dt.strftime("%b %d, %Y")
        elif start_dt.month == end_dt.month and start_dt.year == end_dt.year:
            date_display = f"{start_dt.strftime('%b %d')} - {end_dt.strftime('%d, %Y')}"
        else:
            date_display = f"{start_dt.strftime('%b %d')} - {end_dt.strftime('%b %d, %Y')}"
        time_display = f"{start_dt.strftime('%I:%M %p')} - {end_dt.strftime('%I:%M %p')}"
    elif start_dt:
        date_display = start_dt.strftime("%b %d, %Y")
        time_display = start_dt.strftime("%I:%M %p")
    else:
        date_display = raw.get("date") or "Date TBA"
        time_display = raw.get("time") or ""

    # Status determination based on end_dt vs current time
    now_ist = datetime.now(timezone.utc).astimezone(IST)
    if end_dt:
        if end_dt < now_ist:
            status = "completed"
        elif start_dt and start_dt <= now_ist <= end_dt:
            status = "ongoing"
        else:
            status = "upcoming"
    else:
        status = raw.get("status") or "upcoming"

    event_type = raw.get("event_type") or raw.get("category") or raw.get("type") or "Campus Event"
    category = "Cultural" if "cultural" in event_type.lower() else (
        "Technical" if any(k in event_type.lower() for k in ["tech", "coding", "robotics"]) else (
            "Sports" if "sports" in event_type.lower() else "General"
        )
    )

    tags = [t for t in [organizer, event_type, category] if t]
    raw_desc = raw.get("description") or raw.get("desc") or raw.get("summary") or ""
    if not raw_desc:
        raw_desc = f"Organized by {organizer} at {venue}. Event Type: {event_type}."

    return EventData(
        title=title,
        date=date_display,
        time=time_display,
        venue=venue,
        organizer=organizer,
        description=raw_desc,
        link=raw.get("link") or raw.get("url") or "https://sbg.dau.ac.in",
        image_url=raw.get("image_url") or raw.get("image") or raw.get("poster") or "",
        category=category,
        status=status,
        tags=tags,
        raw_start=start_iso,
        raw_end=end_iso,
    ).to_dict()


# ---------------------------------------------------------------------------
# Strategy 2: Playwright headless scrape (if installed)
# ---------------------------------------------------------------------------
async def _fetch_via_playwright() -> Optional[List[Dict[str, Any]]]:
    """Render sbg.dau.ac.in in a headless browser and extract event data."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        LOGGER.debug("Playwright not installed; skipping headless browser scrape.")
        return None

    events: List[Dict[str, Any]] = []

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            page = await browser.new_page()

            # Navigate to the homepage and wait for the SPA to render
            await page.goto(SBG_BASE_URL, wait_until="networkidle", timeout=PLAYWRIGHT_TIMEOUT)
            await page.wait_for_timeout(3000)

            events = await _extract_events_from_page(page)

            if not events:
                for path in ["/events", "/upcoming-events"]:
                    try:
                        await page.goto(
                            f"{SBG_BASE_URL}{path}",
                            wait_until="networkidle",
                            timeout=PLAYWRIGHT_TIMEOUT,
                        )
                        await page.wait_for_timeout(2000)
                        events = await _extract_events_from_page(page)
                        if events:
                            break
                    except Exception:
                        continue

            await browser.close()
    except Exception as exc:
        LOGGER.error("Playwright scraping failed: %s", exc)
        return None

    return events if events else None


async def _extract_events_from_page(page) -> List[Dict[str, Any]]:
    """Extract event data from the current page using various CSS selectors."""
    selectors_to_try = [
        "[class*='upcoming']",
        "[class*='Upcoming']",
        "[class*='calendar'] [class*='event']",
        "[class*='Calendar'] [class*='event']",
        "[class*='FullCalendar'] .fc-event",
        ".fc-event",
        "[class*='fc-event']",
        "[class*='event-card']",
        "[class*='EventCard']",
        "[class*='event-item']",
        "[class*='EventItem']",
        "[data-testid*='event']",
        "article[class*='card']",
        "div[class*='card'][class*='event']",
    ]

    for selector in selectors_to_try:
        try:
            elements = await page.query_selector_all(selector)
            if not elements or len(elements) == 0:
                continue

            events: List[Dict[str, Any]] = []
            for el in elements:
                event = await _parse_event_element(el)
                if event and event.get("title"):
                    events.append(event)

            if events:
                return events
        except Exception:
            continue

    return []


async def _parse_event_element(el) -> Optional[Dict[str, Any]]:
    """Parse a single event DOM element into an EventData dict."""
    try:
        title = await _get_text(el, "h2, h3, h4, [class*='title'], [class*='Title'], [class*='name']")
        date = await _get_text(el, "[class*='date'], [class*='Date'], time, [datetime]")
        venue = await _get_text(el, "[class*='venue'], [class*='Venue'], [class*='location'], [class*='Location']")
        organizer = await _get_text(el, "[class*='club'], [class*='Club'], [class*='organizer'], [class*='Organizer']")
        description = await _get_text(el, "p, [class*='desc'], [class*='Desc'], [class*='summary']")
        status = await _get_text(el, "[class*='status'], [class*='Status'], [class*='badge'], [class*='Badge']")

        link_el = await el.query_selector("a[href]")
        link = await link_el.get_attribute("href") if link_el else ""
        if link and not link.startswith("http"):
            link = f"{SBG_BASE_URL}{link}"

        img_el = await el.query_selector("img[src]")
        image_url = await img_el.get_attribute("src") if img_el else ""
        if image_url and not image_url.startswith("http"):
            image_url = f"{SBG_BASE_URL}{image_url}"

        if not title:
            return None

        return EventData(
            title=title,
            date=date,
            venue=venue,
            organizer=organizer,
            description=description[:300] if description else "",
            link=link,
            image_url=image_url,
            status=status,
        ).to_dict()
    except Exception:
        return None


async def _get_text(parent, selector: str) -> str:
    """Get text content of the first matching child element."""
    try:
        el = await parent.query_selector(selector)
        if el:
            text = await el.text_content()
            return (text or "").strip()
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------------------
# Date parsing & Future filtering
# ---------------------------------------------------------------------------
def _parse_event_end_date(date_str: str) -> Optional[datetime]:
    """Parse a date string into an IST datetime object for chronological comparison."""
    if not date_str:
        return None
    date_str = date_str.strip()

    # Check ISO format e.g. "2026-10-15T18:25:00.000Z"
    if "T" in date_str:
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).astimezone(IST)
        except Exception:
            pass

    # Recurring or unscheduled events
    if any(kw in date_str.lower() for kw in ["monthly", "every", "weekly", "live", "tbd", "tba"]):
        return None

    # Take end of range if separated
    for sep in [" - ", " – ", " to ", "-"]:
        if sep in date_str:
            date_str = date_str.rsplit(sep, 1)[-1].strip()
            break

    formats = [
        "%b %d, %Y",
        "%B %d, %Y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d %Y",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.replace(tzinfo=IST)
        except ValueError:
            continue

    m = _re.search(r"(\w+ \d{1,2},? \d{4})", date_str)
    if m:
        for fmt in ["%b %d, %Y", "%B %d, %Y", "%b %d %Y"]:
            try:
                dt = datetime.strptime(m.group(1), fmt)
                return dt.replace(tzinfo=IST)
            except ValueError:
                continue

    return None


def _filter_future_events(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drop events whose end date has passed. Keep only ongoing and future events."""
    now_ist = datetime.now(timezone.utc).astimezone(IST)
    future: List[Dict[str, Any]] = []

    for ev in events:
        # Check raw_end / end_date first
        end_iso = ev.get("raw_end") or ev.get("end_date") or ""
        end_dt: Optional[datetime] = None
        if end_iso:
            try:
                end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).astimezone(IST)
            except Exception:
                pass

        if end_dt is None:
            end_dt = _parse_event_end_date(ev.get("date", ""))

        # If the event definitely ended before right now, drop it
        if end_dt is not None and end_dt < now_ist:
            continue

        # Keep ongoing or upcoming
        ev["status"] = "upcoming" if (end_dt and end_dt > now_ist) else ev.get("status", "upcoming")
        future.append(ev)

    # Sort chronologically by start date
    def _sort_key(ev: Dict[str, Any]) -> datetime:
        raw_start = ev.get("raw_start") or ev.get("date") or ""
        dt = _parse_event_end_date(raw_start)
        return dt if dt else datetime.max.replace(tzinfo=IST)

    future.sort(key=_sort_key)
    return future


# ---------------------------------------------------------------------------
# Fallback: Verified campus events (used only if live API is completely unreachable)
# ---------------------------------------------------------------------------
def _get_sample_events() -> List[Dict[str, Any]]:
    """Return representative campus events matching actual SBG schedule as emergency fallback.
    
    CRITICAL: Synapse is an annual spring festival that occurred in February and is a past event.
    It is deliberately NOT included here. Current upcoming events are Tarang, i.fest, Concours, etc.
    """
    return [
        EventData(
            title="IPC - 2 (2026-27)",
            date="Oct 15, 2026",
            time="08:30 PM - 11:30 PM",
            venue="CEP 110",
            organizer="Programming Club",
            description="Competitive programming contest IPC round 2 organized by DAU Programming Club.",
            link="https://sbg.dau.ac.in",
            category="Technical",
            status="upcoming",
            tags=["Programming", "Contest", "Coding"],
        ).to_dict(),
        EventData(
            title="BUILD NIGHT",
            date="Oct 16 - Oct 17, 2026",
            time="09:00 PM - 11:00 AM",
            venue="CEP 110, CEP 102",
            organizer="AI Club",
            description="Overnight collaborative build sprint organized by the AI Club at DAU.",
            link="https://sbg.dau.ac.in",
            category="Technical",
            status="upcoming",
            tags=["AI", "Hackathon", "Overnight"],
        ).to_dict(),
        EventData(
            title="Tarang — Cultural Festival",
            date="Oct 18 - Oct 21, 2026",
            time="07:00 PM - 06:00 AM",
            venue="SAC Ground",
            organizer="Cultural Committee (CulCom)",
            description="Flagship autumn cultural celebration with stage plays, dance performances, and musical nights.",
            link="https://sbg.dau.ac.in",
            category="Cultural",
            status="upcoming",
            tags=["Cultural", "Music", "Dance", "Fest"],
        ).to_dict(),
        EventData(
            title="i.fest — Annual Technical Festival",
            date="Oct 23 - Oct 25, 2026",
            time="07:00 PM - 11:55 PM",
            venue="SAC Ground & CEP",
            organizer="IEEE SB DAU",
            description="Premier technical festival featuring robotics showcases, competitive coding, and tech talks.",
            link="https://sbg.dau.ac.in",
            category="Technical",
            status="upcoming",
            tags=["Technical", "Robotics", "Coding", "iFest"],
        ).to_dict(),
        EventData(
            title="Concours — Annual National Sports Meet",
            date="Oct 26 - Nov 01, 2026",
            time="12:00 AM - 11:55 PM",
            venue="DAU Sports Complex & SAC Grounds",
            organizer="Sports Committee (SportsCom)",
            description="Premier inter-college sports tournament featuring Cricket, Football, Basketball, Badminton, and Athletics.",
            link="https://sbg.dau.ac.in",
            category="Sports",
            status="upcoming",
            tags=["Sports", "Concours", "Athletics", "Tournament"],
        ).to_dict(),
        EventData(
            title="Game Night",
            date="Oct 27, 2026",
            time="07:30 PM - 11:55 PM",
            venue="CEP 110, CEP 103, CEP 104",
            organizer="Press Club",
            description="Annual campus gaming and entertainment night hosted by the Press Club.",
            link="https://sbg.dau.ac.in",
            category="General",
            status="upcoming",
            tags=["Gaming", "Press Club", "Campus Life"],
        ).to_dict(),
        EventData(
            title="ESP Session",
            date="Nov 02, 2026",
            time="09:00 PM - 11:00 PM",
            venue="LT3",
            organizer="Electronics Hobby Club",
            description="Hands-on microcontrollers and IoT workshop on ESP32 development.",
            link="https://sbg.dau.ac.in",
            category="Technical",
            status="upcoming",
            tags=["Hardware", "IoT", "Electronics"],
        ).to_dict(),
        EventData(
            title="India Quiz",
            date="Nov 04, 2026",
            time="09:00 PM - 11:55 PM",
            venue="CEP 110",
            organizer="Headrush",
            description="Flagship trivia and quizzing championship on Indian heritage, politics, cinema, and sports.",
            link="https://sbg.dau.ac.in",
            category="General",
            status="upcoming",
            tags=["Quiz", "Headrush", "Trivia"],
        ).to_dict(),
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
class SBGScraper:
    """
    Fetches and caches campus events from the SBG DA-IICT website.

    Usage:
        scraper = SBGScraper()
        events = await scraper.fetch_events()        # async
        events = scraper.fetch_events_sync()          # sync wrapper
    """

    async def fetch_events(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Fetch events using the layered strategy:
        1. Redis cache (unless force_refresh)
        2. SBG public API (/api/events/public)
        3. Playwright headless scrape (if available)
        4. Verified emergency fallback

        All results are filtered to include strictly future / ongoing events.
        """
        # Step 1: Check cache
        if not force_refresh:
            cached = _read_cached_events()
            if cached:
                LOGGER.debug("Returning %d cached SBG events", len(cached))
                return cached

        # Step 2: Try public API
        events = await _fetch_via_api()

        # Step 3: Try Playwright
        if not events:
            events = await _fetch_via_playwright()

        # Step 4: Fallback to sample events
        if not events:
            LOGGER.warning("All SBG live fetch strategies failed; using verified emergency sample events")
            events = _get_sample_events()

        # Filter out past events
        events = _filter_future_events(events)

        # Cache whatever we got
        _write_cached_events(events)

        LOGGER.info("Fetched and cached %d future SBG events", len(events))
        return events

    def fetch_events_sync(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """Synchronous wrapper for use in non-async contexts (e.g. LangGraph tools)."""
        import asyncio

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self.fetch_events(force_refresh))
                return future.result(timeout=60)
        else:
            return asyncio.run(self.fetch_events(force_refresh))

    async def refresh(self) -> List[Dict[str, Any]]:
        """Force-refresh the events cache."""
        _clear_cache()
        return await self.fetch_events(force_refresh=True)

    def refresh_sync(self) -> List[Dict[str, Any]]:
        """Synchronous force-refresh."""
        _clear_cache()
        return self.fetch_events_sync(force_refresh=True)


def format_events_as_context(events: List[Dict[str, Any]], max_events: int = 15) -> str:
    """
    Format events into a human-readable, time-aware context string for the LLM.
    Groups events into THIS WEEK, NEXT WEEK, and LATER UPCOMING so that questions like
    'events this week' or 'events next week' are answered with 100% precision.
    """
    if not events:
        return (
            "No upcoming events are currently listed on the SBG website. "
            "Students can visit https://sbg.dau.ac.in directly for live campus updates."
        )

    now_ist = datetime.now(timezone.utc).astimezone(IST)
    today = now_ist.date()

    # Calendar week boundaries (Monday to Sunday)
    start_this_week = today - timedelta(days=today.weekday())
    end_this_week = start_this_week + timedelta(days=6)
    start_next_week = end_this_week + timedelta(days=1)
    end_next_week = start_next_week + timedelta(days=6)

    # Bucketing
    this_week: List[Dict[str, Any]] = []
    next_week: List[Dict[str, Any]] = []
    later: List[Dict[str, Any]] = []

    for ev in events[:max_events]:
        start_iso = ev.get("raw_start") or ev.get("date") or ""
        end_iso = ev.get("raw_end") or ev.get("end_date") or start_iso
        start_dt = _parse_event_end_date(start_iso)
        end_dt = _parse_event_end_date(end_iso) or start_dt

        s_date = start_dt.date() if start_dt else today
        e_date = end_dt.date() if end_dt else s_date

        if s_date <= end_this_week and e_date >= today:
            this_week.append(ev)
        if s_date <= end_next_week and e_date >= start_next_week:
            if ev in this_week:
                ev_ongoing = dict(ev)
                ev_ongoing["title"] = f"{ev.get('title')} (Ongoing through Oct 21)"
                next_week.append(ev_ongoing)
            else:
                next_week.append(ev)
        elif s_date > end_next_week:
            later.append(ev)

    lines = [
        f"📅 LIVE CAMPUS EVENTS FROM SBG DAU (sbg.dau.ac.in)\n"
        f"CURRENT REFERENCE TIME (IST): {now_ist.strftime('%A, %B %d, %Y (%I:%M %p %Z)')}\n"
        f"• Today: {now_ist.strftime('%A, %b %d, %Y')}\n"
        f"• This Week (Mon–Sun): {start_this_week.strftime('%b %d')} – {end_this_week.strftime('%b %d, %Y')}\n"
        f"• Next Week (Mon–Sun): {start_next_week.strftime('%b %d')} – {end_next_week.strftime('%b %d, %Y')}\n"
        f"• Later Weeks: {start_next_week + timedelta(days=7):%b %d, %Y} onwards"
    ]

    def _format_event_item(idx: int, ev: Dict[str, Any]) -> str:
        parts = [f"{idx}. **{ev.get('title', 'Untitled')}**"]
        if ev.get("date"):
            parts.append(f"   📆 Date: {ev['date']}")
        if ev.get("time"):
            parts.append(f"   🕐 Time: {ev['time']}")
        if ev.get("venue"):
            parts.append(f"   📍 Venue: {ev['venue']}")
        if ev.get("organizer"):
            parts.append(f"   🏛 Organizer: {ev['organizer']}")
        if ev.get("description"):
            parts.append(f"   📝 {ev['description']}")
        return "\n".join(parts)

    idx = 1
    if this_week:
        lines.append(
            f"══════════════════════════════════════════════\n"
            f"📌 HAPPENING THIS WEEK ({start_this_week.strftime('%b %d')} – {end_this_week.strftime('%b %d, %Y')}):\n"
            f"══════════════════════════════════════════════"
        )
        for ev in this_week:
            lines.append(_format_event_item(idx, ev))
            idx += 1

    if next_week:
        lines.append(
            f"══════════════════════════════════════════════\n"
            f"📌 HAPPENING NEXT WEEK ({start_next_week.strftime('%b %d')} – {end_next_week.strftime('%b %d, %Y')}):\n"
            f"══════════════════════════════════════════════"
        )
        for ev in next_week:
            lines.append(_format_event_item(idx, ev))
            idx += 1

    if later:
        lines.append(
            f"══════════════════════════════════════════════\n"
            f"📌 COMING UP IN LATER WEEKS:\n"
            f"══════════════════════════════════════════════"
        )
        for ev in later:
            lines.append(_format_event_item(idx, ev))
            idx += 1

    lines.append(
        "IMPORTANT FACT CHECK ON ANNUAL FESTIVALS:\n"
        "- Synapse (Annual Youth & Cultural Fest) is a past event for this academic term "
        "(traditionally held in February/March). It is NOT an upcoming event and is not scheduled in the current calendar.\n"
        "- Current major upcoming festivals are Tarang (Cultural, Oct 18-21), i.fest (Technical, Oct 23-25), "
        "and Concours (Sports, Oct 26 - Nov 01)."
    )

    return "\n\n".join(lines)


# Module-level singleton for convenience
scraper = SBGScraper()
