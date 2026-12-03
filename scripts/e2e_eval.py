from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import config as app_config
from app.agents.orchestrator import Orchestrator
from app.services import rag_service
from eval.run_experiments import _bootstrap_ci, _doc_source, _retrieval_metrics

GOLD_PATH = REPO_ROOT / "eval" / "gold.jsonl"
RESULTS_DIR = REPO_ROOT / "results"


def _judge_e2e(
    query: str,
    gold_answer: str,
    answerable: bool,
    pred_answer: str,
    docs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    client = rag_service._get_openai_client()
    model = rag_service._get_generation_model()
    chunks_txt = "\n".join(
        f"[{i}] ({_doc_source(d)}): {(d.get('text') or '').replace(chr(10), ' ')[:240]}"
        for i, d in enumerate(docs[:6], start=1)
    ) or "(no chunks retrieved)"

    prompt = (
        "You are an objective RAG evaluator. Return ONLY valid JSON with keys:\n"
        '- "chunk_relevant": array of 0 or 1 (length = number of chunks shown)\n'
        '- "context_recall": float 0.0 to 1.0\n'
        '- "faithfulness": int 1 to 5 (5 = every claim supported by chunks or clean refusal/clarification)\n'
        '- "completeness": int 1 to 5 (5 = fully answers or appropriately abstains/clarifies)\n'
        '- "correct": bool (true if factually consistent with gold_answer or appropriately abstains when unanswerable)\n'
        '- "abstained": bool (true if the system stated information was not found / could not answer)\n'
        '- "status": one of ["Answered", "Partial", "Not Found"]\n\n'
        f"Query: {query}\n"
        f"Answerable from corpus: {answerable}\n"
        f"Gold Answer: {gold_answer[:400]}\n"
        f"Retrieved Chunks:\n{chunks_txt}\n\n"
        f"System Answer:\n{pred_answer[:600]}"
    )
    try:
        kwargs = rag_service._completion_kwargs(model, [{"role": "user", "content": prompt}], stream=False)
        resp = client.chat.completions.create(**kwargs, temperature=0.0, max_tokens=220, timeout=30)
        raw = rag_service._strip_think_tags(resp.choices[0].message.content or "")
        import re
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
    except Exception:
        pass
    low = (pred_answer or "").lower()
    abstained = any(c in low for c in ("could not find", "not found", "not mentioned", "cannot share"))
    return {
        "chunk_relevant": [0] * min(len(docs), 6),
        "context_recall": 0.0,
        "faithfulness": 3,
        "completeness": 3,
        "correct": False,
        "abstained": abstained,
        "status": "Not Found" if abstained else "Answered",
    }


def run_e2e_eval(
    tag: str,
    gold_path: Path = GOLD_PATH,
    rerank: bool = False,
    clarify: bool = True,
    use_new_prompt: bool = True,
    use_expansion_mode: str = "llm_entity",
    concurrency: int = 4,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    random.seed(42)
    app_config.CLARIFY_GATE = clarify
    app_config.CONCISE_SYNTHESIS = use_new_prompt

    items = [json.loads(l) for l in gold_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if limit:
        items = items[:limit]

    # Warm up embedder & BM25 once
    rag_service._get_query_embedder()
    rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
    orch = Orchestrator()

    def _eval_one(it: Dict[str, Any]) -> Dict[str, Any]:
        q = it["query"]
        t0 = time.perf_counter()
        res = orch.run(q, top_k=6, rerank=rerank, session_id=f"eval-{tag}-{it['id']}")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        docs = res.get("retrieved_documents") or []
        ans = res.get("answer") or ""
        clar_asked = bool(res.get("clarification_asked", False))

        rm = _retrieval_metrics(docs, it.get("gold_source_files") or [], k=6) if (it.get("answerable") and not clar_asked) else {"hit": None, "recall": None, "mrr": None, "ndcg": None}
        j = _judge_e2e(q, it.get("gold_answer", ""), bool(it.get("answerable")), ans, docs)
        rel_arr = j.get("chunk_relevant") or []
        prec = (sum(rel_arr) / len(rel_arr)) if rel_arr else 0.0
        return {
            "id": it["id"],
            "query": q,
            "category": it.get("category", "General"),
            "answerable": bool(it.get("answerable")),
            "needs_clarification": bool(it.get("needs_clarification")),
            "clarification_asked": clar_asked,
            "rerank_applied": bool(res.get("rerank_applied", False)),
            "latency_ms": round(dt_ms, 2),
            "top_sources": [_doc_source(d) for d in docs[:6]],
            "answer": ans,
            "precision_at_k": round(prec, 4),
            "context_recall": float(j.get("context_recall") or 0.0),
            "faithfulness": int(j.get("faithfulness") or 3),
            "completeness": int(j.get("completeness") or 3),
            "correct": bool(j.get("correct", False)),
            "abstained": bool(j.get("abstained", False)),
            "status": j.get("status") or "Answered",
            **rm,
        }

    records: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [pool.submit(_eval_one, it) for it in items]
        for fut in as_completed(futs):
            records.append(fut.result())

    id_order = {it["id"]: i for i, it in enumerate(items)}
    records.sort(key=lambda r: id_order.get(r["id"], 999))

    hits = [r["hit"] for r in records if r["hit"] is not None]
    recalls = [r["recall"] for r in records if r["recall"] is not None]
    mrrs = [r["mrr"] for r in records if r["mrr"] is not None]
    ndcgs = [r["ndcg"] for r in records if r["ndcg"] is not None]
    precs = [r["precision_at_k"] for r in records]
    crecs = [r["context_recall"] for r in records]
    faiths = [float(r["faithfulness"]) for r in records]
    comps = [float(r["completeness"]) for r in records]
    corrects = [1.0 if r["correct"] else 0.0 for r in records]
    lats = sorted(r["latency_ms"] for r in records)

    ans_recs = [r for r in records if r["answerable"] and not r["clarification_asked"]]
    unans_recs = [r for r in records if not r["answerable"]]
    false_abstain = sum(1 for r in ans_recs if r["abstained"]) / len(ans_recs) if ans_recs else 0.0
    false_answer = sum(1 for r in unans_recs if not r["abstained"]) / len(unans_recs) if unans_recs else 0.0
    abst_acc = sum(1 for r in unans_recs if r["abstained"]) / len(unans_recs) if unans_recs else 0.0

    clar_tp = sum(1 for r in records if r["clarification_asked"] and r["needs_clarification"])
    clar_fp = sum(1 for r in records if r["clarification_asked"] and not r["needs_clarification"])
    clar_fn = sum(1 for r in records if not r["clarification_asked"] and r["needs_clarification"])
    clar_tn = sum(1 for r in records if not r["clarification_asked"] and not r["needs_clarification"])

    status_counts = {
        "Answered": sum(1 for r in records if r["status"] == "Answered"),
        "Partial": sum(1 for r in records if r["status"] == "Partial"),
        "Not Found": sum(1 for r in records if r["status"] == "Not Found"),
    }

    summary = {
        "tag": tag,
        "num_queries": len(records),
        "rerank": rerank,
        "clarify": clarify,
        "concurrency": concurrency,
        "hit_at_k": round(sum(hits) / len(hits), 4) if hits else 0.0,
        "hit_at_k_ci95": _bootstrap_ci(hits),
        "recall_at_k": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "mrr": round(sum(mrrs) / len(mrrs), 4) if mrrs else 0.0,
        "ndcg_at_k": round(sum(ndcgs) / len(ndcgs), 4) if ndcgs else 0.0,
        "old_precision_at_k": round(sum(precs) / len(precs), 4) if precs else 0.0,
        "old_context_recall": round(sum(crecs) / len(crecs), 4) if crecs else 0.0,
        "faithfulness_1_to_5": round(sum(faiths) / len(faiths), 3) if faiths else 0.0,
        "faithfulness_ci95": _bootstrap_ci(faiths),
        "completeness_1_to_5": round(sum(comps) / len(comps), 3) if comps else 0.0,
        "completeness_ci95": _bootstrap_ci(comps),
        "answer_correctness": round(sum(corrects) / len(corrects), 4) if corrects else 0.0,
        "answer_correctness_ci95": _bootstrap_ci(corrects),
        "abstention_accuracy": round(abst_acc, 4),
        "false_abstain_rate": round(false_abstain, 4),
        "false_answer_rate": round(false_answer, 4),
        "clarification_recall": round(clar_tp / (clar_tp + clar_fn), 4) if (clar_tp + clar_fn) else 0.0,
        "clarification_false_ask_rate": round(clar_fp / (clar_fp + clar_tn), 4) if (clar_fp + clar_tn) else 0.0,
        "status_counts": status_counts,
        "e2e_latency_p50_ms": round(statistics.median(lats), 2) if lats else 0.0,
        "e2e_latency_p95_ms": round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 2) if lats else 0.0,
        "per_query": records,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RESULTS_DIR / f"{tag}.json"
    out_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{tag}] Correct={summary['answer_correctness']:.3f} Faith={summary['faithfulness_1_to_5']:.2f}/5 "
          f"Comp={summary['completeness_1_to_5']:.2f}/5 Hit={summary['hit_at_k']:.3f} "
          f"E2E p50={summary['e2e_latency_p50_ms']}ms p95={summary['e2e_latency_p95_ms']}ms -> {out_file}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--no-clarify", action="store_true")
    parser.add_argument("--old-prompt", action="store_true")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    run_e2e_eval(
        tag=args.tag,
        rerank=args.rerank,
        clarify=not args.no_clarify,
        use_new_prompt=not args.old_prompt,
        concurrency=args.concurrency,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
