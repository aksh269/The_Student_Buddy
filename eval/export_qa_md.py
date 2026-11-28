from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from app.agents.orchestrator import Orchestrator  # noqa: E402
from app.agents.rag_agent import retrieve_node  # noqa: E402
from app.services import rag_service  # noqa: E402


def generate_qa_markdown(
    dataset_path: Path,
    output_path: Path,
    top_k: int = 5,
    rerank: bool = False,
    limit: int | None = None,
) -> Path:
    with dataset_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if limit is not None and limit > 0:
        rows = rows[:limit]

    orch = Orchestrator()
    rag_service._get_query_embedder()
    model_name = rag_service._get_generation_model()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as out:
        out.write("# StudentBuddy Evaluation Answers\n\n")
        out.write(f"- **Dataset:** `{dataset_path.name}` ({len(rows)} questions)\n")
        out.write(f"- **Model:** `{model_name}`\n")
        out.write(f"- **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        out.write("---\n\n")
        out.flush()

        for idx, row in enumerate(rows, start=1):
            qid = row.get("id") or f"Q{idx:02d}"
            bucket = row.get("bucket") or "general"
            query = row["query"]
            history: List[Dict[str, str]] = json.loads(row.get("history_json") or "[]")

            t0 = time.perf_counter()
            eval_decision = orch.evaluate(query) if hasattr(orch, "evaluate") else {"selected_agent": "rag"}
            selected_agent_id = eval_decision["selected_agent"]
            selected_agent = orch.resolve_agent(query)

            with patch("app.memory.redis_store.RedisMemoryManager.get_history", return_value=history):
                if selected_agent_id in ("rag", "sbg_events"):
                    state_out = retrieve_node(
                        {
                            "query": query,
                            "top_k": top_k,
                            "rerank": rerank,
                            "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                            "chat_history": history,
                        }
                    )
                else:
                    state_out = selected_agent._gather_node(
                        {
                            "query": query,
                            "top_k": top_k,
                            "rerank": rerank,
                            "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                            "chat_history": history,
                        }
                    )

            context = state_out.get("context") or ""
            rewritten = state_out.get("rewritten_query") or query
            docs = state_out.get("retrieved_documents") or []
            sources = [
                str((d.get("metadata") or {}).get("source_path") or d.get("id") or "")
                for d in docs[:5]
            ]

            try:
                answer = rag_service._generate_answer(
                    query=query,
                    context=context,
                    chat_history=history,
                )
            except Exception as exc:
                answer = f"[LLM_ERROR: {exc}]"

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

            out.write(f"## {qid} (`{bucket}`)\n\n")
            out.write(f"**Question:** {query}\n\n")
            if rewritten and rewritten != query:
                out.write(f"- **Rewritten Query:** {rewritten}\n")
            out.write(f"- **Agent:** `{selected_agent_id}` | **Latency:** `{elapsed_ms} ms`\n")
            if sources:
                out.write(f"- **Top Sources:** {', '.join(f'`{s}`' for s in sources if s)}\n")
            out.write(f"\n**Answer:**\n\n{answer}\n\n---\n\n")
            out.flush()

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run evaluation questions and export Question & Answer markdown.")
    parser.add_argument("--dataset", type=Path, default=Path(__file__).resolve().parent / "dataset.csv")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "evaluation_answers.md")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    out = generate_qa_markdown(
        dataset_path=args.dataset,
        output_path=args.output,
        top_k=args.top_k,
        rerank=args.rerank,
        limit=args.limit,
    )
    print(f"Wrote evaluation Q&A markdown to: {out}")


if __name__ == "__main__":
    main()
