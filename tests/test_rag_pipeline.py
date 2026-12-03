import importlib
import unittest
from unittest.mock import MagicMock, patch


class TestRagService(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app.services.rag_service as rag_service  # noqa: F401
        cls.service = importlib.reload(importlib.import_module("app.services.rag_service"))

    def test_run_rag_query_returns_structured_response(self):
        with (
            patch("app.services.rag_service.get_chroma_client") as mock_get_chroma_client,
            patch("app.services.rag_service._get_openai_client") as mock_get_openai_client,
            patch("app.services.rag_service._get_query_embedder") as mock_get_query_embedder,
        ):
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                "documents": [["first document text", "second document text"]],
                "metadatas": [[
                    {"file_name": "Document 1", "chunk_index": 0},
                    {"file_name": "Document 2", "chunk_index": 1},
                ]],
                "distances": [[0.1, 0.2]],
                "ids": [["id-1", "id-2"]],
            }
            mock_client = MagicMock()
            mock_client.get_collection.return_value = mock_collection
            mock_get_chroma_client.return_value = mock_client

            mock_embedder = MagicMock()
            mock_embedder.encode.return_value = __import__("numpy").array([[1.0, 0.0]])
            mock_get_query_embedder.return_value = mock_embedder

            mock_openai = MagicMock()
            mock_openai.chat.completions.create.return_value = MagicMock(
                choices=[MagicMock(message=MagicMock(content="final answer"))]
            )
            mock_get_openai_client.return_value = mock_openai

            result = self.service.run_rag_query("what is the campus wifi password?", top_k=2)

            self.assertEqual(result["query"], "what is the campus wifi password?")
            self.assertEqual(result["rewritten_query"], "what is the campus wifi password?")
            self.assertEqual(result["answer"], "final answer")
            self.assertEqual(result["top_k"], 2)
            self.assertFalse(result["rerank_applied"])
            self.assertEqual(len(result["retrieved_documents"]), 2)
            self.assertIn("[Document: Document 1]", result["context"])
            self.assertIn("[Document: Document 2]", result["context"])
            mock_openai.chat.completions.create.assert_called_once()
            call_kwargs = mock_openai.chat.completions.create.call_args.kwargs
            self.assertEqual(call_kwargs["model"], self.service._get_generation_model())
            self.assertEqual(call_kwargs["messages"][0]["role"], "system")

    def test_run_rag_query_applies_rerank_when_enabled(self):
        with (
            patch("app.services.rag_service.get_chroma_client") as mock_get_chroma_client,
            patch("app.services.rag_service._get_query_embedder") as mock_get_query_embedder,
            patch("app.services.rag_service._get_reranker") as mock_get_reranker,
            patch("app.services.rag_service._get_openai_client") as mock_get_openai_client,
        ):
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                "documents": [["first", "second"]],
                "metadatas": [[
                    {"file_name": "Document 1", "chunk_index": 0},
                    {"file_name": "Document 2", "chunk_index": 1},
                ]],
                "distances": [[0.1, 0.2]],
                "ids": [["id-1", "id-2"]],
            }
            mock_client = MagicMock()
            mock_client.get_collection.return_value = mock_collection
            mock_get_chroma_client.return_value = mock_client

            mock_embedder = MagicMock()
            mock_embedder.encode.side_effect = [
                __import__("numpy").array([[1.0, 0.0]]),
                __import__("numpy").array([[1.0, 0.0]]),
                __import__("numpy").array([[0.1, 0.9], [0.9, 0.1]]),
            ]
            mock_get_query_embedder.return_value = mock_embedder
            mock_get_reranker.return_value.predict.return_value = [0.1, 0.9]

            mock_openai = MagicMock()
            mock_openai.chat.completions.create.return_value = MagicMock(
                choices=[MagicMock(message=MagicMock(content="final answer"))]
            )
            mock_get_openai_client.return_value = mock_openai

            result = self.service.run_rag_query("how do I register for classes?", rerank=True)

            self.assertTrue(result["rerank_applied"])
            self.assertEqual(result["retrieved_documents"][0]["id"], "id-2")
            self.assertEqual(result["retrieved_documents"][1]["id"], "id-1")


if __name__ == "__main__":
    unittest.main()
