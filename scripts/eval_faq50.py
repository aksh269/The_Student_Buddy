"""Evaluate the 50-question FAQ across FAQ-OFF, FAQ-ON exact, FAQ-ON paraphrases (100), and 15 vague variants."""
from __future__ import annotations

import argparse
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
from eval.run_experiments import _bootstrap_ci

FAQ_PATH = REPO_ROOT / "eval" / "faq50.jsonl"
RESULTS_DIR = REPO_ROOT / "results"

VAGUE_15 = [
    "what is eligiblity criteria for masters",
    "fees for btech",
    "scholarship eligibility",
    "syllabus",
    "course policy",
    "give course curriculum",
    "semester 3 subjects",
    "exam dates",
    "seats",
    "backlog rules",
    "hostel",
    "contact",
    "what are gate timings?",
    "eligibility",
    "placements",
]


def _norm_token(s: str) -> str:
    return re.sub(r"[\s,₹]+", "", s.lower()).replace("rs.", "").replace("rs", "")


def key_fact_recall(key_facts: List[str], answer: str) -> float:
    if not key_facts:
        return 1.0
    ans_low = (answer or "").lower()
    ans_norm = _norm_token(answer or "")
    hits = 0
    for kf in key_facts:
        kf_low = kf.lower()
        kf_norm = _norm_token(kf)
        if kf_low in ans_low or (kf_norm and kf_norm in ans_norm):
            hits += 1
        else:
            nums = re.findall(r"[\d,]+(?:\.\d+)?", kf)
            if nums and any(n.replace(",", "") in ans_norm for n in nums):
                hits += 1
    return hits / len(key_facts)


def check_wrong_numbers(answer: str, ref: str, context: str) -> List[str]:
    clean_ans = re.sub(r"\[[^\]]+\]", " ", answer or "")
    allowed = set(re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", (ref or "") + " " + (context or "")))
    allowed_norm = {n.replace(",", "") for n in allowed}
    found = re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", clean_ans)
    offenders = []
    for n in found:
        if len(n.replace(",", "")) >= 2 and n.replace(",", "") not in allowed_norm:
            offenders.append(n)
    return offenders


def check_style(qtype: str, answer: str) -> bool:
    words = len((answer or "").split())
    if qtype == "Short":
        return 10 <= words <= 115
    if qtype == "Long":
        return ("-" in answer or "1." in answer or "|" in answer or "#" in answer) and words >= 25
    if qtype == "Situational":
        return ("**" in answer) and words >= 25
    return True


def judge_faq_answer(question: str, ref: str, ans: str) -> Dict[str, Any]:
    client = rag_service._get_openai_client()
    model = rag_service._get_generation_model()
    prompt = (
        "Score the system answer against the reference answer. Return ONLY JSON: "
        '{"correctness": 1..5, "completeness": 1..5}\n\n'
        f"Question: {question}\nReference: {ref[:600]}\nSystem Answer: {ans[:700]}"
    )
    try:
        kw = rag_service._completion_kwargs(model, [{"role": "user", "content": prompt}], stream=False)
        r = client.chat.completions.create(**kw, temperature=0.0, max_tokens=80, timeout=25)
        raw = rag_service._strip_think_tags(r.choices[0].message.content or "")
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
    except Exception:
        pass
    return {"correctness": 3, "completeness": 3}


def make_paraphrases(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for it in items:
        q = it["question"]
        # Variant 1: SMS/typo style
        v1 = (
            q.replace("eligibility", "eligiblity")
            .replace("scholarship", "scholorship")
            .replace("curriculum", "curriculam")
            .replace("hostel", "hostle")
            .replace("syllabus", "sylabus")
            .replace("What is ", "pls tell ")
            .replace("What are ", "wat r ")
        )
        if v1 == q:
            v1 = "pls tell " + q[0].lower() + q[1:]
        # Variant 2: Shortened
        words = q.rstrip("?").split()
        v2 = " ".join(words[: min(len(words), 9)]) + "?"
        out.append({**it, "id": f"{it['id']}_p1", "question": v1})
        out.append({**it, "id": f"{it['id']}_p2", "question": v2})
    return out


def run_batch(items: List[Dict[str, Any]], tag: str, concurrency: int = 4) -> Dict[str, Any]:
    random.seed(42)
    app_config.CLARIFY_GATE = True
    app_config.CONCISE_SYNTHESIS = True
    rag_service._get_query_embedder()
    rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
    orch = Orchestrator()

    def _one(it: Dict[str, Any]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        res = orch.run(it["question"], top_k=6, rerank=False, session_id=f"faq_{tag}_{it['id']}")
        dt = round((time.perf_counter() - t0) * 1000, 2)
        ans = res.get("answer") or ""
        docs = res.get("retrieved_documents") or []
        ctx = res.get("context") or ""
        clar = bool(res.get("clarification_asked", False))
        kfr = key_fact_recall(it.get("key_facts", []), ans)
        wrong_nums = check_wrong_numbers(ans, it.get("reference_answer", ""), ctx)
        complete = not rag_service._ends_mid_sentence(ans)
        style_ok = check_style(it.get("type", "Short"), ans)
        j = judge_faq_answer(it["question"], it.get("reference_answer", ""), ans)
        # Level mixing check
        q_lvl = rag_service._infer_doc_level({"metadata": {"source_path": it["question"]}})
        mixed_lvl = False
        if "master" in it["question"].lower() or "m.sc" in it["question"].lower() or "m.tech" in it["question"].lower():
            if "b.tech" in ans.lower() and "compar" not in it["question"].lower():
                mixed_lvl = True
        return {
            "id": it["id"],
            "topic": it.get("topic", ""),
            "type": it.get("type", "Short"),
            "question": it["question"],
            "answer": ans,
            "clarification_asked": clar,
            "key_fact_recall": round(kfr, 4),
            "wrong_numbers": wrong_nums,
            "no_wrong_numbers": len(wrong_nums) == 0,
            "complete": complete,
            "style_ok": style_ok,
            "judge_correctness": int(j.get("correctness", 3)),
            "judge_completeness": int(j.get("completeness", 3)),
            "mixed_level": mixed_lvl,
            "latency_ms": dt,
        }

    rows: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        futs = [ex.submit(_one, it) for it in items]
        for i, f in enumerate(as_completed(futs), 1):
            rows.append(f.result())
            if i % 10 == 0:
                print(f"[{tag}] {i}/{len(items)}", flush=True)

    lats = sorted(r["latency_ms"] for r in rows)
    kfrs = [r["key_fact_recall"] for r in rows]
    nwns = [1.0 if r["no_wrong_numbers"] else 0.0 for r in rows]
    j_cor = [float(r["judge_correctness"]) for r in rows]
    j_cmp = [float(r["judge_completeness"]) for r in rows]
    comps = [1.0 if r["complete"] else 0.0 for r in rows]
    stys = [1.0 if r["style_ok"] else 0.0 for r in rows]
    clars = [1.0 if r["clarification_asked"] else 0.0 for r in rows]
    summary = {
        "tag": tag,
        "n": len(rows),
        "key_fact_recall": round(sum(kfrs) / len(kfrs), 4),
        "key_fact_recall_ci95": _bootstrap_ci(kfrs),
        "no_wrong_numbers_rate": round(sum(nwns) / len(nwns), 4),
        "no_wrong_numbers_ci95": _bootstrap_ci(nwns),
        "judge_correctness_1_to_5": round(sum(j_cor) / len(j_cor), 3),
        "judge_correctness_ci95": _bootstrap_ci(j_cor),
        "judge_completeness_1_to_5": round(sum(j_cmp) / len(j_cmp), 3),
        "judge_completeness_ci95": _bootstrap_ci(j_cmp),
        "complete_rate": round(sum(comps) / len(comps), 4),
        "style_match_rate": round(sum(stys) / len(stys), 4),
        "clarification_ask_rate": round(sum(clars) / len(clars), 4),
        "mixed_level_count": sum(1 for r in rows if r["mixed_level"]),
        "p50_ms": round(statistics.median(lats), 2),
        "p95_ms": round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 2),
        "rows": rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_p = RESULTS_DIR / f"faq50_{tag}.json"
    out_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_p}:", {k: v for k, v in summary.items() if k != "rows"})
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["off", "on_exact", "on_paraphrases", "vague15"], required=True)
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args()

    items = [json.loads(l) for l in FAQ_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.mode in {"off", "on_exact"}:
        run_batch(items, args.mode, args.concurrency)
    elif args.mode == "on_paraphrases":
        run_batch(make_paraphrases(items), "on_paraphrases", args.concurrency)
    elif args.mode == "vague15":
        vitems = [{"id": f"V{i+1}", "topic": "Vague", "type": "Short", "question": q, "reference_answer": "", "key_facts": []} for i, q in enumerate(VAGUE_15)]
        run_batch(vitems, "vague15", args.concurrency)


if __name__ == "__main__":
    main()
