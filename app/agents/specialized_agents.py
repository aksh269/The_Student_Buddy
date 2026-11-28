from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, List, Optional, Tuple
from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.query_understanding import (
    decompose_query,
    expand_domain_acronyms,
    rewrite_with_history,
)
from app.agents.tools.academic_tools import search_course_catalog
from app.agents.tools.admin_tools import (
    build_application_template,
    detect_application_type,
    search_admin_procedures,
)
from app.agents.tools.calendar_tools import extract_academic_deadlines
from app.agents.tools.faculty_tools import search_faculty_profiles
from app.agents.tools.grade_tools import calculate_spi_cpi, parse_grade_simulation_query
from app.agents.tools.placement_tools import (
    evaluate_placement_rules,
    extract_placement_parameters,
    search_placement_docs,
)
from app.agents.tools.sbg_events_tool import fetch_sbg_events
from app.memory.redis_store import RedisMemoryManager
from app.services.rag_service import (
    DEFAULT_TOP_K,
    _generate_answer,
    _prepare_state,
    _stream_answer_tokens,
)
from app.services.sbg_scraper import format_events_as_context

LOGGER = logging.getLogger(__name__)


class AgentState(TypedDict, total=False):
    query: str
    top_k: int
    rerank: bool
    collection_name: str
    chat_history: List[Dict[str, str]]
    retrieved_documents: List[Dict[str, Any]]
    context: str
    fallback_answer: str
    answer: Optional[str]
    intent: str
    agent_id: str
    agent_name: str
    agent_icon: str


def _chromadb_rag_context(
    query: str,
    top_k: int,
    rerank: bool,
    collection_name: str,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Use the exact hybrid BGE-M3 + BM25 + RRF ChromaDB pipeline with decomposition & acronym expansion."""
    try:
        sub_queries = decompose_query(query)
        if len(sub_queries) > 1:
            from app.services.rag_service import _prepare_state_multi

            prepared = _prepare_state_multi(
                queries=[expand_domain_acronyms(sq) for sq in sub_queries],
                original_query=query,
                top_k=top_k,
                rerank=rerank,
                collection_name=collection_name,
            )
        else:
            prepared = _prepare_state(
                query=expand_domain_acronyms(query),
                top_k=top_k,
                rerank=rerank,
                collection_name=collection_name,
            )
        return prepared.get("context", ""), prepared.get("retrieved_documents", [])
    except Exception as exc:
        LOGGER.warning("ChromaDB retrieval unavailable (%s)", exc)
        return "", []


class BaseSpecializedAgent:
    """
    Base class for LangGraph-backed specialist agents sharing the exact same
    `.run()` and `.stream()` SSE contract as `RagAgent`.
    """

    agent_id: str = "base"
    agent_name: str = "Specialist Agent"
    agent_icon: str = "🤖"

    def __init__(self) -> None:
        builder = StateGraph(AgentState)
        builder.add_node("gather", self._gather_node)
        builder.add_node("synthesize", self._synthesize_node)
        builder.add_edge(START, "gather")
        builder.add_edge("gather", "synthesize")
        builder.add_edge("synthesize", END)
        self._graph = builder.compile()

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        raise NotImplementedError

    def _gather_node(self, state: AgentState) -> AgentState:
        raw_query = state.get("query", "")
        chat_history = state.get("chat_history", [])
        effective_query = rewrite_with_history(raw_query, chat_history)
        context, docs, fallback = self.build_tool_context(
            query=effective_query,
            top_k=state.get("top_k", DEFAULT_TOP_K),
            rerank=state.get("rerank", False),
            collection_name=state.get("collection_name", "documents_collection"),
        )
        return {
            **state,
            "rewritten_query": effective_query,
            "context": context.strip(),
            "retrieved_documents": docs,
            "fallback_answer": fallback,
            "intent": self.agent_id,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "agent_icon": self.agent_icon,
        }

    def _synthesize_node(self, state: AgentState) -> AgentState:
        if state.get("answer"):
            return state
        try:
            answer = _generate_answer(
                query=state["query"],
                context=state.get("context", ""),
                chat_history=state.get("chat_history", []),
            )
        except Exception as exc:
            LOGGER.warning("%s LLM synthesis unavailable (%s); returning structured tool response.", self.agent_name, exc)
            answer = state.get("fallback_answer") or "Unable to reach the LLM endpoint right now."
        return {"answer": answer}  # type: ignore

    @staticmethod
    def _summarize_docs(documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        summarized: List[Dict[str, Any]] = []
        for doc in documents:
            meta = doc.get("metadata") or {}
            summarized.append({
                "id": doc.get("id") or doc.get("source_path"),
                "title": doc.get("title") or meta.get("document_title") or meta.get("file_name") or doc.get("id"),
                "distance": doc.get("distance", 0.0),
            })
        return summarized

    def run(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Dict[str, Any]:
        chat_history = RedisMemoryManager.get_history(session_id) if session_id else []
        initial_state: AgentState = {
            "query": query,
            "top_k": top_k,
            "rerank": rerank,
            "collection_name": collection_name,
            "chat_history": chat_history,
        }
        final_state = self._graph.invoke(initial_state)
        if session_id and final_state.get("answer"):
            RedisMemoryManager.add_turn(session_id, query, final_state["answer"])
        return final_state

    def stream(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Iterator[Dict[str, Any]]:
        chat_history = RedisMemoryManager.get_history(session_id) if session_id else []
        initial_state: AgentState = {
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
                "agent_id": self.agent_id,
                "agent_name": self.agent_name,
                "agent_icon": self.agent_icon,
            },
        }

        gathered = self._gather_node(initial_state)
        yield {
            "event": "retrieval",
            "data": {
                "count": len(gathered.get("retrieved_documents", [])),
                "documents": self._summarize_docs(gathered.get("retrieved_documents", [])),
                "agent_id": self.agent_id,
                "agent_name": self.agent_name,
                "agent_icon": self.agent_icon,
                "intent": self.agent_id,
            },
        }

        answer_parts: List[str] = []
        try:
            for token in _stream_answer_tokens(
                query=query,
                context=gathered.get("context", ""),
                chat_history=chat_history,
            ):
                answer_parts.append(token)
                yield {"event": "token", "data": {"text": token}}
        except Exception as exc:
            LOGGER.warning("%s streaming fallback triggered (%s).", self.agent_name, exc)
            fallback = gathered.get("fallback_answer") or "Unable to reach the LLM endpoint right now."
            answer_parts = [fallback]
            yield {"event": "token", "data": {"text": fallback}}

        gathered["answer"] = "".join(answer_parts).strip()
        if session_id and gathered["answer"]:
            RedisMemoryManager.add_turn(session_id, query, gathered["answer"])

        yield {"event": "final", "data": gathered}


class AcademicAdvisorAgent(BaseSpecializedAgent):
    agent_id = "academic_advisor"
    agent_name = "Academic Roadmap Agent"
    agent_icon = "🎓"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        rag_ctx, rag_docs = _chromadb_rag_context(query, top_k=top_k, rerank=rerank, collection_name=collection_name)
        course_hits = search_course_catalog(query, max_results=2)

        parts: List[str] = []
        if rag_ctx:
            parts.append(rag_ctx)
        for hit in course_hits:
            if hit.get("course_code") or hit.get("prerequisites"):
                parts.append(
                    f"Course Metadata ({hit['source_path']}):\n"
                    f"Title: {hit['title']} | Code: {hit.get('course_code') or 'N/A'} | "
                    f"Credits: {hit.get('credits') or 'N/A'}\n"
                    f"Prerequisites: {hit.get('prerequisites') or 'See syllabus'}"
                )

        if course_hits:
            top = course_hits[0]
            fallback = (
                f"### 🎓 Academic Advisor: {top['title']}\n"
                f"- **Course Code:** {top.get('course_code') or 'N/A'}\n"
                f"- **Credits:** {top.get('credits') or 'See document'}\n"
                f"- **Prerequisites:** {top.get('prerequisites') or 'Refer to course description'}\n"
                f"- **Source:** `{top['source_path']}`\n\n"
                f"{top['excerpt'][:800]}"
            )
        else:
            fallback = "I could not find matching course or curriculum records."

        return "\n\n---\n\n".join(parts), rag_docs or course_hits, fallback


class PlacementAgent(BaseSpecializedAgent):
    agent_id = "placement"
    agent_name = "Placement & Career Agent"
    agent_icon = "💼"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        rag_ctx, rag_docs = _chromadb_rag_context(query, top_k=top_k, rerank=rerank, collection_name=collection_name)
        params = extract_placement_parameters(query)
        eval_res = evaluate_placement_rules(**params)

        eval_summary = (
            f"Placement Rule Evaluation:\n"
            f"- Eligible: {eval_res['eligible']}\n"
            f"- Target Category: {eval_res['target_category']}\n"
            f"- Current Offer Category: {eval_res['current_offer_category']}\n"
            f"- Dream Company Exception: {eval_res['is_dream_company']}\n"
            f"- Notes: {'; '.join(eval_res['policy_notes']) or 'Standard placement eligibility applies.'}"
        )

        parts = [p for p in (rag_ctx, eval_summary) if p]
        docs = rag_docs or search_placement_docs(query, max_results=3)

        fallback = (
            f"### 💼 Placement Eligibility Assessment\n"
            f"- **Eligibility Status:** {'Eligible' if eval_res['eligible'] else 'Not Eligible'}\n"
            f"- **Target Category:** {eval_res['target_category']}\n"
            f"- **Dream Exception:** {'Yes' if eval_res['is_dream_company'] else 'No'}\n\n"
            + "\n".join(f"- {n}" for n in eval_res["policy_notes"])
        )
        return "\n\n---\n\n".join(parts), docs, fallback


class FacultyMatcherAgent(BaseSpecializedAgent):
    agent_id = "faculty_matcher"
    agent_name = "Faculty Research Matcher"
    agent_icon = "🔬"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        rag_ctx, rag_docs = _chromadb_rag_context(query, top_k=min(3, top_k), rerank=rerank, collection_name=collection_name)
        matches = search_faculty_profiles(query, top_n=4)

        parts: List[str] = []
        lines_fb = ["### 🔬 Recommended Faculty Advisors\n"]
        for i, f in enumerate(matches, start=1):
            parts.append(
                f"Faculty Match {i}: {f['name']} ({f['source_path']})\n"
                f"Email: {f['email'] or 'N/A'} | Education: {f['education']}\n"
                f"Specialization: {f['specialization']}\n"
                f"Teaching: {f['teaching']}"
            )
            lines_fb.append(
                f"{i}. **{f['name']}** ({f['email'] or 'see directory'})\n"
                f"   - *Specialization:* {f['specialization'] or f['biography'][:160]}"
            )

        if rag_ctx:
            parts.append(rag_ctx)

        return "\n\n---\n\n".join(parts), matches or rag_docs, "\n".join(lines_fb)


class AdminConciergeAgent(BaseSpecializedAgent):
    agent_id = "admin_concierge"
    agent_name = "Campus Admin Concierge"
    agent_icon = "🏛️"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        rag_ctx, rag_docs = _chromadb_rag_context(query, top_k=top_k, rerank=rerank, collection_name=collection_name)
        app_type = detect_application_type(query)
        template = build_application_template(app_type)

        parts = [p for p in (rag_ctx, f"Official Draft Application Template ({app_type}):\n{template}") if p]
        docs = rag_docs or search_admin_procedures(query, max_results=3)

        fallback = f"### 🏛️ Administrative Procedure & Draft Template\n\n```text\n{template}\n```"
        return "\n\n---\n\n".join(parts), docs, fallback


class EventsCalendarAgent(BaseSpecializedAgent):
    agent_id = "events_calendar"
    agent_name = "Events & Calendar Agent"
    agent_icon = "📅"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        events = fetch_sbg_events()
        deadlines = extract_academic_deadlines()
        events_ctx = format_events_as_context(events)

        deadline_text = "\n\n".join(
            f"Notice: {d['title']} ({d['source_path']})\nDates mentioned: {d['dates_mentioned']}"
            for d in deadlines
        )
        context = (
            f"Live SBG Campus Events:\n{events_ctx}\n\n"
            f"Academic Deadline Notices:\n{deadline_text}\n\n"
            "Downloadable Calendar (.ics): `/api/events/calendar.ics`"
        )
        docs = [
            {"id": "sbg-live-events-feed", "title": "SBG Live Campus Events Feed", "distance": 0.0}
        ] + [{"id": d["source_path"], "title": d["title"], "distance": 0.0} for d in deadlines]

        fallback = (
            f"### 📅 Campus Events & Calendar Export\n"
            f"- Found **{len(events)}** campus events and **{len(deadlines)}** academic deadline notices.\n"
            f"- Download your `.ics` calendar file from: `/api/events/calendar.ics`\n\n"
            f"{events_ctx[:900]}"
        )
        return context, docs, fallback


class GradeSimulatorAgent(BaseSpecializedAgent):
    agent_id = "grade_simulator"
    agent_name = "SPI/CPI Simulator Agent"
    agent_icon = "📊"

    def build_tool_context(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        parsed = parse_grade_simulation_query(query)
        if not parsed["courses"]:
            help_msg = (
                "To calculate your SPI or project your CPI, please include course credits and expected grades.\n\n"
                "**Example:** *Calculate SPI for 4 credits AA, 4 credits AB, 3 credits BB with current CPI 8.1 over 60 credits.*"
            )
            return help_msg, [], help_msg

        result = calculate_spi_cpi(
            courses=parsed["courses"],
            current_cpi=parsed["current_cpi"],
            completed_credits=parsed["completed_credits"],
        )

        rows = "\n".join(
            f"| {b['course']} | {b['credits']} | {b['grade']} | {b['grade_point']} |"
            for b in result["breakdown"]
        )
        alerts = "\n".join(f"- {a}" for a in result["policy_alerts"])
        summary = (
            f"### 📊 SPI & CPI Simulation Results\n\n"
            f"- **Semester SPI:** **{result['spi']:.2f} / 10.00**\n"
            f"- **Semester Credits:** {result['semester_credits']}\n"
            f"- **Projected Cumulative CPI:** **{result['projected_cpi']:.2f} / 10.00**\n\n"
            f"| Course | Credits | Grade | Grade Point |\n|---|---|---|---|\n{rows}\n\n"
            f"**Policy Checks:**\n{alerts}"
        )
        docs = [{"id": "grade-simulator-calculator", "title": "DAU 10-Point Grade Simulator", "distance": 0.0}]
        return summary, docs, summary


AGENT_CATALOG: List[Dict[str, str]] = [
    {
        "id": "academic_advisor",
        "name": "Academic Roadmap Agent",
        "icon": "🎓",
        "description": "Course prerequisites, credit structures, electives, and minor/honours planning.",
        "example_prompt": "What are the prerequisites and credits for CS301?",
    },
    {
        "id": "placement",
        "name": "Placement & Career Agent",
        "icon": "💼",
        "description": "Evaluates Category I/II offers, Dream company exceptions, and rejection policies.",
        "example_prompt": "I already have an 8 LPA offer. Am I eligible for a Dream company of 18 LPA?",
    },
    {
        "id": "faculty_matcher",
        "name": "Faculty Research Matcher",
        "icon": "🔬",
        "description": "Matches your BTP/thesis topic with DA-IICT professors and specializations.",
        "example_prompt": "Which faculty members work on computer vision and image processing for BTP?",
    },
    {
        "id": "admin_concierge",
        "name": "Campus Admin Concierge",
        "icon": "🏛️",
        "description": "Explains procedures and drafts leave, medical, or ID card applications.",
        "example_prompt": "Draft a medical leave application for missing an in-sem exam.",
    },
    {
        "id": "events_calendar",
        "name": "Events & Calendar Agent",
        "icon": "📅",
        "description": "Surfaces SBG campus events, registration deadlines, and generates .ics calendars.",
        "example_prompt": "Show upcoming academic deadlines and give me an .ics calendar link.",
    },
    {
        "id": "grade_simulator",
        "name": "SPI/CPI Simulator Agent",
        "icon": "📊",
        "description": "Calculates SPI/CPI on the 10-point scale and checks scholarship thresholds.",
        "example_prompt": "Calculate SPI for 4 credits AA, 4 credits AB, 3 credits BB with current CPI 8.1 over 60 credits",
    },
]
