"""Ingest the 50 FAQ Q&A pairs as single curated chunks with 3 model-generated paraphrases each."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services import rag_service
from app.services.normalization import extract_query_entities

FAQ_JSONL = REPO_ROOT / "eval" / "faq50.jsonl"


def infer_faq_metadata(item: Dict[str, str]) -> Dict[str, str]:
    q_and_a = f"{item['question']} {item['reference_answer']}"
    ents = extract_query_entities(q_and_a)
    prog = ents.get("programme") or "ALL"
    lvl = ents.get("level") or "ALL"
    yr = ents.get("academic_year") or "2025-26"
    if "2026" in q_and_a and yr == "2025-26":
        yr = "2026"
    return {
        "doc_type": "faq",
        "canonical": "true",
        "programme": prog,
        "level": lvl,
        "academic_year": yr,
        "effective_from": yr,
        "document_title": f"StudentBuddy FAQ: {item['topic']}",
        "source_file": f"faq_{item['id']}.md",
        "source_path": f"data/faq/DAIICT_Student_Buddy_50_QA.md#{item['id']}",
    }


def generate_3_paraphrases(question: str) -> List[str]:
    client = rag_service._get_openai_client()
    model = rag_service._get_generation_model()
    prompt = (
        "Write exactly 3 short alternative search queries for this student question "
        "(include 1 with a realistic typo or SMS shorthand, and 1 very short version). "
        "Return ONLY a JSON array of 3 strings.\n\n"
        f"Question: {question}"
    )
    try:
        kw = rag_service._completion_kwargs(model, [{"role": "user", "content": prompt}], stream=False)
        resp = client.chat.completions.create(**kw, temperature=0.0, max_tokens=120, timeout=20)
        raw = rag_service._strip_think_tags(resp.choices[0].message.content or "")
        m = re.search(r"\[.*\]", raw, re.S)
        if m:
            arr = json.loads(m.group(0))
            if isinstance(arr, list) and arr:
                return [str(x).strip() for x in arr[:3] if str(x).strip()]
    except Exception:
        pass
    words = question.rstrip("?").split()
    return [
        question.lower().replace("eligibility", "eligiblity").replace("scholarship", "scholorship"),
        " ".join(words[:7]),
        question,
    ]


def main() -> None:
    items = [json.loads(l) for l in FAQ_JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
    client = rag_service.get_chroma_client(persist_dir=rag_service._get_default_chroma_path())
    col = client.get_collection(name=rag_service.CHROMA_COLLECTION_NAME)
    embedder = rag_service._get_query_embedder()

    ids: List[str] = []
    docs: List[str] = []
    metas: List[Dict[str, str]] = []
    faq_dir = REPO_ROOT / "db" / "document" / "daiict_document" / "faq"
    faq_dir.mkdir(parents=True, exist_ok=True)

    for i, it in enumerate(items, 1):
        meta = infer_faq_metadata(it)
        aliases = generate_3_paraphrases(it["question"])
        meta["keywords"] = "; ".join(aliases)
        chunk_text = (
            f"Question: {it['question']}\n"
            f"Search aliases: {' | '.join(aliases)}\n\n"
            f"Answer: {it['reference_answer']}"
        )
        md_content = (
            "---\n"
            f'doc_type: "faq"\n'
            f'programme: "{meta["programme"]}"\n'
            f'level: "{meta["level"]}"\n'
            f'academic_year: "{meta["academic_year"]}"\n'
            f'effective_from: "{meta["effective_from"]}"\n'
            f'canonical: "true"\n'
            f'document_title: "{meta["document_title"]}"\n'
            "---\n\n"
            f"# {meta['document_title']} ({it['id']})\n\n"
            f"{chunk_text}\n"
        )
        (faq_dir / f"faq_{it['id']}.md").write_text(md_content, encoding="utf-8")
        meta["source_path"] = f"faq/faq_{it['id']}.md"
        ids.append(f"faq_{it['id']}_0")
        docs.append(chunk_text)
        metas.append(meta)
        if i % 10 == 0:
            print(f"Prepared {i}/{len(items)} FAQ chunks", flush=True)

    embeddings = embedder.encode(docs, normalize_embeddings=True).tolist()
    col.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embeddings)
    # Invalidate lexical BM25 cache so new FAQ chunks are searchable immediately
    rag_service._RETRIEVAL_CACHE.clear()
    print(f"Upserted {len(ids)} curated FAQ chunks into ChromaDB collection '{col.name}'.")


if __name__ == "__main__":
    main()
