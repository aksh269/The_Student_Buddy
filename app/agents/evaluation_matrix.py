from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.agents.intent_router import INTENT_PATTERNS
from app.agents.tools.academic_tools import extract_course_code, search_course_catalog
from app.agents.tools.admin_tools import detect_application_type, search_admin_procedures
from app.agents.tools.faculty_tools import search_faculty_profiles
from app.agents.tools.grade_tools import parse_grade_simulation_query
from app.agents.tools.placement_tools import extract_placement_parameters, search_placement_docs
from app.agents.tools.sbg_events_tool import is_events_query

LOGGER = logging.getLogger(__name__)

# Weights for the multi-criteria retrieval evaluation matrix
WEIGHT_INTENT = 0.40
WEIGHT_RETRIEVAL = 0.35
WEIGHT_CAPABILITY = 0.25
SPECIALIST_THRESHOLD = 0.28

_STOP_WORDS = {
    "all", "the", "in", "of", "for", "and", "to", "a", "an", "is", "are", "was", "were",
    "what", "which", "who", "how", "when", "where", "tell", "me", "about", "list", "show",
    "give", "can", "i", "my", "college", "university", "daiict", "dau",
}


@dataclass
class AgentEvaluationRow:
    agent_id: str
    intent_score: float
    retrieval_score: float
    capability_score: float
    total_score: float
    matched_docs_count: int
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@lru_cache(maxsize=1)
def _load_corpus_index() -> List[Tuple[str, str, str]]:
    """
    Load (relative_path, lowercase_title_headings, lowercase_text) for all markdown
    documents so the retrieval evaluation matrix can probe document relevance in <3ms.
    """
    root = Path(__file__).resolve().parents[2] / "db" / "document" / "daiict_document"
    if not root.exists():
        return []
    entries: List[Tuple[str, str, str]] = []
    for path in root.rglob("*.md"):
        if not path.is_file() or path.name == "metadata_log.jsonl":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = path.relative_to(root).as_posix()
        headings = " ".join(re.findall(r"^#{1,4}\s+(.+)$", text, re.MULTILINE))
        entries.append((rel, f"{path.stem} {headings}".lower(), text.lower()))
    return entries


def _probe_document_corpus(query: str) -> Tuple[float, int, str]:
    """
    Compute actual document retrieval relevance across the local knowledge base.
    Returns (retrieval_score [0..1], hit_count, top_doc_path).
    """
    terms = [t for t in re.findall(r"[a-z0-9]{2,}", (query or "").lower()) if t not in _STOP_WORDS]
    if not terms:
        return 0.30, 0, ""

    index = _load_corpus_index()
    if not index:
        return 0.30, 0, ""

    best_score = 0.0
    best_path = ""
    hit_count = 0

    for rel, head_lower, body_lower in index:
        score = 0.0
        matched_terms = 0
        for term in terms:
            in_head = term in head_lower
            body_cnt = body_lower.count(term)
            if in_head or body_cnt > 0:
                matched_terms += 1
            if in_head:
                score += 4.0
            if body_cnt > 0:
                score += min(body_cnt, 6) * 1.0

        # Require meaningful term coverage
        coverage = matched_terms / len(terms)
        if coverage >= 0.5 and score > 0:
            hit_count += 1
            weighted = score * (0.5 + 0.5 * coverage)
            if weighted > best_score:
                best_score = weighted
                best_path = rel

    # Normalize into [0.0 .. 1.0]
    norm_score = min(1.0, best_score / max(6.0, len(terms) * 4.5))
    return round(norm_score, 4), hit_count, best_path


def _intent_scores_map(query: str) -> Dict[str, float]:
    scores: Dict[str, float] = {
        "academic_advisor": 0.0,
        "placement": 0.0,
        "faculty_matcher": 0.0,
        "admin_concierge": 0.0,
        "events_calendar": 0.0,
        "grade_simulator": 0.0,
        "sbg_events": 0.0,
        "rag": 0.30,  # baseline general document knowledge prior
    }
    if not query:
        return scores

    for intent_id, pattern in INTENT_PATTERNS:
        matches = pattern.findall(query)
        if matches:
            scores[intent_id] = min(1.0, 0.70 + 0.15 * (len(matches) - 1))

    if is_events_query(query):
        scores["sbg_events"] = 0.85 if scores["events_calendar"] == 0.0 else 0.45

    return scores


def evaluate_agents(query: str) -> Dict[str, Any]:
    """
    Build a retrieval evaluation matrix scoring every candidate agent & retrieval source
    (Vector DB Documents vs Live SBG Website Events vs 6 Specialist Agents) across:
      1. Intent & domain signal score
      2. Live retrieval probe score against each agent's underlying corpus/tools
      3. Deterministic capability fit score

    Ensures queries like 'List all the clubs in the college' route to Vector DB documents
    (dean_students_v2.md) instead of the live SBG events website.
    """
    intent_scores = _intent_scores_map(query)
    q_lower = (query or "").lower()
    rows: List[AgentEvaluationRow] = []

    # 1. Grade Simulator Agent
    parsed_grades = parse_grade_simulation_query(query)
    grade_cap = 1.0 if parsed_grades["courses"] else (0.5 if any(w in q_lower for w in ["spi", "cpi", "gpa", "grade"]) else 0.0)
    grade_ret = 1.0 if parsed_grades["courses"] else 0.2 if grade_cap > 0 else 0.0
    rows.append(
        AgentEvaluationRow(
            agent_id="grade_simulator",
            intent_score=intent_scores["grade_simulator"],
            retrieval_score=grade_ret,
            capability_score=grade_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["grade_simulator"]
                + WEIGHT_RETRIEVAL * grade_ret
                + WEIGHT_CAPABILITY * grade_cap,
                4,
            ),
            matched_docs_count=1 if parsed_grades["courses"] else 0,
            reason=f"parsed_courses={len(parsed_grades['courses'])}",
        )
    )

    # 2. Placement & Career Eligibility Agent (only for scenario/eligibility calculations)
    place_params = extract_placement_parameters(query)
    has_place_scenario = (
        place_params["ctc_lpa"] is not None
        or place_params["is_dream_company"]
        or place_params["has_active_offer"]
        or place_params["offers_rejected"] > 0
    )
    place_docs = search_placement_docs(query, max_results=2) if (
        intent_scores["placement"] > 0 or has_place_scenario
    ) else []
    place_ret = min(1.0, len(place_docs) * 0.45) if place_docs else 0.0
    place_cap = 1.0 if has_place_scenario else 0.0
    rows.append(
        AgentEvaluationRow(
            agent_id="placement",
            intent_score=intent_scores["placement"],
            retrieval_score=place_ret,
            capability_score=place_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["placement"]
                + WEIGHT_RETRIEVAL * place_ret
                + WEIGHT_CAPABILITY * place_cap,
                4,
            ),
            matched_docs_count=len(place_docs),
            reason=f"placement_docs={len(place_docs)}, dream={place_params['is_dream_company']}",
        )
    )

    # 3. Faculty Research Matcher Agent
    fac_hits = search_faculty_profiles(query, top_n=3) if (
        intent_scores["faculty_matcher"] > 0
        or any(w in q_lower for w in ["faculty", "professor", "prof", "btp", "thesis", "research", "advisor", "mentor"])
    ) else []
    fac_ret = min(1.0, (fac_hits[0].get("match_score", 0.0) / 15.0)) if fac_hits else 0.0
    fac_cap = 0.9 if (fac_hits and any(w in q_lower for w in ["btp", "thesis", "advisor", "mentor", "match", "professor", "faculty"])) else (0.3 if fac_hits else 0.0)
    rows.append(
        AgentEvaluationRow(
            agent_id="faculty_matcher",
            intent_score=intent_scores["faculty_matcher"],
            retrieval_score=round(fac_ret, 4),
            capability_score=fac_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["faculty_matcher"]
                + WEIGHT_RETRIEVAL * fac_ret
                + WEIGHT_CAPABILITY * fac_cap,
                4,
            ),
            matched_docs_count=len(fac_hits),
            reason=f"faculty_matches={len(fac_hits)}",
        )
    )

    # 4. Academic Roadmap & Prerequisite Agent
    course_code = extract_course_code(query)
    acad_hits = search_course_catalog(query, max_results=2) if (
        intent_scores["academic_advisor"] > 0 or bool(course_code) or any(w in q_lower for w in ["prerequisite", "syllabus", "elective", "minor", "honours", "credit"])
    ) else []
    acad_ret = 1.0 if (acad_hits and course_code and acad_hits[0].get("course_code") == course_code) else (min(0.85, len(acad_hits) * 0.4) if acad_hits else 0.0)
    acad_cap = 0.9 if (course_code or any(w in q_lower for w in ["prerequisite", "roadmap", "minor", "honours", "credit", "elective"])) else 0.0
    rows.append(
        AgentEvaluationRow(
            agent_id="academic_advisor",
            intent_score=intent_scores["academic_advisor"],
            retrieval_score=acad_ret,
            capability_score=acad_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["academic_advisor"]
                + WEIGHT_RETRIEVAL * acad_ret
                + WEIGHT_CAPABILITY * acad_cap,
                4,
            ),
            matched_docs_count=len(acad_hits),
            reason=f"course_code={course_code or 'none'}, acad_hits={len(acad_hits)}",
        )
    )

    # 5. Campus Admin Concierge Agent (only for explicit application/letter drafting)
    app_type = detect_application_type(query)
    wants_draft = bool(re.search(r"\b(draft|write|template|application\s+to)\b", q_lower))
    admin_hits = search_admin_procedures(query, max_results=2) if (
        intent_scores["admin_concierge"] > 0 or wants_draft
    ) else []
    admin_ret = min(1.0, len(admin_hits) * 0.45) if admin_hits else 0.0
    admin_cap = 0.95 if (wants_draft and app_type != "general_request") else (0.7 if wants_draft else 0.0)
    rows.append(
        AgentEvaluationRow(
            agent_id="admin_concierge",
            intent_score=intent_scores["admin_concierge"],
            retrieval_score=admin_ret,
            capability_score=admin_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["admin_concierge"]
                + WEIGHT_RETRIEVAL * admin_ret
                + WEIGHT_CAPABILITY * admin_cap,
                4,
            ),
            matched_docs_count=len(admin_hits),
            reason=f"app_type={app_type}, admin_docs={len(admin_hits)}",
        )
    )

    # 6. Events & Calendar Export Agent (.ics / explicit calendar export — never hijack policy/fine questions)
    wants_calendar = bool(re.search(r"(\.ics|\bcalendar\b|\bexport\s+events\b|\badd\s+to\s+calendar\b)", q_lower))
    is_policy_question = bool(re.search(r"\b(policy|fine|rules?|procedure|adjustment|fee\s+structure)\b", q_lower))
    cal_ret = 0.9 if (intent_scores["events_calendar"] > 0 and not is_policy_question) else 0.0
    cal_cap = 1.0 if (wants_calendar and not is_policy_question) else 0.0
    rows.append(
        AgentEvaluationRow(
            agent_id="events_calendar",
            intent_score=intent_scores["events_calendar"],
            retrieval_score=cal_ret,
            capability_score=cal_cap,
            total_score=round(
                WEIGHT_INTENT * intent_scores["events_calendar"]
                + WEIGHT_RETRIEVAL * cal_ret
                + WEIGHT_CAPABILITY * cal_cap,
                4,
            ),
            matched_docs_count=1 if cal_ret > 0 else 0,
            reason="calendar/ics/deadline signal",
        )
    )

    # 7. Live SBG Website Events (only when live events signal is present)
    sbg_intent = intent_scores["sbg_events"]
    sbg_ret = 0.85 if sbg_intent >= 0.70 else 0.0
    sbg_cap = 0.80 if sbg_intent >= 0.70 else 0.0
    rows.append(
        AgentEvaluationRow(
            agent_id="sbg_events",
            intent_score=sbg_intent,
            retrieval_score=sbg_ret,
            capability_score=sbg_cap,
            total_score=round(
                WEIGHT_INTENT * sbg_intent
                + WEIGHT_RETRIEVAL * sbg_ret
                + WEIGHT_CAPABILITY * sbg_cap,
                4,
            ),
            matched_docs_count=1 if sbg_ret > 0 else 0,
            reason="SBG live website events signal",
        )
    )

    # 8. Vector DB Document RAG (probed against actual institutional documents)
    doc_ret_score, doc_hit_count, top_doc = _probe_document_corpus(query)
    has_specialist_signal = any(
        intent_scores[k] > 0.0
        for k in ("academic_advisor", "placement", "faculty_matcher", "admin_concierge", "events_calendar", "grade_simulator")
    )
    rag_intent = 0.55 if (doc_hit_count > 0 and sbg_intent == 0.0 and not has_specialist_signal) else intent_scores["rag"]
    rag_cap = 0.65 if (doc_hit_count > 0 and not has_specialist_signal) else 0.40
    rows.append(
        AgentEvaluationRow(
            agent_id="rag",
            intent_score=rag_intent,
            retrieval_score=doc_ret_score,
            capability_score=rag_cap,
            total_score=round(
                WEIGHT_INTENT * rag_intent
                + WEIGHT_RETRIEVAL * doc_ret_score
                + WEIGHT_CAPABILITY * rag_cap,
                4,
            ),
            matched_docs_count=doc_hit_count,
            reason=f"top_doc={top_doc or 'none'}, hits={doc_hit_count}",
        )
    )

    rows.sort(key=lambda r: r.total_score, reverse=True)
    best = rows[0]
    selected = best.agent_id if best.total_score >= SPECIALIST_THRESHOLD else "rag"

    # Compound queries with multiple sub-questions route to RagAgent's Tool Planner + Multi-Hop pool
    from app import config as app_config
    from app.agents.query_understanding import decompose_query

    if app_config.TOOL_PLANNER and selected != "rag" and len(decompose_query(query)) >= 2:
        selected = "rag"

    LOGGER.info(
        "Retrieval Evaluation Matrix selected '%s' (score=%.4f, reason=%s) for query: %s",
        selected,
        best.total_score,
        best.reason,
        query,
    )

    return {
        "selected_agent": selected,
        "selected_score": best.total_score,
        "matrix": [r.to_dict() for r in rows],
    }
