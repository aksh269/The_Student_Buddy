import unittest
from unittest.mock import MagicMock, patch

from app.agents.orchestrator import Orchestrator
from app.agents.rag_agent import RagAgent


class TestAgentLayer(unittest.TestCase):
    def test_rag_agent_run_returns_final_payload(self):
        with (
            patch("app.agents.rag_agent._prepare_state") as mock_prepare_state,
            patch("app.agents.rag_agent._generate_answer") as mock_generate_answer,
        ):
            mock_prepare_state.return_value = {
                "query": "what is ds601",
                "rewritten_query": "what is ds601",
                "retrieved_documents": [{"id": "doc-1"}],
                "context": "context block",
                "rerank_applied": False,
                "collection_name": "documents_collection",
                "top_k": 3,
            }
            mock_generate_answer.return_value = "ds601 answer"

            agent = RagAgent()
            result = agent.run("what is ds601", top_k=3, rerank=True)

            self.assertEqual(result["answer"], "ds601 answer")
            self.assertEqual(result["top_k"], 3)
            mock_generate_answer.assert_called_once_with(
                query="what is ds601",
                context="context block",
                chat_history=[],
            )

    def test_rag_agent_stream_emits_ordered_events(self):
        def fake_token_stream(*args, **kwargs):
            yield "Hello"
            yield " world"

        with (
            patch("app.agents.rag_agent._prepare_state") as mock_prepare_state,
            patch("app.agents.rag_agent._stream_answer_tokens", side_effect=fake_token_stream),
        ):
            mock_prepare_state.return_value = {
                "query": "what is ds601",
                "rewritten_query": "what is ds601",
                "retrieved_documents": [{"id": "doc-1", "metadata": {"file_name": "Doc 1"}, "distance": 0.1}],
                "context": "context block",
                "rerank_applied": False,
                "collection_name": "documents_collection",
                "top_k": 3,
            }

            agent = RagAgent()
            events = list(agent.stream("what is ds601", top_k=3, rerank=False))

            self.assertEqual([event["event"] for event in events], ["start", "retrieval", "token", "token", "final"])
            self.assertEqual(events[2]["data"]["text"], "Hello")
            self.assertEqual(events[3]["data"]["text"], " world")
            self.assertEqual(events[-1]["data"]["answer"], "Hello world")

    def test_orchestrator_delegates_to_rag_agent(self):
        fake_agent = MagicMock()
        fake_agent.run.return_value = {"answer": "ok"}
        orchestrator = Orchestrator(rag_agent=fake_agent)

        result = orchestrator.run("hello", top_k=4, rerank=True)

        self.assertEqual(result["answer"], "ok")
        fake_agent.run.assert_called_once_with(
            query="hello",
            top_k=4,
            rerank=True,
            collection_name="documents_collection",
            session_id="",
        )

    def test_orchestrator_stream_delegates_to_rag_agent(self):
        fake_agent = MagicMock()
        fake_agent.stream.return_value = iter([{"event": "final", "data": {"answer": "ok"}}])
        orchestrator = Orchestrator(rag_agent=fake_agent)

        events = list(orchestrator.stream("hello", top_k=2, rerank=False))

        self.assertEqual(events[0]["event"], "final")
        fake_agent.stream.assert_called_once_with(
            query="hello",
            top_k=2,
            rerank=False,
            collection_name="documents_collection",
            session_id="",
        )

    def test_events_query_classification(self):
        from app.agents.tools.sbg_events_tool import is_events_query

        self.assertTrue(is_events_query("What events are happening this week?"))
        self.assertTrue(is_events_query("Tell me about Synapse 2026"))
        self.assertTrue(is_events_query("When is the next coding hackathon?"))
        self.assertTrue(is_events_query("Any club activities or workshops?"))
        self.assertFalse(is_events_query("What is the attendance policy for DS601?"))
        self.assertFalse(is_events_query("How many credits is machine learning?"))

    def test_rag_agent_enriches_events_queries(self):
        with (
            patch("app.agents.rag_agent._prepare_state") as mock_prepare,
            patch("app.agents.rag_agent._generate_answer") as mock_generate,
        ):
            mock_prepare.return_value = {
                "query": "What events are happening?",
                "rewritten_query": "What events are happening?",
                "retrieved_documents": [],
                "context": "",
                "rerank_applied": False,
                "collection_name": "documents_collection",
                "top_k": 3,
            }
            mock_generate.return_value = "Here are the events"

            agent = RagAgent()
            result = agent.run("What events are happening?", top_k=3)

            self.assertEqual(result["answer"], "Here are the events")
            self.assertEqual(result.get("intent"), "events")
            self.assertTrue(len(result["retrieved_documents"]) > 0)
            self.assertEqual(result["retrieved_documents"][0]["id"], "sbg-live-events-feed")


    def test_rewrite_query_resolves_context(self):
        from app.agents.rag_agent import _rewrite_query
        # Without history, query is unchanged
        self.assertEqual(_rewrite_query("what are the subjects in this program", []), "what are the subjects in this program")
        # Standalone query without pronouns is unchanged even with history
        history = [{"role": "user", "content": "tell me about msc data science"}]
        self.assertEqual(_rewrite_query("who is the director of the college", history), "who is the director of the college")


if __name__ == "__main__":
    unittest.main()

