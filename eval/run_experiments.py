from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import config as app_config
from app.agents.query_understanding import expand_domain_acronyms
from app.services import rag_service
from app.services.clarifier import check_clarification_needed

CONFIG_PATH = REPO_ROOT / "configs" / "experiments.yaml"
RESULTS_DIR = REPO_ROOT / "results"


def _bootstrap_ci(values: List[float], seed: int = 42, n_boot: int = 1000) -> Tuple[float, float]:
    if not values:
        return 0.0, 0.0
    if len(values) == 1:
        return round(values[0], 4), round(values[0], 4)
    rng = random.Random(seed)
    means: List[float] = []
    n = len(values)
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot)]
    return round(lo, 4), round(hi, 4)


def _doc_source(doc: Dict[str, Any]) -> str:
    meta = doc.get("metadata") or {}
    sp = meta.get("source_path") or meta.get("source_file") or doc.get("id") or ""
    sp = str(sp).replace("\\", "/")
    if "_" in sp and sp.rsplit("_", 1)[1].isdigit():
        sp = sp.rsplit("_", 1)[0]
    return sp


def _retrieval_metrics(docs: List[Dict[str, Any]], gold_files: List[str], k: int) -> Dict[str, float]:
    if not gold_files:
        return {"hit": 1.0, "recall": 1.0, "mrr": 1.0, "ndcg": 1.0}
    top = [_doc_source(d) for d in docs[:k]]
    gold_set = set(gold_files)

    hits = 0
    matched_gold = set()
    first_rank: Optional[int] = None
    dcg = 0.0
    for rank, src in enumerate(top, start=1):
        is_rel = any(g == src or g in src or src.endswith(g) for g in gold_set)
        if is_rel:
            hits += 1
            for g in gold_set:
                if g == src or g in src or src.endswith(g):
                    matched_gold.add(g)
            if first_rank is None:
                first_rank = rank
            dcg += 1.0 / math.log2(rank + 1)

    ideal_hits = min(len(gold_set), k)
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, ideal_hits + 1)) if ideal_hits > 0 else 1.0
    return {
        "hit": 1.0 if hits > 0 else 0.0,
        "recall": len(matched_gold) / len(gold_set),
        "mrr": (1.0 / first_rank) if first_rank is not None else 0.0,
        "ndcg": dcg / idcg if idcg > 0 else 0.0,
    }


def _run_single_retrieval(query: str, cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], bool]:
    mode = cfg.get("mode", "hybrid")
    top_k = int(cfg.get("top_k", 6))
    rerank = bool(cfg.get("rerank", False))
    pool_size = int(cfg.get("pool_size", 30))

    app_config.RRF_K = int(cfg.get("rrf_k", 60))
    app_config.USE_METADATA_FILTERS = bool(cfg.get("use_metadata_filters", True))
    app_config.USE_RETRIEVAL_CACHE = bool(cfg.get("use_cache", False))

    q_exp = expand_domain_acronyms(query)
    if mode == "dense":
        docs = rag_service._dense_documents(q_exp, max(top_k, 50), rag_service.CHROMA_COLLECTION_NAME)
        return docs[:top_k], False
    if mode == "bm25":
        docs = rag_service._lexical_documents(q_exp, rag_service.CHROMA_COLLECTION_NAME)
        return docs[:top_k], False

    rag_service.RERANK_POOL_SIZE = pool_size
    st = rag_service._prepare_state(
        query=q_exp,
        top_k=top_k,
        rerank=rerank,
        collection_name=rag_service.CHROMA_COLLECTION_NAME,
    )
    return st.get("retrieved_documents") or [], bool(st.get("rerank_applied", False))


def run_experiment(exp_id: str, cfg: Dict[str, Any], gold_items: List[Dict[str, Any]], limit: Optional[int] = None) -> Dict[str, Any]:
    random.seed(42)
    items = gold_items[:limit] if limit else gold_items

    # Warm up embedder & BM25 once before timing
    try:
        rag_service._get_query_embedder()
        rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
        if cfg.get("rerank"):
            rag_service._get_reranker()
    except Exception:
        pass

    k = int(cfg.get("top_k", 6))
    hits, recalls, mrrs, ndcgs, latencies = [], [], [], [], []
    clar_tp = clar_fp = clar_fn = clar_tn = 0
    rerank_true_count = 0
    per_query = []

    for it in items:
        q = it["query"]
        t0 = time.perf_counter()

        clar_asked = False
        if cfg.get("clarify_gate", False):
            clar = check_clarification_needed(q, chat_history=[], enabled=True)
            if clar is not None:
                clar_asked = True

        if clar_asked:
            docs, reranked = [], False
        else:
            docs, reranked = _run_single_retrieval(q, cfg)

        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(dt_ms)
        if reranked:
            rerank_true_count += 1

        needs_clar = bool(it.get("needs_clarification"))
        if clar_asked and needs_clar:
            clar_tp += 1
        elif clar_asked and not needs_clar:
            clar_fp += 1
        elif not clar_asked and needs_clar:
            clar_fn += 1
        else:
            clar_tn += 1

        if it.get("answerable") and not clar_asked:
            rm = _retrieval_metrics(docs, it.get("gold_source_files") or [], k=k)
            hits.append(rm["hit"])
            recalls.append(rm["recall"])
            mrrs.append(rm["mrr"])
            ndcgs.append(rm["ndcg"])
        else:
            rm = {"hit": None, "recall": None, "mrr": None, "ndcg": None}

        per_query.append({
            "id": it["id"],
            "category": it["category"],
            "clarification_asked": clar_asked,
            "latency_ms": round(dt_ms, 2),
            "rerank_applied": reranked,
            "top_sources": [_doc_source(d) for d in docs[:k]],
            **rm,
        })

    lat_sorted = sorted(latencies)
    p50 = statistics.median(lat_sorted) if lat_sorted else 0.0
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))] if lat_sorted else 0.0

    clar_prec = clar_tp / (clar_tp + clar_fp) if (clar_tp + clar_fp) > 0 else 0.0
    clar_rec = clar_tp / (clar_tp + clar_fn) if (clar_tp + clar_fn) > 0 else 0.0
    false_ask = clar_fp / (clar_fp + clar_tn) if (clar_fp + clar_tn) > 0 else 0.0

    summary = {
        "experiment_id": exp_id,
        "description": cfg.get("description", ""),
        "num_queries": len(items),
        "num_answerable_evaluated": len(hits),
        "k": k,
        "hit_at_k": round(sum(hits) / len(hits), 4) if hits else 0.0,
        "hit_at_k_ci95": _bootstrap_ci(hits),
        "recall_at_k": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "recall_at_k_ci95": _bootstrap_ci(recalls),
        "mrr": round(sum(mrrs) / len(mrrs), 4) if mrrs else 0.0,
        "mrr_ci95": _bootstrap_ci(mrrs),
        "ndcg_at_k": round(sum(ndcgs) / len(ndcgs), 4) if ndcgs else 0.0,
        "ndcg_at_k_ci95": _bootstrap_ci(ndcgs),
        "clarification_ask_rate": round((clar_tp + clar_fp) / len(items), 4) if items else 0.0,
        "clarification_precision": round(clar_prec, 4),
        "clarification_recall": round(clar_rec, 4),
        "clarification_false_ask_rate": round(false_ask, 4),
        "rerank_applied_count": rerank_true_count,
        "latency_p50_ms": round(p50, 2),
        "latency_p95_ms": round(p95, 2),
        "config": cfg,
        "per_query": per_query,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RESULTS_DIR / f"{exp_id}.json"
    out_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{exp_id}] Hit@{k}={summary['hit_at_k']:.3f} Recall@{k}={summary['recall_at_k']:.3f} "
          f"MRR={summary['mrr']:.3f} nDCG@{k}={summary['ndcg_at_k']:.3f} "
          f"p50={summary['latency_p50_ms']}ms p95={summary['latency_p95_ms']}ms -> {out_file}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", nargs="+", required=True, help="Experiment IDs from configs/experiments.yaml (or ALL)")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    cfg_all = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    exps = cfg_all["experiments"]
    gold_path = REPO_ROOT / cfg_all["gold_set"]
    gold_items = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    targets = list(exps.keys()) if args.exp == ["ALL"] else args.exp
    for exp_id in targets:
        if exp_id not in exps:
            raise ValueError(f"Unknown experiment: {exp_id}")
        run_experiment(exp_id, exps[exp_id], gold_items, limit=args.limit)


if __name__ == "__main__":
    main()
