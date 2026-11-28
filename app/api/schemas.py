from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    # Request shape for the streaming chat endpoint.
    query: str = Field(min_length=1, description="User question to answer.")
    top_k: int = Field(default=5, ge=1, le=20)
    rerank: bool = False
    collection_name: str = "documents_collection"
    session_id: str = Field(default="", description="Chat session ID for memory context.")


class SessionListResponse(BaseModel):
    sessions: List[str]


class SessionHistoryResponse(BaseModel):
    session_id: str
    history: List[Dict[str, str]]


class HealthResponse(BaseModel):
    # Basic readiness payload for the service.
    status: str = "ok"


class ChatResult(BaseModel):
    # Internal response schema for the final agent payload.
    query: str
    rewritten_query: str
    retrieved_documents: List[Dict[str, Any]]
    context: str
    answer: str
    rerank_applied: bool
    collection_name: str
    top_k: int


class EventItem(BaseModel):
    model_config = {"extra": "ignore"}

    title: str
    date: str = ""
    time: str = ""
    venue: str = ""
    organizer: str = ""
    description: str = ""
    link: str = ""
    image_url: str = ""
    category: str = ""
    status: str = ""
    tags: List[str] = []


class EventsResponse(BaseModel):
    events: List[EventItem]
    count: int
    source: str = "https://sbg.dau.ac.in"


class EventsRefreshResponse(BaseModel):
    status: str = "ok"
    count: int
    events: List[EventItem]



