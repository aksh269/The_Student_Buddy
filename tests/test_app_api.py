import unittest
from unittest.mock import patch

from app.api.routes import health, iter_chat_sse_events
from app.api.schemas import ChatRequest
from app.main import app


class TestAppApi(unittest.TestCase):
    def test_health_endpoint(self):
        response = health()

        self.assertEqual(response.model_dump(), {"status": "ok"})
        self.assertIn("/health", app.openapi()["paths"])

    def test_chat_stream_endpoint_returns_sse(self):
        class FakeOrchestrator:
            def stream(self, query, top_k, rerank, collection_name, session_id=""):
                return iter(
                    [
                        {"event": "start", "data": {"query": query}},
                        {"event": "retrieval", "data": {"count": 1, "documents": [{"id": "doc-1"}]}},
                        {"event": "token", "data": {"text": "hello"}},
                        {"event": "final", "data": {"answer": "hello"}},
                    ]
                )

        with patch("app.api.routes.get_orchestrator", return_value=FakeOrchestrator()):
            body = "".join(
                iter_chat_sse_events(
                    FakeOrchestrator(),
                    ChatRequest(query="hello", top_k=2, rerank=False),
                )
            )

        self.assertIn("event: start", body)
        self.assertIn("event: retrieval", body)
        self.assertIn("event: token", body)
        self.assertIn("event: final", body)
        self.assertLess(body.index("event: start"), body.index("event: retrieval"))
        self.assertLess(body.index("event: retrieval"), body.index("event: token"))
        self.assertLess(body.index("event: token"), body.index("event: final"))

    def test_events_endpoint(self):
        from unittest.mock import patch
        from app.api.routes import get_events

        sample_event = [{"title": "Synapse 2026", "date": "2026-03-10", "url": "https://sbg.dau.ac.in", "source": "SBG"}]
        with patch("app.api.routes.fetch_sbg_events", return_value=sample_event):
            res = get_events()
        self.assertTrue(len(res.events) > 0)
        self.assertIn("/events", app.openapi()["paths"])

    def test_refresh_events_endpoint(self):
        from unittest.mock import patch
        from app.api.routes import refresh_events

        sample_event = [{"title": "Synapse 2026", "date": "2026-03-10", "url": "https://sbg.dau.ac.in", "source": "SBG"}]
        with patch("app.api.routes.refresh_sbg_events", return_value=sample_event):
            res = refresh_events()
        self.assertEqual(res.status, "ok")
        self.assertTrue(res.count > 0)
        self.assertIn("/events/refresh", app.openapi()["paths"])


if __name__ == "__main__":
    unittest.main()

