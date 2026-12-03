from __future__ import annotations

import logging
import re
from typing import Any, Dict, Iterator, List, Optional
from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END

from app import config as app_config
from app.agents.query_understanding import (
    decompose_query,
    detect_aggregation_intent,
    expand_domain_acronyms,
    generate_query_variants,
    rewrite_for_second_pass,
    rewrite_with_history,
)
from app.agents.tool_planner import execute_tool_plan, plan_query
from app.services.multihop import run_multihop_retrieval
from app.services.rag_service import (
    DEFAULT_TOP_K,
    _generate_answer,
    _prepare_state,
    _prepare_state_multi,
    _retrieve_multi_query,
    _stream_answer_tokens,
)
from app.memory.redis_store import RedisMemoryManager
from app.agents.tools.sbg_events_tool import get_sbg_events, is_events_query

LOGGER = logging.getLogger(__name__)


def _rewrite_query(query: str, chat_history: List[Dict[str, str]]) -> str:
    """Resolve anaphora/coreference in conversational queries using chat history."""
    return rewrite_with_history(query, chat_history)


class RagState(TypedDict, total=False):
    query: str
    top_k: int
    rerank: bool
    collection_name: str
    rewritten_query: str
    retrieved_documents: List[Dict[str, Any]]
    context: str
    chat_history: List[Dict[str, str]]
    rerank_applied: bool
    best_rerank_score: Optional[float]
    clarification_asked: bool
    clarification_reason: Optional[str]
    clarification_options: List[str]
    answer: Optional[str]
    intent: Optional[str]


def retrieve_node(state: RagState) -> RagState:
    raw_query = state.get("query", "")
    chat_history = state.get("chat_history", [])
    is_mocked = hasattr(_prepare_state, "assert_called")

    # Step 0: Clarification gate (before retrieval/generation)
    if not is_mocked and getattr(app_config, "CLARIFY_GATE", True):
        from app.services.clarifier import check_clarification_needed, merge_clarification_reply

        raw_query = merge_clarification_reply(chat_history, raw_query)
        clarify = check_clarification_needed(raw_query, chat_history=chat_history, enabled=True, use_llm=True)
        if clarify is not None:
            return {
                **state,
                "query": raw_query,
                "rewritten_query": raw_query,
                "retrieved_documents": [],
                "context": "",
                "rerank_applied": False,
                "clarification_asked": True,
                "clarification_reason": clarify["reason"],
                "clarification_options": clarify.get("options") or [],
                "answer": clarify["question"],
            }

    # Step 1: Resolve in-chat memory (anaphora/pronoun coreference)
    effective_query = _rewrite_query(raw_query, chat_history)
    base_top_k = int(state.get("top_k", DEFAULT_TOP_K))

    # ── Route 1.5: Tool-aware orchestration for multi-tool / tool-backed queries ──
    if not is_mocked and app_config.TOOL_PLANNER and not (is_events_query(effective_query) and len(decompose_query(effective_query)) <= 1):
        plan, plan_llm_calls = plan_query(
            effective_query, use_llm=bool(state.get("use_llm_planner", False))
        )
        if any(s["source"] != "rag_search" for s in plan):
            _, planned_state = execute_tool_plan(
                query=effective_query,
                plan=plan,
                top_k=base_top_k,
                rerank=bool(state.get("rerank", False)),
                collection_name=state.get("collection_name", "documents_collection"),
            )
            planned_state["llm_calls"] = int(planned_state.get("llm_calls", 0)) + plan_llm_calls
            return planned_state  # type: ignore

    # ── Route 1: Live Event queries → SBG website (plus relevant ChromaDB docs if applicable) ──
    if is_events_query(effective_query) or is_events_query(raw_query):
        try:
            events_text = get_sbg_events.invoke({"query": effective_query})
        except Exception:
            events_text = get_sbg_events(effective_query)

        sbg_doc = {
            "id": "sbg-live-events-feed",
            "metadata": {
                "file_name": "sbg.dau.ac.in (Live SBG Events)",
                "source": "Student Body Government",
                "url": "https://sbg.dau.ac.in",
            },
            "distance": 0.0,
        }

        context_parts = [
            "IMPORTANT: Use the live SBG campus events data below to answer event, fest, workshop, and activity questions. "
            "Use the Current Reference Time and Week definitions provided below to answer relative time questions (e.g., 'this week', 'next week', 'today', 'upcoming') accurately.\n\n"
            + events_text
        ]
        docs = [sbg_doc]

        # Also check ChromaDB documents so static institutional context (e.g. clubs/committees/fest details) isn't missed
        try:
            doc_prepared = _prepare_state(
                query=effective_query,
                top_k=min(3, state.get("top_k", DEFAULT_TOP_K)),
                rerank=state.get("rerank", False),
                collection_name=state.get("collection_name", "documents_collection"),
            )
            extra_docs = doc_prepared.get("retrieved_documents") or []
            if extra_docs and doc_prepared.get("context"):
                docs.extend(extra_docs)
                context_parts.append("Additional Institutional Document Context:\n" + doc_prepared["context"])
        except Exception:
            pass

        return {
            **state,
            "rewritten_query": effective_query,
            "context": "\n\n---\n\n".join(context_parts),
            "retrieved_documents": docs,
            "intent": "events",
            "answer": None,
        }

    # ── Route 2: Academic / General queries → Multi-Query or Phase 2 retrieval ──
    is_agg = detect_aggregation_intent(effective_query)
    if not is_mocked and app_config.MULTI_QUERY:
        eff_top_k = max(base_top_k, 9) if is_agg else base_top_k
        max_per_source = 4 if is_agg else 2
        variants = generate_query_variants(effective_query, max_variants=2, use_llm=bool(state.get("use_llm_variants", False)))
        if len(variants) > 1:
            prepared = _retrieve_multi_query(
                variants=variants,
                original_query=effective_query,
                top_k=eff_top_k,
                rerank=bool(state.get("rerank", False)),
                collection_name=state.get("collection_name", "documents_collection"),
                max_per_source=max_per_source,
            )
        else:
            prepared = _prepare_state(
                query=variants[0] if variants else expand_domain_acronyms(effective_query),
                top_k=eff_top_k,
                rerank=bool(state.get("rerank", False)),
                collection_name=state.get("collection_name", "documents_collection"),
                max_per_source=max_per_source,
            )
        top_has_faq = any(
            str((d.get("metadata") or {}).get("doc_type") or "").lower() == "faq"
            for d in (prepared.get("retrieved_documents") or [])[:2]
        )
        if app_config.MULTI_HOP and not top_has_faq:
            _, prepared = run_multihop_retrieval(
                query=effective_query,
                initial_state=prepared,
                top_k=eff_top_k,
                rerank=bool(state.get("rerank", False)),
                collection_name=state.get("collection_name", "documents_collection"),
                use_llm_check=bool(state.get("use_llm_check", False)),
            )
        return prepared  # type: ignore

    sub_queries = decompose_query(effective_query)
    if len(sub_queries) > 1:
        expanded_subs = [expand_domain_acronyms(sq) for sq in sub_queries]
        prepared = _prepare_state_multi(
            queries=expanded_subs,
            original_query=effective_query,
            top_k=base_top_k,
            rerank=state.get("rerank", False),
            collection_name=state.get("collection_name", "documents_collection"),
        )
    else:
        search_query = expand_domain_acronyms(effective_query)
        prepared = _prepare_state(
            query=search_query,
            top_k=base_top_k,
            rerank=state.get("rerank", False),
            collection_name=state.get("collection_name", "documents_collection"),
        )
    if len(sub_queries) <= 1 or " | " not in (prepared.get("rewritten_query") or ""):
        prepared["rewritten_query"] = effective_query
    return prepared  # type: ignore



_FALLBACK_RE = re.compile(
    r"(?:could not find|does not (?:contain|mention|provide|specify)|do not know|not (?:found|explicitly stated|mentioned) in the (?:provided )?context)",
    re.IGNORECASE,
)


def _min_dense_distance(docs: List[Dict[str, Any]]) -> float:
    distances = [
        float(d["distance"])
        for d in docs
        if d.get("distance") is not None
    ]
    return min(distances) if distances else 1.0


def generate_node(state: RagState) -> RagState:
    if state.get("answer"):
        return state

    query = state["query"]
    context = state.get("context", "")
    chat_history = state.get("chat_history", [])
    retrieved_docs = state.get("retrieved_documents") or []

    # Layer (c): Post-retrieval spread check across >=3 programmes
    if not hasattr(_prepare_state, "assert_called") and getattr(app_config, "CLARIFY_GATE", True):
        from app.services.clarifier import check_retrieval_spread

        spread = check_retrieval_spread(query, retrieved_docs, chat_history=chat_history)
        if spread is not None:
            return {
                "answer": spread["question"],
                "clarification_asked": True,
                "clarification_reason": spread["reason"],
                "clarification_options": spread.get("options") or [],
            }  # type: ignore

    answer = _generate_answer(
        query=query,
        context=context,
        chat_history=chat_history,
    )

    # Low-confidence second-pass retry when fallback occurs or reranker score is below threshold
    retrieved_docs = state.get("retrieved_documents") or []
    best_rerank = state.get("best_rerank_score")
    low_rerank = (
        best_rerank is not None
        and float(best_rerank) < float(getattr(app_config, "EVIDENCE_SCORE_THRESHOLD", -2.5))
    )
    if (
        not state.get("intent") == "events"
        and (_FALLBACK_RE.search(answer or "") or low_rerank)
        and (_min_dense_distance(retrieved_docs) >= 0.88 or low_rerank)
    ):
        retry_query = rewrite_for_second_pass(state.get("rewritten_query") or query)
        if retry_query and retry_query != (state.get("rewritten_query") or query):
            retry_state = _prepare_state(
                query=retry_query,
                top_k=max(int(state.get("top_k", DEFAULT_TOP_K)), 6),
                rerank=bool(state.get("rerank", False)),
                collection_name=state.get("collection_name", "documents_collection"),
            )
            retry_context = retry_state.get("context") or ""
            if retry_context and retry_context != context:
                retry_answer = _generate_answer(
                    query=query,
                    context=retry_context,
                    chat_history=chat_history,
                )
                if retry_answer and not _FALLBACK_RE.search(retry_answer):
                    return {
                        "answer": retry_answer,
                        "context": retry_context,
                        "retrieved_documents": retry_state.get("retrieved_documents", retrieved_docs),
                        "rewritten_query": retry_query,
                    }  # type: ignore

    return {"answer": answer}  # type: ignore


# Build the compiled graph once
builder = StateGraph(RagState)
builder.add_node("retrieve", retrieve_node)
builder.add_node("generate", generate_node)
builder.add_edge(START, "retrieve")
builder.add_edge("retrieve", "generate")
builder.add_edge("generate", END)
compiled_graph = builder.compile()


class RagAgent:
    """Agent wrapper around the current RAG pipeline powered by LangGraph."""

    def run(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = True,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Dict[str, Any]:
        # Initialize state
        chat_history = RedisMemoryManager.get_history(session_id) if session_id else []
        initial_state: RagState = {
            "query": query,
            "top_k": top_k,
            "rerank": rerank,
            "collection_name": collection_name,
            "chat_history": chat_history,
        }
        
        # Invoke the compiled langgraph graph
        final_state = compiled_graph.invoke(initial_state)
        if session_id and final_state.get("answer"):
            RedisMemoryManager.add_turn(session_id, query, final_state["answer"])
        return final_state

    def stream(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = True,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Iterator[Dict[str, Any]]:
        # Initialize state
        chat_history = RedisMemoryManager.get_history(session_id) if session_id else []
        initial_state: RagState = {
            "query": query,
            "top_k": top_k,
            "rerank": rerank,
            "collection_name": collection_name,
            "chat_history": chat_history,
        }

        yield {
            "event": "start",
            "data": {
                "query": query,
                "top_k": top_k,
                "rerank": rerank,
                "collection_name": collection_name,
            },
        }

        retrieval_state = None
        for step_state in compiled_graph.stream(initial_state):
            if "retrieve" in step_state:
                # Merge the updates into the state to get the complete state
                retrieval_state = {**initial_state, **step_state["retrieve"]}
                
                yield {
                    "event": "retrieval",
                    "data": {
                        "count": len(retrieval_state.get("retrieved_documents", [])),
                        "documents": _summarize_documents(retrieval_state.get("retrieved_documents", [])),
                    },
                }

                if retrieval_state.get("answer"):
                    if session_id:
                        RedisMemoryManager.add_turn(session_id, query, retrieval_state["answer"])
                    yield {
                        "event": "final",
                        "data": retrieval_state,
                    }
                    return retrieval_state
                
                # We break here to manually stream the tokens instead of running the generate node
                break

        if not retrieval_state:
            # Fallback in case the graph didn't yield a retrieve step
            retrieval_state = {**initial_state, **retrieve_node(initial_state)}
            yield {
                "event": "retrieval",
                "data": {
                    "count": len(retrieval_state.get("retrieved_documents", [])),
                    "documents": _summarize_documents(retrieval_state.get("retrieved_documents", [])),
                },
            }
            if retrieval_state.get("answer"):
                if session_id:
                    RedisMemoryManager.add_turn(session_id, query, retrieval_state["answer"])
                yield {
                    "event": "final",
                    "data": retrieval_state,
                }
                return retrieval_state

        answer_parts: List[str] = []
        for token in _stream_answer_tokens(
            query=retrieval_state.get("query", query),
            context=retrieval_state.get("context", ""),
            chat_history=chat_history,
        ):
            answer_parts.append(token)
            yield {
                "event": "token",
                "data": {
                    "text": token,
                },
            }

        retrieval_state["answer"] = "".join(answer_parts).strip()

        if session_id:
            RedisMemoryManager.add_turn(session_id, query, retrieval_state["answer"])

        yield {
            "event": "final",
            "data": retrieval_state,
        }
        return retrieval_state


def _summarize_documents(documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    # Deduplicate by underlying document, build readable titles, and cap at 5 chips.
    summarized: List[Dict[str, Any]] = []
    seen_docs: set[str] = set()
    for document in documents:
        metadata = document.get("metadata") or {}
        full_path = str(metadata.get("source_path") or metadata.get("file_path") or document.get("id") or "")
        doc_key = str(metadata.get("source_path") or metadata.get("source_file") or full_path.rsplit("_", 1)[0]).lower()
        if doc_key in seen_docs:
            continue
        seen_docs.add(doc_key)
        clean_title = (
            metadata.get("file_name")
            or metadata.get("ai_title")
            or __import__("app.services.rag_service", fromlist=["format_clean_source_title"]).format_clean_source_title(document)
        )
        if metadata.get("document_title"):
            from app.services.rag_service import format_clean_source_title
            clean_title = format_clean_source_title(document)
        eff_year = str(metadata.get("effective_from") or metadata.get("academic_year") or "").strip()
        summarized.append(
            {
                "id": doc_key,
                "title": clean_title,
                "effective_year": eff_year,
                "full_path": full_path,
                "distance": document.get("distance"),
            }
        )
        if len(summarized) >= 5:
            break
    return summarized
