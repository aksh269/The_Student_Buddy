from __future__ import annotations

import csv
import importlib.metadata as importlib_meta
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.run_experiments import _bootstrap_ci, _retrieval_metrics, run_experiment

ANS_MD = REPO_ROOT / "eval" / "eval_with_rerank_answers.md"
GOLD_JSONL = REPO_ROOT / "eval" / "gold.jsonl"
INVENTORY_CSV = REPO_ROOT / "data_audit" / "inventory.csv"
PKG_JSON = REPO_ROOT / "frontend" / "package.json"
OUT_JSON = REPO_ROOT / "results" / "readme_numbers.json"


def _parse_old_top_sources() -> Dict[str, List[str]]:
    text = ANS_MD.read_text(encoding="utf-8")
    out: Dict[str, List[str]] = {}
    for block in text.split("\n### Q")[1:]:
        first, rest = block.split("\n", 1)
        m = re.match(r"^(\d+)(?:\s*\(`([^`]+)`\))?:", first.strip())
        if not m:
            continue
        qid = f"Q{m.group(1)}"
        header_part = rest.split("**Answer:**", 1)[0]
        sources = re.findall(r"`([^`]+\.(?:md|pdf|txt))`", header_part)
        out[qid] = list(dict.fromkeys(sources))
    return out


def _norm_src(s: str) -> str:
    return s.replace("\\", "/").strip()


def _compute_n1(gold_items: List[Dict[str, Any]], old_sources: Dict[str, List[str]]) -> Dict[str, Any]:
    hits, recalls = [], []
    per_q: Dict[str, Dict[str, Any]] = {}
    for it in gold_items:
        qid = it["id"]
        srcs = [_norm_src(s) for s in old_sources.get(qid, [])]
        gold = [_norm_src(g) for g in (it.get("gold_source_files") or [])]
        if it.get("answerable") and gold:
            matched = [g for g in gold if any(g == s or g in s or s.endswith(g) for s in srcs)]
            h = 1.0 if matched else 0.0
            rec = len(matched) / len(gold)
            hits.append(h)
            recalls.append(rec)
            per_q[qid] = {"hit": h, "recall": rec, "old_sources": srcs}
        else:
            per_q[qid] = {"hit": None, "recall": None, "old_sources": srcs}
    return {
        "n_answerable": len(hits),
        "hit_at_k": round(sum(hits) / len(hits), 4) if hits else 0.0,
        "hit_at_k_ci95": list(_bootstrap_ci(hits)),
        "recall_at_k": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "recall_at_k_ci95": list(_bootstrap_ci(recalls)),
        "per_query": per_q,
    }


def _load_existing_result(name: str) -> Dict[str, Any]:
    p = REPO_ROOT / "results" / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _compute_n2_ladder(gold_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    # Reuse existing E1, E2, E3 (k=5), E6_k5 (hybrid+dedup+filters k=5), E6_k8 (k=8)
    # Run retrieval-only k=8 for dense, bm25, hybrid_rrf_no_filters so k=8 is a true same-k ladder
    ladder_k5 = {}
    for label, exp_id in [
        ("BM25", "E2"),
        ("Dense (bge-m3)", "E1"),
        ("Hybrid RRF (K=60)", "E3"),
        ("Hybrid RRF + Dedup + Metadata", "E6_k5"),
    ]:
        r = _load_existing_result(exp_id)
        if r:
            ladder_k5[label] = {
                "exp_id": exp_id,
                "k": r["k"],
                "hit_at_k": r["hit_at_k"],
                "hit_at_k_ci95": r["hit_at_k_ci95"],
                "recall_at_k": r["recall_at_k"],
                "mrr": r["mrr"],
                "ndcg_at_k": r["ndcg_at_k"],
                "latency_p50_ms": r["latency_p50_ms"],
                "latency_p95_ms": r["latency_p95_ms"],
            }

    ladder_k8 = {}
    extra_cfgs = {
        "BM25": ("E2_k8", {"description": "BM25 k=8", "mode": "bm25", "rerank": False, "top_k": 8, "use_metadata_filters": False, "clarify_gate": False}),
        "Dense (bge-m3)": ("E1_k8", {"description": "Dense k=8", "mode": "dense", "rerank": False, "top_k": 8, "use_metadata_filters": False, "clarify_gate": False}),
        "Hybrid RRF (K=60)": ("E3_k8", {"description": "Hybrid RRF k=8", "mode": "hybrid", "rerank": False, "rrf_k": 60, "pool_size": 50, "top_k": 8, "use_metadata_filters": False, "clarify_gate": False}),
    }
    for label, (eid, cfg) in extra_cfgs.items():
        p = REPO_ROOT / "results" / f"{eid}.json"
        r = json.loads(p.read_text(encoding="utf-8")) if p.exists() else run_experiment(eid, cfg, gold_items)
        ladder_k8[label] = {
            "exp_id": eid,
            "k": r["k"],
            "hit_at_k": r["hit_at_k"],
            "hit_at_k_ci95": r["hit_at_k_ci95"],
            "recall_at_k": r["recall_at_k"],
            "mrr": r["mrr"],
            "ndcg_at_k": r["ndcg_at_k"],
            "latency_p50_ms": r["latency_p50_ms"],
            "latency_p95_ms": r["latency_p95_ms"],
        }
    r_e6 = _load_existing_result("E6_k8")
    if r_e6:
        ladder_k8["Hybrid RRF + Dedup + Metadata"] = {
            "exp_id": "E6_k8",
            "k": r_e6["k"],
            "hit_at_k": r_e6["hit_at_k"],
            "hit_at_k_ci95": r_e6["hit_at_k_ci95"],
            "recall_at_k": r_e6["recall_at_k"],
            "mrr": r_e6["mrr"],
            "ndcg_at_k": r_e6["ndcg_at_k"],
            "latency_p50_ms": r_e6["latency_p50_ms"],
            "latency_p95_ms": r_e6["latency_p95_ms"],
        }
    return {"k5": ladder_k5, "k8": ladder_k8}


def _compute_n3_buckets(gold_ids: set[str], n1: Dict[str, Any], new_res: Dict[str, Any]) -> Dict[str, Any]:
    buckets = {
        "boilerplate_polluted": ["Q44", "Q47", "Q48", "Q49", "Q51", "Q52", "Q56", "Q70", "Q76", "Q88", "Q101", "Q103", "Q115"],
        "router_misrouted": ["Q37", "Q61", "Q83", "Q86"],
        "data_present_missed": ["Q36", "Q99", "Q102", "Q117", "Q119", "Q120", "Q121", "Q124"],
        "duplicate_documents": ["Q15", "Q21", "Q64"],
    }
    new_map = {x["id"]: x for x in new_res.get("per_query", [])}
    old_map = n1.get("per_query", {})
    out = {}
    for bname, qids in buckets.items():
        valid = [q for q in qids if q in gold_ids]
        old_vals = [old_map[q]["hit"] for q in valid if old_map.get(q, {}).get("hit") is not None]
        new_vals = [new_map[q]["hit"] for q in valid if new_map.get(q, {}).get("hit") is not None]
        out[bname] = {
            "queries_in_gold": valid,
            "n_answerable": len(new_vals),
            "old_hit_at_k": round(sum(old_vals) / len(old_vals), 4) if old_vals else None,
            "new_hit_at_k": round(sum(new_vals) / len(new_vals), 4) if new_vals else None,
        }
    return out


def _compute_n4_by_category(res: Dict[str, Any]) -> Dict[str, Any]:
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in res.get("per_query", []):
        if row.get("hit") is not None:
            by_cat[row["category"]].append(row)
    out = {}
    for cat in sorted(by_cat):
        rows = by_cat[cat]
        hits = [r["hit"] for r in rows]
        recs = [r["recall"] for r in rows]
        out[cat] = {
            "n_answerable": len(rows),
            "hit_at_k": round(sum(hits) / len(hits), 4),
            "hit_at_k_ci95": list(_bootstrap_ci(hits)),
            "recall_at_k": round(sum(recs) / len(recs), 4),
        }
    return out


def _compute_n6_corpus() -> Dict[str, Any]:
    by_cat = Counter()
    chunks_by_cat = Counter()
    dups = 0
    flagged = 0
    total_chunks = 0
    total_files = 0
    with INVENTORY_CSV.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            total_files += 1
            cat = row["folder_category"]
            by_cat[cat] += 1
            ch = int(row.get("num_chunks") or 0)
            chunks_by_cat[cat] += ch
            total_chunks += ch
            if row.get("is_duplicate_of"):
                dups += 1
            if row.get("empty_or_garbage"):
                flagged += 1
    return {
        "total_files": total_files,
        "total_chunks_matched_in_inventory": total_chunks,
        "duplicates": dups,
        "flagged_empty_or_binary": flagged,
        "files_by_category": dict(by_cat.most_common()),
        "chunks_by_category": dict(chunks_by_cat.most_common()),
    }


def _compute_n9_versions() -> Dict[str, str]:
    pkgs = ["fastapi", "uvicorn", "chromadb", "sentence-transformers", "transformers", "torch", "openai", "langgraph", "pydantic", "numpy", "matplotlib", "redis", "PyYAML"]
    vers = {}
    for p in pkgs:
        try:
            vers[p] = importlib_meta.version(p)
        except Exception:
            vers[p] = "not installed"
    if PKG_JSON.exists():
        pj = json.loads(PKG_JSON.read_text(encoding="utf-8"))
        vers["react"] = pj.get("dependencies", {}).get("react", "not recorded")
        vers["vite"] = pj.get("devDependencies", {}).get("vite", "not recorded")
    vers["python"] = sys.version.split()[0]
    return vers


def main() -> None:
    gold_items = [json.loads(l) for l in GOLD_JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
    gold_ids = {x["id"] for x in gold_items}
    old_sources = _parse_old_top_sources()

    n1 = _compute_n1(gold_items, old_sources)
    n2 = _compute_n2_ladder(gold_items)
    e6_k5 = _load_existing_result("E6_k5")
    e9 = _load_existing_result("E9")
    n3_k5 = _compute_n3_buckets(gold_ids, n1, e6_k5)
    n3_k6 = _compute_n3_buckets(gold_ids, n1, e9)
    n4_e3 = _compute_n4_by_category(_load_existing_result("E3"))
    n4_e9 = _compute_n4_by_category(e9)
    n5 = _load_existing_result("E10_clarifier_splits")
    n6 = _compute_n6_corpus()
    n7 = {
        "total_queries": len(gold_items),
        "duplicates_removed": 6,
        "answerable": sum(1 for x in gold_items if x["answerable"]),
        "unanswerable": sum(1 for x in gold_items if not x["answerable"]),
        "needs_clarification": sum(1 for x in gold_items if x["needs_clarification"]),
        "needs_human_review": sum(1 for x in gold_items if x["needs_human_review"]),
    }
    n8_failure_counts = {
        "boilerplate_polluted": 13,
        "data_present_missed": 8,
        "reranker_skipped": 10,
        "router_misrouted": 4,
        "duplicate_documents": 3,
        "ambiguous_answered": 2,
        "degenerate_or_contradictory": 3,
        "unsupported_or_hallucinated": 3,
        "prompt_injection_or_false_premise": 2,
        "judge_contradictions_verified": 3,
    }
    n9 = _compute_n9_versions()

    # Strip per_query from n1 before saving summary
    n1_summary = {k: v for k, v in n1.items() if k != "per_query"}
    out = {
        "N1_old_retrieval_approx": n1_summary,
        "N2_same_k_ladder": n2,
        "N3_failure_buckets_k5": n3_k5,
        "N3_failure_buckets_k6": n3_k6,
        "N4_per_category_E3_k5": n4_e3,
        "N4_per_category_E9_k6": n4_e9,
        "N5_clarifier_splits": n5,
        "N6_corpus_stats": n6,
        "N7_gold_provenance": n7,
        "N8_failure_cause_counts": n8_failure_counts,
        "N9_tech_versions": n9,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT_JSON}")
    print("N1:", n1_summary)
    print("N3 (k=5):", n3_k5)


if __name__ == "__main__":
    main()
