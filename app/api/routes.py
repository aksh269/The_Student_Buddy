from __future__ import annotations

import json
import logging
from typing import Iterator, Optional

from fastapi import APIRouter, Depends, Header
from fastapi.responses import Response, StreamingResponse

from app.agents.orchestrator import get_orchestrator
from app.agents.specialized_agents import AGENT_CATALOG
from app.agents.tools.calendar_tools import generate_ics_calendar
from app.agents.tools.sbg_events_tool import fetch_sbg_events, refresh_sbg_events
from app.api.auth import get_current_user_optional
from app.api.schemas import (
    ChatRequest,
    EventItem,
    EventsRefreshResponse,
    EventsResponse,
    HealthResponse,
    SessionHistoryResponse,
    SessionListResponse,
)
from app.db.database import (
    add_chat_turn,
    delete_user_session,
    get_session_history as get_sqlite_history,
    list_user_sessions,
)
from app.memory.redis_store import RedisMemoryManager

LOGGER = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.get("/events", response_model=EventsResponse)
def get_events() -> EventsResponse:
    """Fetch current campus events from the SBG website or cache."""
    events_raw = fetch_sbg_events()
    event_items = [EventItem(**e) for e in events_raw]
    return EventsResponse(events=event_items, count=len(event_items))


@router.post("/events/refresh", response_model=EventsRefreshResponse)
def refresh_events() -> EventsRefreshResponse:
    """Force-refresh the SBG campus events cache."""
    events_raw = refresh_sbg_events()
    event_items = [EventItem(**e) for e in events_raw]
    return EventsRefreshResponse(status="ok", count=len(event_items), events=event_items)


@router.get("/api/agents")
def list_available_agents() -> dict:
    """Return metadata and starter prompts for all specialized agents."""
    return {"agents": AGENT_CATALOG}


@router.post("/api/orchestrator/evaluate")
def evaluate_prompt_routing(payload: ChatRequest) -> dict:
    """Evaluate a prompt across the multi-agent retrieval evaluation matrix."""
    orchestrator = get_orchestrator()
    return orchestrator.evaluate(payload.query)


@router.get("/api/events/calendar.ics")
def download_events_calendar() -> Response:
    """Export upcoming SBG campus events as a downloadable RFC-5545 .ics calendar file."""
    ics_content = generate_ics_calendar()
    return Response(
        content=ics_content,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="dau_campus_events.ics"'},
    )


@router.get("/sessions", response_model=SessionListResponse)
def list_sessions(
    authorization: Optional[str] = Header(default=None),
) -> SessionListResponse:
    user = get_current_user_optional(authorization)
    if user:
        user_sessions = list_user_sessions(user["id"])
        session_ids = [s["id"] for s in user_sessions]
        return SessionListResponse(sessions=session_ids)

    # Fallback to Redis for unauthenticated requests
    sessions = RedisMemoryManager.list_sessions()
    return SessionListResponse(sessions=sessions)


@router.get("/sessions/{session_id}", response_model=SessionHistoryResponse)
def get_session_history(
    session_id: str,
    authorization: Optional[str] = Header(default=None),
) -> SessionHistoryResponse:
    user = get_current_user_optional(authorization)
    if user:
        sqlite_history = get_sqlite_history(session_id, user_id=user["id"])
        if sqlite_history:
            return SessionHistoryResponse(
                session_id=session_id,
                history=[{"role": m["role"], "content": m["content"]} for m in sqlite_history],
            )

    history = RedisMemoryManager.get_history(session_id)
    return SessionHistoryResponse(session_id=session_id, history=history)


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    authorization: Optional[str] = Header(default=None),
) -> dict:
    user = get_current_user_optional(authorization)
    if user:
        deleted = delete_user_session(session_id, user_id=user["id"])
        # Also clean up from Redis if present
        RedisMemoryManager.delete_session(session_id)
        return {"status": "ok" if deleted else "not_found"}

    success = RedisMemoryManager.delete_session(session_id)
    return {"status": "ok" if success else "error"}


@router.post("/chat/stream")
def chat_stream(
    payload: ChatRequest,
    authorization: Optional[str] = Header(default=None),
) -> StreamingResponse:
    orchestrator = get_orchestrator()
    user = get_current_user_optional(authorization)

    return StreamingResponse(
        iter_chat_sse_events(orchestrator, payload, user_id=user["id"] if user else None),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _format_sse_event(event_name: str, data: object) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def iter_chat_sse_events(
    orchestrator,
    payload: ChatRequest,
    user_id: Optional[str] = None,
) -> Iterator[str]:
    try:
        retrieval_docs = []
        for event in orchestrator.stream(
            query=payload.query,
            top_k=payload.top_k,
            rerank=payload.rerank,
            collection_name=payload.collection_name,
            session_id=payload.session_id,
        ):
            event_name = event.get("event")
            event_data = event.get("data", {})

            if event_name == "retrieval":
                retrieval_docs = event_data.get("documents", [])

            if event_name == "final":
                # Save turn to SQLite for the authenticated user
                if user_id and payload.session_id:
                    answer = event_data.get("answer", "")
                    try:
                        add_chat_turn(
                            session_id=payload.session_id,
                            user_id=user_id,
                            user_message=payload.query,
                            assistant_message=answer,
                            sources=retrieval_docs,
                        )
                    except Exception as db_err:
                        LOGGER.warning("Could not persist turn to SQLite: %s", db_err)

            yield _format_sse_event(event_name, event_data)
    except Exception as exc:
        yield _format_sse_event("error", {"message": str(exc)})
