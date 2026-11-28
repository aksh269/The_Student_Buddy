from __future__ import annotations

from typing import Any, Dict, Iterator

from app.agents.rag_agent import RagAgent
from app.services.rag_service import DEFAULT_TOP_K, CHROMA_COLLECTION_NAME


_RAG_AGENT = RagAgent()


def chat(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> Dict[str, Any]:
    # Keep the original chat helper as a compatibility wrapper.
    return _RAG_AGENT.run(
        query=query,
        top_k=top_k,
        rerank=rerank,
        collection_name=collection_name,
    )


def chat_stream(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> Iterator[Dict[str, Any]]:
    # Stream the same agent events for CLI or legacy callers.
    yield from _RAG_AGENT.stream(
        query=query,
        top_k=top_k,
        rerank=rerank,
        collection_name=collection_name,
    )

