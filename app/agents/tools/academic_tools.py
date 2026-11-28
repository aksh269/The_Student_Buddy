from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List

LOGGER = logging.getLogger(__name__)

_COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,4}[- ]?\d{3})\b", re.IGNORECASE)


def _get_docs_root() -> Path:
    return Path(__file__).resolve().parents[3] / "db" / "document" / "daiict_document"


def _scan_academic_files() -> List[Path]:
    root = _get_docs_root()
    candidates: List[Path] = []
    for sub in ["Academic", "Academic Rules-Guidelines", "programs_of_study"]:
        folder = root / sub
        if folder.exists():
            for path in folder.rglob("*.md"):
                if path.is_file() and path.name != "metadata_log.jsonl":
                    candidates.append(path)
    return candidates


def extract_course_code(query: str) -> str:
    match = _COURSE_CODE_RE.search(query or "")
    if not match:
        return ""
    return re.sub(r"[- ]", "", match.group(1)).upper()


def _parse_markdown_table_fields(text: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("|") and "|" in line[1:]:
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) >= 2 and parts[0] and parts[1] and not set(parts[0]) <= {"-", ":"}:
                key = re.sub(r"[*`<>]", "", parts[0]).replace("<br>", " ").strip()
                val = re.sub(r"<br\s*/?>", "; ", parts[1]).strip()
                if key and val and key != "---":
                    fields[key] = val
    return fields


def search_course_catalog(query: str, max_results: int = 4) -> List[Dict[str, Any]]:
    """
    Search course syllabi, degree requirements, and minor/honours policies.
    Prioritizes exact course code matches, then keyword overlap across Academic files.
    """
    code = extract_course_code(query)
    terms = set(re.findall(r"[a-z0-9]{2,}", (query or "").lower()))
    stop = {"what", "which", "course", "courses", "prerequisites", "prerequisite", "take", "can", "for", "the", "and", "with", "plan", "roadmap"}
    terms -= stop

    results: List[tuple[float, Dict[str, Any]]] = []
    for path in _scan_academic_files():
        name_norm = re.sub(r"[-_ ]", "", path.stem).upper()
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        score = 0.0
        if code and (code in name_norm or code in text[:1500].upper().replace(" ", "")):
            score += 100.0

        text_lower = text.lower()
        name_lower = path.name.lower()
        for term in terms:
            if term in name_lower:
                score += 6.0
            if term in text_lower:
                score += min(text_lower.count(term), 5) * 1.5

        if "course" in str(path).lower() or "minor" in name_lower or "requirement" in str(path).lower():
            score += 1.0

        if score <= 1.0:
            continue

        fields = _parse_markdown_table_fields(text[:3500])
        raw_code_field = fields.get("Course Code", "")
        parsed_code = extract_course_code(raw_code_field) or code
        credits_val = fields.get("Credit Structure", "")
        if not credits_val and "Credit Structure" in raw_code_field:
            credits_match = re.search(r"Credit\s+Structure[;:\s]+(.+)$", raw_code_field, re.IGNORECASE)
            if credits_match:
                credits_val = credits_match.group(1).strip()

        rel_path = path.relative_to(_get_docs_root()).as_posix()
        results.append((
            score,
            {
                "id": rel_path,
                "source_path": rel_path,
                "title": fields.get("Course Title") or path.stem.replace("_", " "),
                "course_code": parsed_code,
                "prerequisites": fields.get("Prerequisites", ""),
                "program": fields.get("Program", ""),
                "credits": credits_val,
                "excerpt": text[:2200],
            },
        ))

    results.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in results[:max_results]]
