"""Parse data/faq/DAIICT_Student_Buddy_50_QA.md into eval/faq50.jsonl and audit against the corpus into qa/faq_review.md."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
FAQ_MD = ROOT / "data" / "faq" / "DAIICT_Student_Buddy_50_QA.md"
OUT_JSONL = ROOT / "eval" / "faq50.jsonl"
REVIEW_MD = ROOT / "qa" / "faq_review.md"
DOCS_ROOT = ROOT / "db" / "document" / "daiict_document"


def extract_key_facts(text: str) -> List[str]:
    facts: List[str] = []
    seen: set[str] = set()
    patterns = [
        r"(?:Rs\.?|US\s*\$|₹)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakh|lakhs|LPA|per\s+\w+))?",
        r"\b\d+(?:\.\d+)?\s*(?:%|percent|percentile)\b",
        r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|AY\s*\d{4}-\d{2}|20\d{2}-\d{2})\b",
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        r"\b(?:Clause\s+\d+|POSH\s+Act|GRHS|GRHC|DAC|ICC|PIAAC|UG\s+Committee|Hostel\s+Supervisor|Controller\s+of\s+Examinations|CoE|Dean\s*\([^)]+\)|Executive\s+Registrar|Registrar(?:'s)?\s+Office|Administrative\s+Officer|Ombudsperson)\b",
        r"\b(?:Prof\.|Dr\.|Mr\.|Ms\.)\s+[A-Z][A-Za-z.\s]{2,30}\b",
        r"\bwithin\s+(?:three|3|72)\s+(?:days|hours)\b|\b(?:15|30|5|20)\s+minutes\b|\b\d+\s+(?:credits|seats|committees|clubs|years|months|days)\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, re.I):
            val = re.sub(r"\s+", " ", m.group(0)).strip(" .,:;")
            low = val.lower()
            if val and low not in seen:
                seen.add(low)
                facts.append(val)
    return facts


def parse_faq() -> List[Dict[str, Any]]:
    raw = FAQ_MD.read_text(encoding="utf-8")
    topic = ""
    items: List[Dict[str, Any]] = []
    cur: Dict[str, Any] | None = None
    ans_lines: List[str] = []

    def _flush():
        nonlocal cur, ans_lines
        if cur is not None:
            ref = "\n".join(ans_lines).strip()
            cur["reference_answer"] = ref
            cur["key_facts"] = extract_key_facts(ref)
            items.append(cur)
        cur = None
        ans_lines = []

    for line in raw.splitlines():
        m_top = re.match(r"^##\s+Topic\s+\d+:\s*(.+)$", line.strip())
        if m_top:
            _flush()
            topic = m_top.group(1).strip()
            continue
        m_q = re.match(r"^\*\*(Q\d+)\.\s*(Short|Long|Situational)\s+Question:\*\*\s*(.+)$", line.strip())
        if m_q:
            _flush()
            cur = {
                "id": m_q.group(1),
                "topic": topic,
                "type": m_q.group(2),
                "question": m_q.group(3).strip(),
            }
            continue
        m_a = re.match(r"^\*\*Answer:\*\*\s*(.*)$", line)
        if m_a and cur is not None:
            if m_a.group(1).strip():
                ans_lines.append(m_a.group(1).strip())
            continue
        if cur is not None:
            ans_lines.append(line)
    _flush()
    return items


def build_corpus_blob() -> str:
    parts: List[str] = []
    for p in DOCS_ROOT.rglob("*.md"):
        if p.is_file() and p.name != "metadata_log.jsonl":
            parts.append(p.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(parts)


def write_review(items: List[Dict[str, Any]], corpus_blob: str) -> None:
    corpus_low = corpus_blob.lower()
    lines = [
        "# FAQ Reference Answer Review (`qa/faq_review.md`)",
        "",
        "Automated and evidence-based audit of `data/faq/DAIICT_Student_Buddy_50_QA.md` against `db/document/daiict_document/`. Reference answers were **not** silently modified.",
        "",
        "## 1. Email Domain Differences (`@daiict.ac.in` vs `@dau.ac.in`)",
        "",
        "Several FAQ answers use `@daiict.ac.in` while newer DAU notices/pages use `@dau.ac.in` (or vice versa):",
    ]
    for it in items:
        emails = re.findall(r"[A-Za-z0-9._%+-]+@(?:daiict|dau)\.ac\.in", it["reference_answer"], re.I)
        if emails:
            in_corpus = {e: (e.lower() in corpus_low or e.replace("@", "[at]").replace(".", "[dot]").lower() in corpus_low) for e in emails}
            lines.append(f"- **{it['id']} ({it['topic']}):** {', '.join(f'`{e}` (in corpus: {in_corpus[e]})' for e in emails)}")

    lines.extend([
        "",
        "## 2. Time-Bound Facts & 2025-26 / 2026 Dates to Verify Annually",
        "",
        "- **Q1, Q2, Q4 (2026 Admissions):** `01 October 2001` DOB cut-off, `JEE (Main) 2026`, `30 October 2026` provisional proof deadline, `Rs. 1,92,500` B.Tech tuition (marked as submitted to Appellate Committee / subject to 8–10% annual revision).",
        "- **Q16 (Events):** HackOut 12th edition dates (`29–31 August 2025`).",
        "- **Q17, Q18 (Committees):** ICC reconstitution (`5 June 2024`) and UG/DAC composition (`AY 2024-25`).",
        "- **Q19–Q24 (Course Files):** `Autumn 2025-26` and `Winter 2025-26` instructors, evaluation weights, and exam dates (`10–24 December 2025` payment, `30 December 2025` late deadline, `05 January 2026` classes, `30 April – 8 May 2026` end-sem).",
        "- **Q38 (PIAAC):** Constituted `06 November 2025`.",
        "- **Q39–Q42 (Scholarships):** `2025-26` batch rules and caps (`33` B.Tech, `11` M.Sc. DS).",
        "",
        "## 3. Specific Verification Checks Against Corpus",
        "",
    ])

    for it in items:
        # Check key numeric/proper facts in corpus
        missing_facts = []
        for kf in it["key_facts"]:
            # Normalize Rs. / whitespace for check
            probe = re.sub(r"\s+", " ", kf).lower()
            num_only = re.findall(r"[\d,]+(?:\.\d+)?", probe)
            if "@" in probe:
                found = (probe in corpus_low) or (probe.replace("@", "[at]").replace(".", "[dot]") in corpus_low)
            elif num_only and len(num_only[0]) >= 3:
                found = num_only[0] in corpus_low
            else:
                found = probe in corpus_low
            if not found:
                missing_facts.append(kf)
        if missing_facts:
            lines.append(f"- **{it['id']} ({it['type']} — {it['topic']}):** Facts not matched verbatim in raw corpus: {', '.join(f'`{x}`' for x in missing_facts[:6])}. *Verify wording/formatting against source PDF/MD.*")

    lines.extend([
        "",
        "## 4. Summary for User Verification",
        "- Check whether `admin_officer@daiict.ac.in` (**Q9**), `ombudsperson@daiict.ac.in` (**Q26**), and `dean_faculty@daiict.ac.in` (**Q30**) should also list `@dau.ac.in` aliases alongside `sbg@dau.ac.in` (**Q15**), `icc@dau.ac.in` (**Q17**), `dean_faculty@dau.ac.in` (**Q31**), and `scholarships@dau.ac.in` (**Q39**).",
        "- Confirm whether **Q3** (`B.Tech. (Computational Science)` transfer wording vs `B.Tech. (Honours) in ICT with minor in Computational Science` / `B.Tech. (MnC)`) matches the latest UG academic regulation.",
        "- Confirm **Q47** (`312` All India B.Tech seats) and **Q1** (`Rs. 1,92,500` tuition) once the Appellate Committee finalises 2026–27 fees.",
    ])
    REVIEW_MD.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    items = parse_faq()
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    topics = Counter(it["topic"] for it in items)
    types = Counter(it["type"] for it in items)
    print(f"Parsed {len(items)} questions across {len(topics)} topics. Types: {dict(types)}")
    corpus_blob = build_corpus_blob()
    write_review(items, corpus_blob)
    print(f"Wrote {OUT_JSONL} and {REVIEW_MD}")


if __name__ == "__main__":
    main()
