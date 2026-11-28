from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Dict, Iterator, Optional

from app.agents.evaluation_matrix import evaluate_agents
from app.agents.rag_agent import RagAgent
from app.agents.specialized_agents import (
    AcademicAdvisorAgent,
    AdminConciergeAgent,
    EventsCalendarAgent,
    FacultyMatcherAgent,
    GradeSimulatorAgent,
    PlacementAgent,
)
from app.services.guardrails import validate_and_sanitize_output, validate_input
from app.services.rag_service import DEFAULT_TOP_K

LOGGER = logging.getLogger(__name__)


class Orchestrator:
    """
    Multi-agent supervisor that builds a retrieval evaluation matrix for every
    incoming prompt and selects the highest-scoring specialist agent or RagAgent.
    """

    def __init__(
        self,
        rag_agent: RagAgent | None = None,
        specialized_agents: Optional[Dict[str, Any]] = None,
        enable_multi_agent: Optional[bool] = None,
    ) -> None:
        self._rag_agent = rag_agent or RagAgent()
        # Preserve backwards compatibility when unit tests inject a mock RagAgent directly
        if enable_multi_agent is None:
            self._enable_multi_agent = rag_agent is None or specialized_agents is not None
        else:
            self._enable_multi_agent = enable_multi_agent

        if specialized_agents is not None:
            self._specialized_agents = specialized_agents
        elif self._enable_multi_agent:
            self._specialized_agents = {
                "academic_advisor": AcademicAdvisorAgent(),
                "placement": PlacementAgent(),
                "faculty_matcher": FacultyMatcherAgent(),
                "admin_concierge": AdminConciergeAgent(),
                "events_calendar": EventsCalendarAgent(),
                "grade_simulator": GradeSimulatorAgent(),
            }
        else:
            self._specialized_agents = {}

        self.last_evaluation: Optional[Dict[str, Any]] = None

    def evaluate(self, query: str) -> Dict[str, Any]:
        """Score all candidate agents using the retrieval evaluation matrix."""
        evaluation = evaluate_agents(query)
        self.last_evaluation = evaluation
        return evaluation

    def resolve_agent(self, query: str) -> Any:
        """Select the highest-scoring agent from the retrieval evaluation matrix."""
        if not self._enable_multi_agent:
            return self._rag_agent

        evaluation = self.evaluate(query)
        selected_id = evaluation["selected_agent"]
        if selected_id in self._specialized_agents:
            LOGGER.info(
                "Orchestrator selected '%s' (score=%.4f) from retrieval evaluation matrix",
                selected_id,
                evaluation["selected_score"],
            )
            return self._specialized_agents[selected_id]

        LOGGER.info("Orchestrator selected default RagAgent (score=%.4f)", evaluation["selected_score"])
        return self._rag_agent

    def run(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Dict[str, Any]:
        in_guard = validate_input(query)
        if not in_guard.allowed:
            return {
                "query": query,
                "answer": in_guard.refusal_message or "Request blocked by input guardrail.",
                "guardrail_blocked": in_guard.reason,
                "retrieved_documents": [],
                "context": "",
            }

        clean_query = in_guard.sanitized_text
        agent = self.resolve_agent(clean_query)
        result = agent.run(
            query=clean_query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
            session_id=session_id,
        )
        if isinstance(result, dict):
            if result.get("answer"):
                result["answer"] = validate_and_sanitize_output(
                    result["answer"],
                    context=result.get("context", ""),
                    query=clean_query,
                )
            if self.last_evaluation is not None:
                result.setdefault("evaluation_matrix", self.last_evaluation["matrix"])
        return result

    def stream(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        rerank: bool = False,
        collection_name: str = "documents_collection",
        session_id: str = "",
    ) -> Iterator[Dict[str, Any]]:
        in_guard = validate_input(query)
        if not in_guard.allowed:
            refusal = in_guard.refusal_message or "Request blocked by input guardrail."
            yield {"event": "status", "data": {"message": "Guardrail check completed"}}
            yield {
                "event": "final",
                "data": {
                    "answer": refusal,
                    "guardrail_blocked": in_guard.reason,
                    "retrieved_documents": [],
                },
            }
            yield {"event": "done", "data": {}}
            return

        clean_query = in_guard.sanitized_text
        agent = self.resolve_agent(clean_query)
        for event in agent.stream(
            query=clean_query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
            session_id=session_id,
        ):
            if event.get("event") == "final" and isinstance(event.get("data"), dict):
                ans = event["data"].get("answer")
                if ans:
                    event["data"]["answer"] = validate_and_sanitize_output(
                        ans, context="", query=clean_query
                    )
            yield event


@lru_cache(maxsize=1)
def get_orchestrator() -> Orchestrator:
    return Orchestrator()
