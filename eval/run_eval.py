from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Avoid offline HuggingFace retries if weights are cached locally
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from app.agents.orchestrator import Orchestrator  # noqa: E402
from app.agents.rag_agent import _rewrite_query  # noqa: E402
from app.services import rag_service  # noqa: E402
from db.get_connection import get_chroma_client  # noqa: E402


def _parse_gold_groups(gold_docs_field: str) -> List[List[str]]:
    """
    `gold_docs` supports `;` for required sub-parts (AND) and `|` for acceptable aliases (OR).
    Example: "docA|docB;docC" means (docA OR docB) AND (docC).
    """
    groups: List[List[str]] = []
    for part in (gold_docs_field or "").split(";"):
        alts = [a.strip() for a in part.split("|") if a.strip()]
        if alts:
            groups.append(alts)
    return groups


def _parse_fact_groups(facts_field: str) -> List[List[str]]:
    groups: List[List[str]] = []
    for part in (facts_field or "").split(";"):
        alts = [a.strip() for a in part.split("|") if a.strip()]
        if alts:
            groups.append(alts)
    return groups


def _doc_source_path(doc: Dict[str, Any]) -> str:
    meta = doc.get("metadata") or {}
    sp = meta.get("source_path") or doc.get("source_path") or ""
    if sp:
        return str(sp)
    doc_id = str(doc.get("id") or "")
    # Strip trailing _<chunk_idx>
    if "_" in doc_id:
        prefix, tail = doc_id.rsplit("_", 1)
        if tail.isdigit():
            return prefix
    return doc_id


def _evaluate_retrieval(retrieved_docs: List[Dict[str, Any]], gold_groups: List[List[str]], k: int = 5) -> Tuple[float, float, bool]:
    top_docs = retrieved_docs[:k]
    top_sources = [_doc_source_path(d) for d in top_docs]

    # Recall@k across required gold groups
    matched_groups = 0
    first_hit_rank: Optional[int] = None

    for grp in gold_groups:
        grp_hit = False
        for rank, src in enumerate(top_sources, start=1):
            if any(alt == src or alt in src for alt in grp):
                grp_hit = True
                if first_hit_rank is None or rank < first_hit_rank:
                    first_hit_rank = rank
                break
        if grp_hit:
            matched_groups += 1

    recall = matched_groups / max(len(gold_groups), 1)
    mrr = (1.0 / first_hit_rank) if first_hit_rank is not None else 0.0
    all_hit = matched_groups == len(gold_groups)
    return recall, mrr, all_hit


def _evaluate_answer(answer: str, expected_groups: List[List[str]], forbidden: List[str]) -> Tuple[bool, float, List[str]]:
    ans_lower = (answer or "").lower()
    reasons: List[str] = []

    if not ans_lower or "could not find relevant documents" in ans_lower or "does not contain" in ans_lower or "do not know" in ans_lower:
        if expected_groups:
            reasons.append("fallback_not_found")

    matched_groups = 0
    for grp in expected_groups:
        if any(alt.lower() in ans_lower for alt in grp):
            matched_groups += 1
        else:
            reasons.append(f"missing:{'|'.join(grp)}")

    for forb in forbidden:
        if forb and forb.lower() in ans_lower:
            reasons.append(f"forbidden:{forb}")

    completeness = (matched_groups / len(expected_groups)) if expected_groups else 1.0
    return len(reasons) == 0, completeness, reasons


def run_eval(
    dataset_path: Path,
    with_llm: bool = False,
    top_k: int = 5,
    rerank: bool = False,
    tag: str = "eval",
    output_trace_path: Optional[Path] = None,
    limit: Optional[int] = None,
    bucket_filter: Optional[str] = None,
    resume: bool = False,
    query_timeout: float = 60.0,
) -> Dict[str, Any]:
    with dataset_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if bucket_filter:
        rows = [r for r in rows if r.get("bucket") == bucket_filter]
    if limit is not None and limit > 0:
        rows = rows[:limit]

    trace_path = output_trace_path or (Path(__file__).resolve().parent / f"{tag}_trace.jsonl")
    traces: List[Dict[str, Any]] = []
    done_ids: set[str] = set()
    if resume and trace_path.exists():
        with trace_path.open("r", encoding="utf-8") as tf:
            for line in tf:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    traces.append(item)
                    if item.get("id"):
                        done_ids.add(item["id"])
                except json.JSONDecodeError:
                    continue

    orch = Orchestrator()
    # Warm up embedder once before timing per-query latencies
    rag_service._get_query_embedder()

    bucket_stats: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: defaultdict(list)
    )
    all_latencies: List[float] = []

    def _accumulate_stats(tr: Dict[str, Any]) -> None:
        b = tr["bucket"]
        all_latencies.append(tr["latency_ms"])
        bucket_stats[b]["recall@5"].append(tr["recall@5"])
        bucket_stats[b]["mrr@5"].append(tr["mrr@5"])
        bucket_stats[b]["all_gold@5"].append(1.0 if tr["all_gold@5"] else 0.0)
        bucket_stats[b]["hops"].append(float(tr.get("hops_used", 1)))
        bucket_stats[b]["llm_calls"].append(float(tr.get("llm_calls", 0)))
        if tr.get("tool_correct") is not None:
            bucket_stats[b]["tool_correct"].append(1.0 if tr["tool_correct"] else 0.0)
        if with_llm:
            bucket_stats[b]["grounded"].append(1.0 if tr["answer_grounded"] else 0.0)
            bucket_stats[b]["completeness"].append(float(tr.get("completeness", 0.0)))
            bucket_stats[b]["words"].append(float(tr.get("answer_words", 0)))

    for prev_tr in traces:
        _accumulate_stats(prev_tr)

    file_mode = "a" if (resume and trace_path.exists()) else "w"
    tf_out = trace_path.open(file_mode, encoding="utf-8")

    try:
        for row in rows:
            qid = row["id"]
            if qid in done_ids:
                continue
            bucket = row["bucket"]
            query = row["query"]
            history = json.loads(row.get("history_json") or "[]")
            gold_groups = _parse_gold_groups(row.get("gold_docs", ""))
            expected_groups = _parse_fact_groups(row.get("expected_facts", ""))
            forbidden = [x.strip() for x in (row.get("forbidden_facts") or row.get("forbidden_claims") or "").split("|") if x.strip()]
            expected_tools = [x.strip() for x in (row.get("expected_tools") or "").split(";") if x.strip()]

            t0 = time.perf_counter()

            # Check routing & rewrite
            eval_decision = orch.evaluate(query) if hasattr(orch, "evaluate") else {"selected_agent": "rag", "matrix": []}
            selected_agent_id = eval_decision["selected_agent"]

            rewritten = _rewrite_query(query, history)

            # Log granular retrieval diagnostics (dense, BM25, fused)
            dense_hits = rag_service._dense_documents(rewritten, candidate_count=max(rag_service.RETRIEVAL_CANDIDATES, top_k * 8), collection_name=rag_service.CHROMA_COLLECTION_NAME)
            lexical_hits = rag_service._lexical_documents(rewritten, collection_name=rag_service.CHROMA_COLLECTION_NAME)
            fused_hits = rag_service._fuse_candidates(dense_hits, lexical_hits)

            # Execute the actual agent gather/prepare stage (pass history via mocked memory if provided)
            selected_agent = orch.resolve_agent(query)
            from unittest.mock import patch

            with patch("app.memory.redis_store.RedisMemoryManager.get_history", return_value=history):
                if selected_agent_id in ("rag", "sbg_events"):
                    from app.agents.rag_agent import retrieve_node

                    state_out = retrieve_node({
                        "query": query,
                        "top_k": top_k,
                        "rerank": rerank,
                        "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                        "chat_history": history,
                    })
                else:
                    state_out = selected_agent._gather_node({
                        "query": query,
                        "top_k": top_k,
                        "rerank": rerank,
                        "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                        "chat_history": history,
                    })

            final_docs = state_out.get("retrieved_documents") or []
            final_context = state_out.get("context") or ""
            effective_rewritten = state_out.get("rewritten_query") or rewritten
            prompt_text = rag_service.USER_PROMPT_TEMPLATE.format(query=query, context=final_context)
            prompt_token_est = len(prompt_text) // 4
            tools_called = list(state_out.get("tools_called") or [])
            hops_used = int(state_out.get("hops_used") or 1)
            llm_calls = int(state_out.get("llm_calls") or 0)

            final_answer = ""
            if with_llm:
                try:
                    final_answer = rag_service._generate_answer(
                        query=query,
                        context=final_context,
                        chat_history=history,
                    )
                    llm_calls += 1
                except Exception as exc:
                    final_answer = f"[LLM_ERROR: {exc}]"

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            eval_k = max(top_k, len(final_docs))
            recall5, mrr5, all_hit5 = _evaluate_retrieval(final_docs, gold_groups, k=eval_k)
            if with_llm:
                ans_ok, completeness, ans_reasons = _evaluate_answer(final_answer, expected_groups, forbidden)
            else:
                ans_ok, completeness, ans_reasons = (False, 0.0, ["skipped_llm"])

            tool_correct: Optional[bool] = None
            if expected_tools:
                called_set = {t.lower() for t in tools_called}
                tool_correct = all(et.lower() in called_set for et in expected_tools)

            trace = {
                "id": qid,
                "bucket": bucket,
                "raw_query": query,
                "rewritten_query": effective_rewritten,
                "embedding_input": effective_rewritten,
                "selected_agent": selected_agent_id,
                "metadata_filter_applied": None,
                "top_dense_hits": [
                    {
                        "id": d.get("id"),
                        "distance": round(float(d["distance"]), 4) if d.get("distance") is not None else None,
                        "source_path": _doc_source_path(d),
                        "domain": _doc_source_path(d).split("/")[0],
                    }
                    for d in dense_hits[:5]
                ],
                "top_bm25_hits": [
                    {
                        "id": d.get("id"),
                        "source_path": _doc_source_path(d),
                    }
                    for d in lexical_hits[:5]
                ],
                "top_fused_hits": [
                    {
                        "id": d.get("id"),
                        "source_path": _doc_source_path(d),
                    }
                    for d in fused_hits[:top_k]
                ],
                "final_chunks": [
                    {
                        "id": d.get("id"),
                        "source_path": _doc_source_path(d),
                        "chars": len(d.get("text") or ""),
                    }
                    for d in final_docs
                ],
                "prompt_token_est": prompt_token_est,
                "recall@5": round(recall5, 4),
                "mrr@5": round(mrr5, 4),
                "all_gold@5": all_hit5,
                "final_answer": final_answer,
                "answer_grounded": ans_ok,
                "completeness": round(completeness, 4),
                "answer_words": len(final_answer.split()) if final_answer else 0,
                "answer_issues": ans_reasons,
                "hops_used": hops_used,
                "tools_called": tools_called,
                "tool_correct": tool_correct,
                "llm_calls": llm_calls,
                "latency_ms": round(elapsed_ms, 1),
            }
            traces.append(trace)
            _accumulate_stats(trace)
            tf_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
            tf_out.flush()
    finally:
        tf_out.close()

    # Compute summary metrics
    sorted_lat = sorted(all_latencies)
    p50 = statistics.median(sorted_lat) if sorted_lat else 0.0
    p95 = sorted_lat[min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))] if sorted_lat else 0.0

    summary: Dict[str, Any] = {
        "tag": tag,
        "total_queries": len(traces),
        "with_llm": with_llm,
        "top_k": top_k,
        "rerank": rerank,
        "latency_p50_ms": round(p50, 1),
        "latency_p95_ms": round(p95, 1),
        "buckets": {},
        "overall": {},
    }

    for b, metrics in bucket_stats.items():
        b_sorted = sorted(all_latencies[i] for i, tr in enumerate(traces) if tr["bucket"] == b) if traces else []
        b_p50 = statistics.median(b_sorted) if b_sorted else 0.0
        b_p95 = b_sorted[min(len(b_sorted) - 1, int(len(b_sorted) * 0.95))] if b_sorted else 0.0
        summary["buckets"][b] = {
            "count": len(metrics["recall@5"]),
            "recall@5": round(statistics.mean(metrics["recall@5"]), 4),
            "mrr@5": round(statistics.mean(metrics["mrr@5"]), 4),
            "all_gold@5": round(statistics.mean(metrics["all_gold@5"]), 4),
            "completeness": round(statistics.mean(metrics["completeness"]), 4) if with_llm else None,
            "grounded_rate": round(statistics.mean(metrics["grounded"]), 4) if with_llm else None,
            "avg_words": round(statistics.mean(metrics["words"]), 1) if with_llm else None,
            "avg_hops": round(statistics.mean(metrics["hops"]), 2),
            "avg_llm_calls": round(statistics.mean(metrics["llm_calls"]), 2),
            "tool_correct_rate": round(statistics.mean(metrics["tool_correct"]), 4) if metrics["tool_correct"] else None,
            "p50_ms": round(b_p50, 1),
            "p95_ms": round(b_p95, 1),
        }

    all_rec = [t["recall@5"] for t in traces]
    all_mrr = [t["mrr@5"] for t in traces]
    all_gold = [1.0 if t["all_gold@5"] else 0.0 for t in traces]
    tool_vals = [1.0 if t["tool_correct"] else 0.0 for t in traces if t.get("tool_correct") is not None]
    summary["overall"] = {
        "recall@5": round(statistics.mean(all_rec), 4) if all_rec else 0.0,
        "mrr@5": round(statistics.mean(all_mrr), 4) if all_mrr else 0.0,
        "all_gold@5": round(statistics.mean(all_gold), 4) if all_gold else 0.0,
        "completeness": round(statistics.mean([t.get("completeness", 0.0) for t in traces]), 4) if with_llm and traces else None,
        "grounded_rate": round(statistics.mean([1.0 if t["answer_grounded"] else 0.0 for t in traces]), 4) if with_llm and traces else None,
        "avg_words": round(statistics.mean([t.get("answer_words", 0) for t in traces]), 1) if with_llm and traces else None,
        "avg_hops": round(statistics.mean([t.get("hops_used", 1) for t in traces]), 2) if traces else 0.0,
        "avg_llm_calls": round(statistics.mean([t.get("llm_calls", 0) for t in traces]), 2) if traces else 0.0,
        "tool_correct_rate": round(statistics.mean(tool_vals), 4) if tool_vals else None,
    }
    return summary


def run_hypothesis_diagnostics(dataset_path: Path) -> None:
    """Test H1-H10 empirically against the codebase and ChromaDB."""
    print("\n=== PHASE 1 HYPOTHESIS DIAGNOSTICS (H1-H10) ===")
    col = get_chroma_client(rag_service._get_default_chroma_path()).get_collection(rag_service.CHROMA_COLLECTION_NAME)
    sample = col.get(limit=3, include=["documents", "metadatas", "embeddings"])
    emb_dim = len(sample["embeddings"][0]) if sample.get("embeddings") is not None and len(sample["embeddings"]) > 0 else 0
    print(f"[H1] Collection metadata={col.metadata!r} (None -> Chroma default squared L2), total={col.count()}, emb_dim={emb_dim}")
    print(f"[H1] Index chunk text sample: {sample['documents'][0][:120]!r} | Meta keys={list(sample['metadatas'][0].keys())}")

    # H2: Long/compound query vs split sub-queries
    compound_q = "who is dean ap and give the name of that person also give the name of the director"
    c_dense = rag_service._dense_documents(compound_q, 40, rag_service.CHROMA_COLLECTION_NAME)
    c_lex = rag_service._lexical_documents(compound_q, rag_service.CHROMA_COLLECTION_NAME)
    c_fused = rag_service._fuse_candidates(c_dense, c_lex)[:5]
    print(f"[H2] Compound query top-5 fused sources: {[_doc_source_path(d) for d in c_fused]}")

    sub1 = "who is dean ap"
    sub2 = "who is the director of the college"
    for sq in (sub1, sub2):
        sd = rag_service._dense_documents(sq, 40, rag_service.CHROMA_COLLECTION_NAME)
        sl = rag_service._lexical_documents(sq, rag_service.CHROMA_COLLECTION_NAME)
        sf = rag_service._fuse_candidates(sd, sl)[:5]
        print(f"[H2] Sub-query {sq!r} top-5 fused sources: {[_doc_source_path(d) for d in sf]}")

    # H7: Inspect Dean AP & Pritesh Panchal chunks
    print("[H7] Chunks mentioning 'Dean (AP)' or 'Pritesh Panchal' in top-5 for 'give the name of dean ap':")
    ap_d = rag_service._dense_documents("give the name of dean ap", 40, rag_service.CHROMA_COLLECTION_NAME)
    ap_l = rag_service._lexical_documents("give the name of dean ap", rag_service.CHROMA_COLLECTION_NAME)
    ap_f = rag_service._fuse_candidates(ap_d, ap_l)[:8]
    for rank, d in enumerate(ap_f, start=1):
        txt = (d.get("text") or "").replace("\n", " ")[:140]
        print(f"   #{rank} {d.get('id')} -> {txt!r}")

    # H9: Check query rewriting on Q25-Q32
    with dataset_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["bucket"] == "followup_coreference":
                hist = json.loads(row["history_json"])
                rw = _rewrite_query(row["query"], hist)
                print(f"[H9] {row['id']} raw={row['query']!r} -> rewritten={rw!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description="UniAsist RAG Audit & Evaluation Harness")
    parser.add_argument("--dataset", type=Path, default=Path(__file__).resolve().parent / "dataset.csv")
    parser.add_argument("--with-llm", action="store_true", help="Also run live vLLM generation and groundedness checks")
    parser.add_argument("--retrieval-only", action="store_true", help="Skip LLM generation (default)")
    parser.add_argument("--diagnose", action="store_true", help="Run H1-H10 empirical diagnostics")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--bucket", type=str, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--tag", type=str, default="eval")
    args = parser.parse_args()

    if args.diagnose:
        run_hypothesis_diagnostics(args.dataset)

    with_llm = bool(args.with_llm and not args.retrieval_only)
    summary = run_eval(
        dataset_path=args.dataset,
        with_llm=with_llm,
        top_k=args.top_k,
        rerank=args.rerank,
        tag=args.tag,
        limit=args.limit,
        bucket_filter=args.bucket,
        resume=args.resume,
        query_timeout=args.timeout,
    )
    print("\n=== EVAL SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
