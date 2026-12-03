from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
ANS_MD = REPO_ROOT / "eval" / "eval_with_rerank_answers.md"
EVAL_MD = REPO_ROOT / "eval" / "eval_with_rerank.md"
GOLD_JSONL = REPO_ROOT / "eval" / "gold.jsonl"

# 6 duplicate pairs in the 138-query set -> drop the second occurrence
DUPLICATE_DROP_QIDS = {"Q63", "Q64", "Q65", "Q66", "Q67", "Q68"}

UNANSWERABLE_QIDS = {
    "Q7", "Q24", "Q41", "Q45", "Q54", "Q72", "Q82", "Q83", "Q92", "Q94", "Q95", "Q96",
    "Q131", "Q132", "Q133",
}

CLARIFICATION_QIDS = {"Q1", "Q3", "Q5", "Q8", "Q10", "Q22", "Q23", "Q26", "Q46", "Q97"}


def _parse_categories() -> Dict[str, str]:
    cats: Dict[str, str] = {}
    if not EVAL_MD.exists():
        return cats
    for line in EVAL_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*(Q\d+)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            cats[m.group(1)] = m.group(2).strip()
    return cats


def main() -> None:
    cats = _parse_categories()
    text = ANS_MD.read_text(encoding="utf-8")
    blocks = text.split("\n### Q")[1:]

    items: List[Dict[str, Any]] = []
    for block in blocks:
        first, rest = block.split("\n", 1)
        m = re.match(r"^(\d+)(?:\s*\(`([^`]+)`\))?:\s*(.+)$", first.strip())
        if not m:
            continue
        qid = f"Q{m.group(1)}"
        if qid in DUPLICATE_DROP_QIDS:
            continue

        query = m.group(3).strip()
        sources = re.findall(r"`([^`]+\.(?:md|pdf|txt))`", rest.split("**Answer:**", 1)[0])
        ans = rest.split("**Answer:**", 1)[1].split("\n---", 1)[0].strip() if "**Answer:**" in rest else ""
        answerable = qid not in UNANSWERABLE_QIDS
        needs_clarification = qid in CLARIFICATION_QIDS
        cat = cats.get(qid) or m.group(2) or "General"

        # Flag entries where baseline answer had abstention/partial or low confidence for human review
        needs_review = (not answerable) or ("not found" in ans.lower()) or ("not specified" in ans.lower())

        items.append({
            "id": qid,
            "query": query,
            "gold_answer": ans if answerable else "UNANSWERABLE_FROM_CORPUS",
            "gold_source_files": list(dict.fromkeys(sources)),
            "answerable": answerable,
            "needs_clarification": needs_clarification,
            "category": cat,
            "needs_human_review": needs_review,
        })

    GOLD_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with GOLD_JSONL.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")

    print(f"Wrote {GOLD_JSONL}: {len(items)} deduplicated queries "
          f"({sum(1 for x in items if not x['answerable'])} unanswerable, "
          f"{sum(1 for x in items if x['needs_clarification'])} needs_clarification, "
          f"{sum(1 for x in items if x['needs_human_review'])} flagged for human review).")


if __name__ == "__main__":
    main()
