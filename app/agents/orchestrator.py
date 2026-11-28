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
        agent = self.resolve_agent(query)
        result = agent.run(
            query=query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
            session_id=session_id,
        )
        if isinstance(result, dict) and self.last_evaluation is not None:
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
        agent = self.resolve_agent(query)
        yield from agent.stream(
            query=query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
            session_id=session_id,
        )


@lru_cache(maxsize=1)
def get_orchestrator() -> Orchestrator:
    return Orchestrator()
