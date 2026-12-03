from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import MagicMock, patch

from app import config as app_config
from app.services import rag_service
from app.services.clarifier import check_clarification_needed
from app.services.guardrails import mask_sensitive_pii


def test_token_budget_prevents_overlong_input():
    long_history = [{"role": "user", "content": "word " * 400} for _ in range(10)]
    long_context = "\n\n---\n\n".join([f"[Document: doc{i}.md]\n" + ("fact " * 500) for i in range(8)])
    msgs = [{"role": "system", "content": "sys"}] + long_history + [{"role": "user", "content": long_context}]
    fitted = rag_service.fit_messages_to_token_budget(msgs, max_output_tokens=380, max_model_len=4096)
    total = sum(rag_service.count_tokens(m["content"]) for m in fitted)
    assert total + 380 <= 4096


def test_remote_reranker_fake_server(monkeypatch):
    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            # Reverse-score so second passage wins
            scores = [float(i) for i in range(len(body["passages"]))]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"scores": scores}).encode("utf-8"))

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_port
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        monkeypatch.setattr(app_config, "RERANKER_URL", f"http://127.0.0.1:{port}")
        docs = [{"id": "d1", "text": "first"}, {"id": "d2", "text": "second"}]
        ranked, applied = rag_service._rerank_documents("test query", docs)
        assert applied is True
        assert ranked[0]["id"] == "d2"
    finally:
        srv.shutdown()


def test_secret_masking_redacts_env_key(monkeypatch):
    monkeypatch.setenv("VLLM_API_KEY", "super-secret-test-key-123")
    masked = mask_sensitive_pii("Header Bearer super-secret-test-key-123 leaked")
    assert "super-secret-test-key-123" not in masked
    assert "[REDACTED_SECRET]" in masked


def test_streaming_error_path_returns_polite_message():
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = RuntimeError("timeout")
    with (
        patch("app.services.rag_service._get_openai_client", return_value=mock_client),
        patch("app.services.rag_service._get_generation_model", return_value="Qwen/Qwen3-14B-AWQ"),
    ):
        tokens = list(rag_service._stream_answer_tokens("test", "ctx"))
    joined = "".join(tokens)
    assert "temporarily slow or unreachable" in joined


def test_clarifier_on_vague_set_sample():
    assert check_clarification_needed("give course curriculum") is not None
    assert check_clarification_needed("syllabus") is not None
    assert check_clarification_needed("I need a bonafide certificate. Which office should I visit?") is None
