"""Run all 138 baseline queries from eval/eval_with_rerank_answers.md on the new architecture and compare side-by-side."""
from __future__ import annotations

import json
import random
import re
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import config as app_config
from app.agents.orchestrator import Orchestrator
from app.services import rag_service
from eval.run_experiments import _bootstrap_ci, _doc_source
from scripts.e2e_eval import _judge_e2e

OLD_ANS_PATH = REPO_ROOT / "eval" / "eval_with_rerank_answers.md"
RESULTS_DIR = REPO_ROOT / "results"


def parse_138_queries() -> List[Dict[str, Any]]:
    txt = OLD_ANS_PATH.read_text(encoding="utf-8")
    blocks = re.split(r"\n(?=#{1,4}\s+Q\d+\b)", txt)
    items: List[Dict[str, Any]] = []
    for b in blocks:
        m = re.match(r"^#{1,4}\s+(Q\d+):\s*(.+)", b)
        if not m:
            continue
        qid = m.group(1)
        query = m.group(2).strip()
        lat_m = re.search(r"\*\*Latency\*\*\s*\|\s*`([^`]+)`", b)
        lat_ms = float(lat_m.group(1).replace("ms", "").strip()) if lat_m else 0.0
        src_m = re.search(r"\*\*Top Sources\*\*\s*\|\s*([^\n]+)", b)
        old_sources = src_m.group(1).strip().rstrip("|").strip() if src_m else ""
        old_ans = b.split("**Answer:**", 1)[1].split("\n---", 1)[0].strip() if "**Answer:**" in b else ""
        items.append({
            "id": qid,
            "query": query,
            "old_latency_ms": lat_ms,
            "old_sources": old_sources,
            "old_answer": old_ans,
        })
    return items


def main() -> None:
    random.seed(42)
    app_config.CLARIFY_GATE = True
    app_config.CONCISE_SYNTHESIS = True
    items = parse_138_queries()
    print(f"Parsed {len(items)} queries from {OLD_ANS_PATH.name}", flush=True)

    rag_service._get_query_embedder()
    rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
    orch = Orchestrator()

    def _run_one(item: Dict[str, Any]) -> Dict[str, Any]:
        qid = item["id"]
        query = item["query"]
        t0 = time.perf_counter()
        res = orch.run(query, top_k=6, rerank=False, session_id=f"cmp138_{qid}")
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        ans = res.get("answer", "")
        docs = res.get("retrieved_documents", []) or []
        srcs = [_doc_source(d) for d in docs]
        j = _judge_e2e(query, item["old_answer"][:400], True, ans, docs)
        chunk_rel = j.get("chunk_relevant") or []
        prec = (sum(1 for x in chunk_rel if x) / len(chunk_rel)) if chunk_rel else 0.0
        return {
            **item,
            "new_answer": ans,
            "new_sources": srcs,
            "new_latency_ms": elapsed_ms,
            "new_precision_at_k": round(prec, 4),
            "new_context_recall": float(j.get("context_recall", 0.0)),
            "new_faithfulness": int(j.get("faithfulness", 3)),
            "new_completeness": int(j.get("completeness", 3)),
            "new_correct": bool(j.get("correct", False)),
            "new_status": j.get("status", "Answered"),
            "clarified": bool(res.get("clarification_asked", False)),
        }

    rows: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(_run_one, it): it["id"] for it in items}
        for i, fut in enumerate(as_completed(futs), start=1):
            rows.append(fut.result())
            if i % 20 == 0:
                print(f"138-eval progress: {i}/{len(items)}", flush=True)

    rows.sort(key=lambda r: int(r["id"][1:]))
    lats = [r["new_latency_ms"] for r in rows]
    lats_sorted = sorted(lats)
    p50 = round(statistics.median(lats_sorted), 2)
    p95 = round(lats_sorted[min(len(lats_sorted) - 1, int(0.95 * len(lats_sorted)))], 2)

    precs = [r["new_precision_at_k"] for r in rows]
    recs = [r["new_context_recall"] for r in rows]
    faiths = [float(r["new_faithfulness"]) for r in rows]
    comps = [float(r["new_completeness"]) for r in rows]
    corrs = [1.0 if r["new_correct"] else 0.0 for r in rows]
    statuses = {"Answered": 0, "Partial": 0, "Not Found": 0}
    for r in rows:
        st = r["new_status"] if r["new_status"] in statuses else "Answered"
        statuses[st] += 1

    summary = {
        "num_queries": len(rows),
        "rerank": False,
        "clarify": True,
        "baseline_138": {
            "precision_at_k": 0.3528,
            "context_recall": 0.3895,
            "faithfulness_1_to_5": 3.44,
            "completeness_1_to_5": 3.12,
            "p50_ms": 10586.5,
            "p95_ms": 21823.7,
            "status_counts": {"Answered": 114, "Partial": 23, "Not Found": 1},
        },
        "new_138": {
            "precision_at_k": round(sum(precs) / len(precs), 4),
            "context_recall": round(sum(recs) / len(recs), 4),
            "faithfulness_1_to_5": round(sum(faiths) / len(faiths), 3),
            "faithfulness_ci95": _bootstrap_ci(faiths),
            "completeness_1_to_5": round(sum(comps) / len(comps), 3),
            "completeness_ci95": _bootstrap_ci(comps),
            "answer_correctness": round(sum(corrs) / len(corrs), 4),
            "answer_correctness_ci95": _bootstrap_ci(corrs),
            "clarified_count": sum(1 for r in rows if r["clarified"]),
            "status_counts": statuses,
            "p50_ms": p50,
            "p95_ms": p95,
        },
        "rows": rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "e2e_138_comparison.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# 138-Query Side-by-Side Comparison (Old Baseline vs New Architecture)",
        "",
        "| Metric | Old Baseline (`eval_with_rerank.md`) | New Architecture (`rerank=False`) |",
        "| :--- | :---: | :---: |",
        f"| Queries | 138 | {len(rows)} |",
        f"| Context Precision@k | 35.28% | {summary['new_138']['precision_at_k']*100:.2f}% |",
        f"| Context Recall | 38.95% | {summary['new_138']['context_recall']*100:.2f}% |",
        f"| Faithfulness (1–5) | 3.44 / 5 | {summary['new_138']['faithfulness_1_to_5']:.2f} / 5 |",
        f"| Completeness (1–5) | 3.12 / 5 | {summary['new_138']['completeness_1_to_5']:.2f} / 5 |",
        f"| Answer Correctness | — | {summary['new_138']['answer_correctness']*100:.1f}% |",
        f"| Clarified Queries | 0 | {summary['new_138']['clarified_count']} |",
        f"| Latency p50 / p95 | 10,586.5 / 21,823.7 ms | {p50} / {p95} ms |",
        "",
        "## Per-Query Comparison",
        "",
    ]
    for r in rows:
        md.append(f"### {r['id']}: {r['query']}")
        md.append(f"- **Old ({r['old_latency_ms']} ms):** {r['old_answer'][:350].replace(chr(10), ' ')}")
        md.append(f"- **New ({r['new_latency_ms']} ms, Faith={r['new_faithfulness']}/5, Comp={r['new_completeness']}/5, Clarified={r['clarified']}):** {r['new_answer'][:350].replace(chr(10), ' ')}\n")
    (RESULTS_DIR / "e2e_138_comparison.md").write_text("\n".join(md), encoding="utf-8")
    print("DONE 138 comparison! Summary:", summary["new_138"])


if __name__ == "__main__":
    main()
