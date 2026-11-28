from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.agents.tools.sbg_events_tool import fetch_sbg_events

IST = timezone(timedelta(hours=5, minutes=30))


def extract_academic_deadlines(max_docs: int = 4) -> List[Dict[str, str]]:
    """Scan registration and academic notice documents for upcoming/notified dates."""
    root = Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"
    deadlines: List[Dict[str, str]] = []
    date_re = re.compile(r"\b(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b", re.IGNORECASE)

    for folder_name in ["Academic", "Announcement"]:
        folder = root / folder_name
        if not folder.exists():
            continue
        for path in folder.glob("*.md"):
            if "registration" not in path.name.lower() and "notice" not in path.name.lower():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            found_dates = date_re.findall(text)
            if found_dates:
                deadlines.append({
                    "source_path": path.relative_to(root).as_posix(),
                    "title": path.stem.replace("_", " "),
                    "dates_mentioned": ", ".join(found_dates[:6]),
                    "excerpt": text[:1000],
                })
            if len(deadlines) >= max_docs:
                break
    return deadlines


def _escape_ics(value: str) -> str:
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _parse_event_datetime(event: Dict[str, Any]) -> tuple[datetime, datetime]:
    for key in ("raw_start", "date"):
        val = str(event.get(key) or "").strip()
        if not val:
            continue
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d %b %Y", "%B %d, %Y"):
            try:
                dt = datetime.strptime(val[:25], fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=IST)
                return dt, dt + timedelta(hours=2)
            except ValueError:
                continue
    now = datetime.now(IST).replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
    return now, now + timedelta(hours=2)


def generate_ics_calendar(events: List[Dict[str, Any]] | None = None) -> str:
    """Generate a valid RFC-5545 .ics calendar payload for SBG events."""
    if events is None:
        events = fetch_sbg_events()

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//UniAsist StudentBuddy//DAU Campus Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:DAU Campus Events (StudentBuddy)",
    ]

    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for ev in events:
        start_dt, end_dt = _parse_event_datetime(ev)
        uid = f"{uuid.uuid4().hex}@uniasist.dau.ac.in"
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART:{start_dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTEND:{end_dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"SUMMARY:{_escape_ics(ev.get('title') or 'Campus Event')}",
            f"LOCATION:{_escape_ics(ev.get('venue') or 'DA-IICT / DAU Campus')}",
            f"DESCRIPTION:{_escape_ics(ev.get('description') or ev.get('organizer') or '')}",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
