from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List


def _get_faculty_root() -> Path:
    return Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document" / "faculty"


def _extract_section(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##+\s*{re.escape(heading)}\s*\n(.*?)(?=^##+\s|\Z)",
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def _parse_faculty_profile(path: Path, docs_root: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    title_match = re.search(r'^title:\s*"?([^"\n]+)"?', text, re.MULTILINE)
    name = title_match.group(1).strip() if title_match else path.stem.replace("faculty_", "").replace("_", " ").title()

    email_match = re.search(r"Email:\s*([^\s\n]+)", text, re.IGNORECASE)
    email = email_match.group(1).strip() if email_match else ""

    url_match = re.search(r'^url:\s*"?([^"\n]+)"?', text, re.MULTILINE)
    url = url_match.group(1).strip() if url_match else ""

    specialization = _extract_section(text, "Specialization")
    biography = _extract_section(text, "Biography")
    teaching = _extract_section(text, "Teaching")
    publications = _extract_section(text, "Publications")
    education = _extract_section(text, "Education")

    rel_path = path.relative_to(docs_root).as_posix()
    return {
        "id": rel_path,
        "source_path": rel_path,
        "name": name,
        "email": email,
        "url": url,
        "education": education,
        "specialization": specialization,
        "biography": biography[:500],
        "teaching": teaching[:400],
        "publications_sample": publications[:600],
        "raw_text": text,
    }


def search_faculty_profiles(query: str, top_n: int = 5) -> List[Dict[str, Any]]:
    """
    Search DA-IICT faculty profiles across regular, adjunct, distinguished, and
    professor_of_practice folders for BTP, thesis, or research matching.
    """
    faculty_root = _get_faculty_root()
    docs_root = faculty_root.parent
    if not faculty_root.exists():
        return []

    stop_words = {
        "faculty", "professor", "professors", "prof", "advisor", "mentor", "btp", "thesis",
        "research", "project", "internship", "match", "find", "who", "works", "working",
        "under", "about", "email", "draft", "for", "with", "and", "the", "in", "on", "to",
    }
    raw_terms = re.findall(r"[a-z0-9]{2,}", (query or "").lower())
    terms = [t for t in raw_terms if t not in stop_words] or raw_terms

    scored: List[tuple[float, Dict[str, Any]]] = []
    for path in faculty_root.rglob("*.md"):
        if not path.is_file() or path.name == "metadata_log.jsonl":
            continue
        # Focus on individual faculty profiles (usually in subdirs or faculty_*.md)
        if path.parent == faculty_root and not path.name.startswith("faculty_"):
            continue
        try:
            profile = _parse_faculty_profile(path, docs_root)
        except OSError:
            continue

        spec_lower = profile["specialization"].lower()
        bio_lower = profile["biography"].lower()
        teach_lower = profile["teaching"].lower()
        pub_lower = profile["publications_sample"].lower()
        name_lower = profile["name"].lower()

        score = 0.0
        for term in terms:
            if term in name_lower:
                score += 12.0
            if term in spec_lower:
                score += 6.0
            if term in bio_lower:
                score += 3.0
            if term in teach_lower:
                score += 2.5
            if term in pub_lower:
                score += 2.0

        # Boost exact multi-word phrase match
        clean_phrase = " ".join(terms)
        if len(clean_phrase) > 4 and (clean_phrase in spec_lower or clean_phrase in bio_lower):
            score += 10.0

        if score > 0:
            profile_copy = {k: v for k, v in profile.items() if k != "raw_text"}
            profile_copy["match_score"] = score
            scored.append((score, profile_copy))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:top_n]]
