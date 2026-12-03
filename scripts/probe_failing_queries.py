from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
ANS_MD = REPO_ROOT / "eval" / "eval_with_rerank_answers.md"
DOCS_ROOT = REPO_ROOT / "db" / "document" / "daiict_document"

TARGET_QIDS = {
    7, 10, 20, 21, 23, 24, 36, 41, 43, 45, 46, 53, 54, 55, 72, 78, 82, 83, 92, 97,
    99, 102, 104, 105, 106, 108, 109, 112, 116, 117, 118, 119, 120, 121, 124,
    129, 130, 131, 132, 133, 134, 135,
}

STOP = {
    "what", "are", "the", "is", "how", "can", "i", "in", "for", "of", "and", "or",
    "to", "a", "an", "at", "with", "on", "my", "do", "does", "there", "which", "who",
    "whom", "should", "daiict", "dau", "da-iict", "tell", "me", "give", "explain",
    "any", "if", "when", "where", "from", "by", "be", "have", "has", "it", "this",
    "that", "they", "their", "one", "get", "need", "want", "know", "about",
}


def parse_answers() -> Dict[int, Dict[str, str]]:
    text = ANS_MD.read_text(encoding="utf-8")
    out: Dict[int, Dict[str, str]] = {}
    for block in text.split("\n### Q")[1:]:
        first, rest = block.split("\n", 1)
        m = re.match(r"^(\d+)(?:\s*\(`([^`]+)`\))?:\s*(.+)$", first.strip())
        if not m:
            continue
        qid = int(m.group(1))
        if qid not in TARGET_QIDS:
            continue
        ans = rest.split("**Answer:**", 1)[1].split("\n---", 1)[0].strip() if "**Answer:**" in rest else ""
        sources = re.findall(r"`([^`]+\.(?:md|pdf|txt))`", rest.split("**Answer:**", 1)[0])
        out[qid] = {
            "query": m.group(3).strip(),
            "answer": ans[:350].replace("\n", " "),
            "retrieved_sources": ", ".join(sources[:5]),
        }
    return out


def grep_corpus(query: str, corpus: List[Tuple[str, str]]) -> List[Tuple[int, str, str]]:
    terms = [t for t in re.findall(r"[a-z0-9]{2,}", query.lower()) if t not in STOP]
    if not terms:
        return []
    hits: List[Tuple[int, str, str]] = []
    for rel, text in corpus:
        low = text.lower()
        score = sum(3 if t in rel.lower() else 0 for t in terms)
        matched = 0
        best_line = ""
        for t in terms:
            cnt = low.count(t)
            if cnt > 0:
                matched += 1
                score += min(cnt, 5)
                if not best_line:
                    idx = low.find(t)
                    best_line = text[max(0, idx - 60): idx + 140].replace("\n", " ")
        if matched >= max(1, len(terms) // 2):
            hits.append((score, rel, best_line))
    hits.sort(key=lambda x: x[0], reverse=True)
    return hits[:4]


def main() -> None:
    qa = parse_answers()
    corpus: List[Tuple[str, str]] = []
    for p in sorted(DOCS_ROOT.rglob("*.md")):
        if p.name == "metadata_log.jsonl":
            continue
        corpus.append((p.relative_to(DOCS_ROOT).as_posix(), p.read_text(encoding="utf-8", errors="ignore")))

    results = {}
    for qid in sorted(TARGET_QIDS):
        item = qa.get(qid, {"query": "", "answer": "", "retrieved_sources": ""})
        hits = grep_corpus(item["query"], corpus)
        results[qid] = {
            **item,
            "corpus_hits": [{"score": s, "file": f, "snippet": sn} for s, f, sn in hits],
        }
    out_path = REPO_ROOT / "data_audit" / "probe_raw.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out_path} with {len(results)} queries.")


if __name__ == "__main__":
    main()
