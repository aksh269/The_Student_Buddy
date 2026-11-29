from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from app.agents.orchestrator import Orchestrator  # noqa: E402
from app.agents.rag_agent import retrieve_node  # noqa: E402
from app.services import rag_service  # noqa: E402


def parse_evaluation_answers_md(md_path: Path) -> List[Dict[str, Any]]:
    """Parse Q1..Qn entries from evaluation_answers.md preserving order, agent, latency, and answer."""
    text = md_path.read_text(encoding="utf-8")
    blocks = text.split("\n### Q")[1:]
    items: List[Dict[str, Any]] = []
    for block in blocks:
        first_line, rest = block.split("\n", 1)
        m_head = re.match(r"^(\d+)(?:\s*\(`([^`]+)`\))?:\s*(.+)$", first_line.strip())
        if not m_head:
            continue
        qid = m_head.group(1)
        query = m_head.group(3).strip()

        ag_m = re.search(r"\|\s*\*\*Agent\*\*\s*\|\s*`([^`]+)`", rest)
        lt_m = re.search(r"\|\s*\*\*Latency\*\*\s*\|\s*`([0-9.]+)\s*ms`", rest)
        ans = ""
        if "**Answer:**" in rest:
            ans = rest.split("**Answer:**", 1)[1].split("\n---", 1)[0].strip()

        items.append(
            {
                "qid": qid,
                "query": query,
                "agent": ag_m.group(1) if ag_m else "rag",
                "latency_ms": float(lt_m.group(1)) if lt_m else 0.0,
                "answer": ans,
            }
        )
    return items


def _classify_status(answer: str) -> str:
    low = (answer or "").lower()
    not_found_cues = (
        "could not find relevant documents",
        "no evidence provided",
        "not found in the provided",
        "i do not know",
    )
    partial_cues = (
        "not specified in the provided",
        "not mentioned in the provided",
        "not explicitly mentioned",
        "does not provide",
        "does not specify",
        "no specific information",
        "is missing",
    )
    if any(c in low for c in not_found_cues) and len(low.split()) < 30:
        return "Not Found"
    if any(c in low for c in partial_cues):
        return "Partial"
    return "Answered"


def _judge_query(
    query: str,
    answer: str,
    docs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Use Qwen3-14B-AWQ (no-think) as a structured RAG evaluator for Precision, Recall, Faithfulness, and Completeness."""
    chunk_summaries = []
    for idx, d in enumerate(docs[:8], start=1):
        sp = str((d.get("metadata") or {}).get("source_path") or d.get("id") or "doc")
        snippet = (d.get("text") or "").replace("\n", " ")[:240]
        chunk_summaries.append(f"[{idx}] ({sp}): {snippet}")
    chunks_block = "\n".join(chunk_summaries) if chunk_summaries else "(no chunks retrieved)"

    sys_prompt = (
        "You are an objective RAG evaluation judge. Return ONLY valid JSON with keys:\n"
        "- \"category\": one of [\"Admissions\", \"Academics & Exams\", \"Fees & Scholarships\", \"Placements\", \"Faculty & Admin\", \"Hostel & Campus\", \"Events & Clubs\", \"General\"]\n"
        "- \"chunk_relevant\": array of 0 or 1 (length = number of retrieved chunks shown, 1 if chunk helps answer the query)\n"
        "- \"context_recall\": float 0.0 to 1.0 (fraction of required facts in the query covered by the retrieved chunks)\n"
        "- \"faithfulness\": int 1 to 5 (5 = every claim in answer is supported by chunks, 1 = hallucinated)\n"
        "- \"completeness\": int 1 to 5 (5 = fully answers all parts of query)\n"
        "- \"note\": short <=12 word note on quality or gap"
    )
    user_prompt = (
        f"Query: {query}\n\n"
        f"Retrieved Chunks ({len(docs[:8])}):\n{chunks_block}\n\n"
        f"Model Answer:\n{answer[:900]}"
    )

    try:
        client = rag_service._get_openai_client()
        model = rag_service._get_generation_model()
        msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}]
        resp = client.chat.completions.create(
            **rag_service._completion_kwargs(model, msgs, stream=False),
            temperature=0.0,
            max_tokens=180,
            timeout=15,
        )
        raw = rag_service._strip_think_tags(resp.choices[0].message.content or "")
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
        data = json.loads(raw)
        rel_list = data.get("chunk_relevant") or []
        n_chunks = max(len(docs[:8]), 1)
        rel_clean = [1 if int(x) > 0 else 0 for x in rel_list[:n_chunks]]
        precision = sum(rel_clean) / n_chunks if docs else 0.0
        recall = max(0.0, min(1.0, float(data.get("context_recall", 0.0))))
        faith = max(1, min(5, int(data.get("faithfulness", 3))))
        comp = max(1, min(5, int(data.get("completeness", 3))))
        cat = str(data.get("category") or "General").strip()
        note = str(data.get("note") or "").replace("|", "/").replace("\n", " ").strip()[:80]
        return {
            "category": cat,
            "precision": round(precision, 2),
            "recall": round(recall, 2),
            "faithfulness": faith,
            "completeness": comp,
            "note": note,
        }
    except Exception as exc:
        return {
            "category": "General",
            "precision": 0.0,
            "recall": 0.0,
            "faithfulness": 3,
            "completeness": 3,
            "note": f"Judge parse error ({str(exc)[:40]})",
        }


def build_evaluation_matrix(
    answers_md_path: Path,
    output_md_path: Path,
    rerank: bool = False,
    top_k: int = 5,
    limit: Optional[int] = None,
) -> Path:
    items = parse_evaluation_answers_md(answers_md_path)
    if limit is not None and limit > 0:
        items = items[:limit]

    orch = Orchestrator()
    rag_service._get_query_embedder()
    rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
    model_name = rag_service._get_generation_model()

    evaluated: List[Dict[str, Any]] = []
    for item in items:
        query = item["query"]
        agent_id = item["agent"]
        selected_agent = orch.resolve_agent(query)
        with patch("app.memory.redis_store.RedisMemoryManager.get_history", return_value=[]):
            if agent_id in ("rag", "sbg_events"):
                st = retrieve_node(
                    {
                        "query": query,
                        "top_k": top_k,
                        "rerank": rerank,
                        "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                        "chat_history": [],
                    }
                )
            else:
                st = selected_agent._gather_node(
                    {
                        "query": query,
                        "top_k": top_k,
                        "rerank": rerank,
                        "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                        "chat_history": [],
                    }
                )

        docs = st.get("retrieved_documents") or []
        judge = _judge_query(query, item["answer"], docs)
        status = _classify_status(item["answer"])
        words = len(item["answer"].split())

        evaluated.append(
            {
                **item,
                **judge,
                "k_retrieved": len(docs),
                "status": status,
                "words": words,
                "reranker_used": "Yes" if st.get("rerank_applied") else "No",
            }
        )

    # Aggregate metrics
    n = len(evaluated)
    avg_prec = statistics.mean(r["precision"] for r in evaluated) if n else 0.0
    avg_rec = statistics.mean(r["recall"] for r in evaluated) if n else 0.0
    avg_faith = statistics.mean(r["faithfulness"] for r in evaluated) if n else 0.0
    avg_comp = statistics.mean(r["completeness"] for r in evaluated) if n else 0.0
    avg_words = statistics.mean(r["words"] for r in evaluated) if n else 0.0
    lats = sorted(r["latency_ms"] for r in evaluated)
    p50 = statistics.median(lats) if lats else 0.0
    p95 = lats[min(len(lats) - 1, int(len(lats) * 0.95))] if lats else 0.0

    answered_cnt = sum(1 for r in evaluated if r["status"] == "Answered")
    partial_cnt = sum(1 for r in evaluated if r["status"] == "Partial")
    not_found_cnt = sum(1 for r in evaluated if r["status"] == "Not Found")

    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in evaluated:
        by_cat[r["category"]].append(r)

    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    with output_md_path.open("w", encoding="utf-8") as out:
        out.write("# StudentBuddy Evaluation Matrix\n\n")
        out.write(f"- **Source Answers:** `{answers_md_path.name}` ({n} queries)\n")
        out.write(f"- **Generator & Judge Model:** `{model_name}`\n")
        out.write(f"- **Retrieval Stack:** Hybrid Dense (`BAAI/bge-m3`) + Cached BM25 + RRF (`RRF_K=60`) + Multi-Query / Multi-Hop\n")
        out.write(f"- **Reranker Status:** `BAAI/bge-reranker-v2-m3` is implemented in `app/services/rag_service.py`, **disabled by default** (`rerank={rerank}`)\n")
        out.write(f"- **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        out.write("## 1. Overall Evaluation Matrix Summary\n\n")
        out.write("| Metric | Value | Description |\n")
        out.write("| :--- | :---: | :--- |\n")
        out.write(f"| **Context Precision@k** | `{avg_prec:.2%}` | Fraction of retrieved top-k chunks relevant to the query |\n")
        out.write(f"| **Context Recall** | `{avg_rec:.2%}` | Fraction of required query aspects covered in retrieved context |\n")
        out.write(f"| **Faithfulness (1–5)** | `{avg_faith:.2f} / 5.00` | Claims in answer grounded in retrieved context |\n")
        out.write(f"| **Completeness (1–5)** | `{avg_comp:.2f} / 5.00` | Degree to which all parts of the question were answered |\n")
        out.write(f"| **Answered / Partial / Not Found** | `{answered_cnt} / {partial_cnt} / {not_found_cnt}` | `{answered_cnt/max(n,1):.1%}` full, `{partial_cnt/max(n,1):.1%}` partial, `{not_found_cnt/max(n,1):.1%}` missing |\n")
        out.write(f"| **Avg Answer Length** | `{avg_words:.1f} words` | Concise synthesis output size |\n")
        out.write(f"| **Latency (p50 / p95)** | `{p50:.1f} ms / {p95:.1f} ms` | End-to-end query latency |\n")
        out.write(f"| **Reranker Used** | `{'Yes' if rerank else 'No'}` | `BAAI/bge-reranker-v2-m3` (`rerank={rerank}`) |\n\n")

        out.write("## 2. Domain / Category Breakdown\n\n")
        out.write("| Category | Count | Precision@k | Context Recall | Faithfulness (1–5) | Completeness (1–5) | Answered | Partial | Not Found |\n")
        out.write("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |\n")
        for cat in sorted(by_cat.keys()):
            rows_c = by_cat[cat]
            c_n = len(rows_c)
            c_prec = statistics.mean(r["precision"] for r in rows_c)
            c_rec = statistics.mean(r["recall"] for r in rows_c)
            c_faith = statistics.mean(r["faithfulness"] for r in rows_c)
            c_comp = statistics.mean(r["completeness"] for r in rows_c)
            c_ans = sum(1 for r in rows_c if r["status"] == "Answered")
            c_part = sum(1 for r in rows_c if r["status"] == "Partial")
            c_nf = sum(1 for r in rows_c if r["status"] == "Not Found")
            out.write(
                f"| {cat} | {c_n} | {c_prec:.2%} | {c_rec:.2%} | {c_faith:.2f} | {c_comp:.2f} | {c_ans} | {c_part} | {c_nf} |\n"
            )
        out.write("\n")

        weak = [r for r in evaluated if r["recall"] < 0.6 or r["precision"] < 0.4 or r["status"] == "Not Found"]
        out.write(f"## 3. Queries Needing Attention ({len(weak)})\n\n")
        if weak:
            out.write("| Q# | Category | Precision@k | Context Recall | Status | Query | Note |\n")
            out.write("| :---: | :--- | :---: | :---: | :---: | :--- | :--- |\n")
            for r in weak:
                safe_q = r["query"].replace("|", "\\|")
                out.write(
                    f"| Q{r['qid']} | {r['category']} | {r['precision']:.2f} | {r['recall']:.2f} | {r['status']} | {safe_q} | {r['note']} |\n"
                )
        else:
            out.write("_No low-recall or missing-answer queries detected._\n")
        out.write("\n")

        out.write("## 4. Per-Query Evaluation Matrix (All Queries)\n\n")
        out.write("| Q# | Category | Agent | Reranker | k | Precision@k | Context Recall | Faithfulness | Completeness | Status | Words | Latency (ms) | Query | Note |\n")
        out.write("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |\n")
        for r in evaluated:
            safe_q = r["query"].replace("|", "\\|")
            out.write(
                f"| Q{r['qid']} | {r['category']} | `{r['agent']}` | {r['reranker_used']} | {r['k_retrieved']} | "
                f"{r['precision']:.2f} | {r['recall']:.2f} | {r['faithfulness']}/5 | {r['completeness']}/5 | "
                f"{r['status']} | {r['words']} | {r['latency_ms']:.1f} | {safe_q} | {r['note']} |\n"
            )

    return output_md_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate evaluation_matrix.md with Precision, Recall, Faithfulness, and Completeness.")
    parser.add_argument("--answers", type=Path, default=Path(__file__).resolve().parent / "evaluation_answers.md")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "evaluation_matrix.md")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    out = build_evaluation_matrix(
        answers_md_path=args.answers,
        output_md_path=args.output,
        rerank=args.rerank,
        top_k=args.top_k,
        limit=args.limit,
    )
    print(f"Wrote evaluation matrix to: {out}")


if __name__ == "__main__":
    main()
