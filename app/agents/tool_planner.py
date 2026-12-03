from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from app.agents.query_understanding import decompose_query, expand_domain_acronyms
from app.agents.tools.academic_tools import search_course_catalog
from app.agents.tools.admin_tools import (
    build_application_template,
    detect_application_type,
    search_admin_procedures,
)
from app.agents.tools.calendar_tools import extract_academic_deadlines
from app.agents.tools.faculty_tools import search_faculty_profiles
from app.agents.tools.grade_tools import calculate_spi_cpi, parse_grade_simulation_query
from app.agents.tools.placement_tools import (
    evaluate_placement_rules,
    extract_placement_parameters,
    search_placement_docs,
)
from app.agents.tools.sbg_events_tool import get_sbg_events
from app.services import rag_service
from app.services.guardrails import sanitize_tool_output, validate_tool_call
from app.services.multihop import EvidencePool

LOGGER = logging.getLogger(__name__)

VALID_SOURCES: Set[str] = {
    "rag_search",
    "calculate_spi_cpi",
    "evaluate_placement_rules",
    "search_course_catalog",
    "search_faculty_profiles",
    "search_admin_procedures",
    "extract_academic_deadlines",
    "get_sbg_events",
    "search_placement_docs",
}

_TOOL_CUE_RE = re.compile(
    r"\b(?:spi|cpi|grade|lpa|dream\s+company|switch|reject(?:ed|ion)|faculty|professor|prof\.?|"
    r"sbg|upcoming\s+event|fest|deadline|calendar|bonafide|certificate|application\s+type|"
    r"(?:cs|it|sc|el|hm|ct|pc|mc)\d{3})\b",
    re.IGNORECASE,
)
_POLICY_NO_EVENTS_RE = re.compile(r"\b(?:fine|late\s+registration|penalty|policy|rules?|regulation)\b", re.IGNORECASE)


def _exec_calculate_spi_cpi(query: str) -> str:
    parsed = parse_grade_simulation_query(query)
    courses = parsed.get("courses") or []
    if not courses:
        return "No grade/credit pairs parsed for SPI/CPI calculation."
    res = calculate_spi_cpi(
        courses=courses,
        current_cpi=parsed.get("current_cpi"),
        completed_credits=parsed.get("completed_credits"),
    )
    return json.dumps(res, ensure_ascii=False)


def _exec_evaluate_placement_rules(query: str) -> str:
    params = extract_placement_parameters(query)
    res = evaluate_placement_rules(**params)
    return json.dumps(res, ensure_ascii=False)


def _exec_search_course_catalog(query: str) -> str:
    hits = search_course_catalog(query, max_results=3)
    return "\n\n".join(
        f"[{h.get('course_code', '')} - {h.get('source', '')}]\n{h.get('snippet', '')}"
        for h in hits
    ) or "No matching course catalog entries found."


def _exec_search_faculty_profiles(query: str) -> str:
    hits = search_faculty_profiles(query, top_n=4)
    return "\n\n".join(
        f"[{h.get('name', '')} | {h.get('email', '')} | {h.get('source', '')}]\n"
        f"Specialization: {h.get('specialization', '')}\n{h.get('bio', '')[:250]}"
        for h in hits
    ) or "No matching faculty profiles found."


def _exec_search_admin_procedures(query: str) -> str:
    app_type = detect_application_type(query)
    template = build_application_template(app_type) if app_type else ""
    hits = search_admin_procedures(query, max_results=3)
    doc_txt = "\n\n".join(
        f"[{h.get('source', '')}]\n{h.get('snippet', '')}" for h in hits
    )
    parts = [p for p in [f"Application Type: {app_type}\n{template}" if template else "", doc_txt] if p]
    return "\n\n".join(parts) or "No matching administrative procedure found."


def _exec_extract_academic_deadlines(_query: str) -> str:
    deadlines = extract_academic_deadlines(max_docs=4)
    return "\n".join(
        f"- {d.get('date', '')}: {d.get('title', '')} ({d.get('source', '')})"
        for d in deadlines
    ) or "No academic deadlines extracted."


def _exec_get_sbg_events(query: str) -> str:
    try:
        return str(get_sbg_events.invoke({"query": query}))
    except Exception:
        return str(get_sbg_events(query))


def _exec_search_placement_docs(query: str) -> str:
    hits = search_placement_docs(query, max_results=3)
    return "\n\n".join(
        f"[{h.get('source', '')}]\n{h.get('snippet', '')}" for h in hits
    ) or "No matching placement documents found."


TOOL_REGISTRY: Dict[str, Callable[[str], str]] = {
    "calculate_spi_cpi": _exec_calculate_spi_cpi,
    "evaluate_placement_rules": _exec_evaluate_placement_rules,
    "search_course_catalog": _exec_search_course_catalog,
    "search_faculty_profiles": _exec_search_faculty_profiles,
    "search_admin_procedures": _exec_search_admin_procedures,
    "extract_academic_deadlines": _exec_extract_academic_deadlines,
    "get_sbg_events": _exec_get_sbg_events,
    "search_placement_docs": _exec_search_placement_docs,
}


def validate_plan(plan: Any) -> Optional[List[Dict[str, Any]]]:
    """Validate planner JSON schema: list of step dicts with valid source and dependencies."""
    if not isinstance(plan, list) or not plan:
        return None
    validated: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    for idx, step in enumerate(plan[:5], start=1):
        if not isinstance(step, dict):
            return None
        sid = str(step.get("id") or f"s{idx}")
        sub_q = str(step.get("sub_question") or step.get("query") or "").strip()
        source = str(step.get("source") or "rag_search").strip()
        q = str(step.get("query") or sub_q).strip()
        deps = step.get("depends_on") or []
        if not sub_q or source not in VALID_SOURCES or not isinstance(deps, list):
            return None
        seen_ids.add(sid)
        validated.append(
            {
                "id": sid,
                "sub_question": sub_q,
                "source": source,
                "query": q,
                "depends_on": [str(d) for d in deps],
            }
        )
    # Reject unknown or self-referential dependencies
    for st in validated:
        for d in st["depends_on"]:
            if d not in seen_ids or d == st["id"]:
                st["depends_on"] = []
    return validated


def _deterministic_tool_plan(query: str) -> List[Dict[str, Any]]:
    """Fast deterministic planner covering multi-tool and dependent sub-questions."""
    sub_qs = decompose_query(query) or [query]
    steps: List[Dict[str, Any]] = []
    spi_step_id: Optional[str] = None

    for idx, sq in enumerate(sub_qs, start=1):
        sid = f"s{idx}"
        sq_l = sq.lower()
        chosen = "rag_search"
        deps: List[str] = []

        if re.search(r"\b(spi|cpi)\b", sq_l) and re.search(r"\b(credit|aa|ab|bb|bc|cc|cd|dd)\b", sq_l):
            chosen = "calculate_spi_cpi"
            spi_step_id = sid
        elif re.search(r"\b(lpa|dream\s+company|switch|reject(?:ed|ion)|upgrade)\b", sq_l) and re.search(r"\b(\d+(?:\.\d+)?\s*lpa|reject|offer)\b", sq_l):
            chosen = "evaluate_placement_rules"
        elif re.search(r"\b(?:cs|it|sc|el|hm|ct|pc|mc)\d{3}\b", sq_l):
            chosen = "search_course_catalog"
        elif re.search(r"\b(faculty|professor|prof\.?)\b", sq_l) and re.search(r"\b(vlsi|computer\s+vision|working|research|find)\b", sq_l):
            chosen = "search_faculty_profiles"
        elif re.search(r"\b(bonafide|application\s+type|certificate)\b", sq_l):
            chosen = "search_admin_procedures"
        elif re.search(r"\b(deadline|deadlines)\b", sq_l) and not _POLICY_NO_EVENTS_RE.search(sq_l):
            chosen = "extract_academic_deadlines"
        elif re.search(r"\b(sbg\s+events?|upcoming\s+events?)\b", sq_l) and not _POLICY_NO_EVENTS_RE.search(sq_l):
            chosen = "get_sbg_events"

        if chosen == "rag_search" and spi_step_id and re.search(r"\b(that\s+spi|scholarship|meet)\b", sq_l):
            deps = [spi_step_id]

        steps.append(
            {
                "id": sid,
                "sub_question": sq,
                "source": chosen,
                "query": sq,
                "depends_on": deps,
            }
        )

    # Also ensure policy/RAG context accompanies tool queries when documents are needed
    if not any(s["source"] == "rag_search" for s in steps):
        steps.append(
            {
                "id": f"s{len(steps)+1}",
                "sub_question": query,
                "source": "rag_search",
                "query": query,
                "depends_on": [s["id"] for s in steps if s["source"] == "calculate_spi_cpi"]
                if re.search(r"\b(scholarship|merit)\b", query, re.IGNORECASE)
                else [],
            }
        )

    return steps


def plan_query(query: str, use_llm: bool = False) -> Tuple[List[Dict[str, Any]], int]:
    """
    Build an execution plan for query:
    - Fast path for plain RAG queries (0 LLM calls).
    - Deterministic + optional LLM JSON planner (retries once on invalid JSON, falls back to RAG).
    Returns (plan_steps, llm_calls_used).
    """
    if not query or not _TOOL_CUE_RE.search(query):
        return ([{"id": "s1", "sub_question": query, "source": "rag_search", "query": query, "depends_on": []}], 0)

    det_plan = _deterministic_tool_plan(query)
    if not use_llm:
        return det_plan, 0

    llm_calls = 0
    try:
        from app.services.rag_service import (
            _completion_kwargs,
            _get_generation_model,
            _get_openai_client,
            _strip_think_tags,
        )

        client = _get_openai_client()
        model = _get_generation_model()
        sys_msg = (
            "Output ONLY valid JSON: a list of step objects "
            "[{\"id\":\"s1\",\"sub_question\":\"...\",\"source\":\"rag_search|calculate_spi_cpi|evaluate_placement_rules|"
            "search_course_catalog|search_faculty_profiles|search_admin_procedures|extract_academic_deadlines|"
            "get_sbg_events|search_placement_docs\",\"query\":\"...\",\"depends_on\":[]}]."
        )
        for attempt in range(2):
            msgs = [
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": query if attempt == 0 else f"Return ONLY valid JSON array for: {query}"},
            ]
            resp = client.chat.completions.create(
                **_completion_kwargs(model, msgs, stream=False),
                temperature=0.0,
                max_tokens=240,
                timeout=6,
            )
            llm_calls += 1
            raw = _strip_think_tags(resp.choices[0].message.content or "")
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
            try:
                parsed = json.loads(raw)
                valid = validate_plan(parsed)
                if valid:
                    return valid, llm_calls
            except json.JSONDecodeError:
                continue
    except Exception as exc:
        LOGGER.debug("LLM tool planner failed; falling back to deterministic/RAG plan: %s", exc)

    return det_plan, llm_calls


def execute_tool_plan(
    query: str,
    plan: Sequence[Dict[str, Any]],
    top_k: int = 5,
    rerank: bool = False,
    collection_name: str = rag_service.CHROMA_COLLECTION_NAME,
    tool_timeout: float = 5.0,
) -> Tuple[EvidencePool, Dict[str, Any]]:
    """
    Execute independent steps in parallel and dependent steps sequentially, isolating tool failures.
    Normalizes all RAG chunks and tool outputs into one EvidencePool.
    """
    pool = EvidencePool([s["sub_question"] for s in plan])
    step_outputs: Dict[str, str] = {}
    tools_called: List[str] = []
    rerank_flags: List[bool] = []
    rag_docs_all: List[Dict[str, Any]] = []

    def _run_step(step: Dict[str, Any]) -> Tuple[str, str, List[Dict[str, Any]], Optional[str]]:
        src = step["source"]
        q_in = step["query"]
        for dep_id in step.get("depends_on") or []:
            dep_out = step_outputs.get(dep_id, "")
            if dep_out:
                q_in = f"{q_in} ({dep_out[:120]})"

        if src == "rag_search":
            st = rag_service._prepare_state(
                query=expand_domain_acronyms(q_in),
                top_k=top_k,
                rerank=rerank,
                collection_name=collection_name,
            )
            rerank_flags.append(bool(st.get("rerank_applied", False)))
            return step["id"], "rag", st.get("retrieved_documents") or [], None

        fn = TOOL_REGISTRY.get(src)
        if fn is None:
            return step["id"], "error", [], f"Unknown tool {src}"
        tg = validate_tool_call(src, q_in, calls_so_far=len(tools_called))
        if not tg.allowed:
            return step["id"], src, [], f"[TOOL_BLOCKED: {tg.refusal_message}]"
        try:
            with ThreadPoolExecutor(max_workers=1) as ex:
                fut = ex.submit(fn, tg.sanitized_text)
                out = fut.result(timeout=tool_timeout)
            return step["id"], src, [], sanitize_tool_output(src, out)
        except FuturesTimeoutError:
            return step["id"], src, [], f"[TOOL_ERROR: {src} timed out after {tool_timeout}s; this part could not be retrieved]"
        except Exception as exc:
            return step["id"], src, [], f"[TOOL_ERROR: {src} failed ({exc}); this part could not be retrieved]"

    independent = [s for s in plan if not s.get("depends_on")]
    dependent = [s for s in plan if s.get("depends_on")]

    # Execute independent steps in parallel
    ind_results: List[Tuple[Dict[str, Any], Tuple[str, str, List[Dict[str, Any]], Optional[str]]]] = []
    if len(independent) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(independent))) as executor:
            futs = [(st, executor.submit(_run_step, st)) for st in independent]
            for st, fut in futs:
                try:
                    ind_results.append((st, fut.result(timeout=tool_timeout + 3.0)))
                except Exception as exc:
                    ind_results.append((st, (st["id"], st["source"], [], f"[TOOL_ERROR: {st['source']} failed ({exc})]")))
    else:
        for st in independent:
            ind_results.append((st, _run_step(st)))

    for st, (sid, kind, docs, tool_text) in ind_results:
        if kind == "rag":
            pool.add_rag_docs(st["sub_question"], docs, hop=1)
            rag_docs_all.extend(docs)
            step_outputs[sid] = " ".join((d.get("text") or "")[:120] for d in docs[:2])
        else:
            tools_called.append(st["source"])
            pool.add_tool_record(st["sub_question"], st["source"], tool_text or "")
            step_outputs[sid] = tool_text or ""

    # Execute dependent steps sequentially
    for st in dependent:
        sid, kind, docs, tool_text = _run_step(st)
        if kind == "rag":
            pool.add_rag_docs(st["sub_question"], docs, hop=2)
            rag_docs_all.extend(docs)
            pool.hops_used = max(pool.hops_used, 2)
        else:
            tools_called.append(st["source"])
            pool.add_tool_record(st["sub_question"], st["source"], tool_text or "", hop=2)
            pool.hops_used = max(pool.hops_used, 2)
        step_outputs[sid] = tool_text or ""

    merged_docs = rag_service._diversify_documents(rag_docs_all, limit=max(top_k, 6), max_per_source=2)
    merged_docs = rag_service._inject_authority_docs(query, merged_docs, len(merged_docs), collection_name)
    merged_docs = rag_service._expand_short_or_list_chunks(query, merged_docs, collection_name)

    state_out = {
        "query": query,
        "rewritten_query": " | ".join(s["query"] for s in plan),
        "retrieved_documents": merged_docs,
        "context": format_evidence_pool(pool),
        "evidence_pool": pool,
        "tools_called": tools_called,
        "hops_used": pool.hops_used,
        "llm_calls": pool.llm_calls,
        "rerank_applied": any(rerank_flags),
    }
    return pool, state_out


def format_evidence_pool(pool: EvidencePool, max_chars: int = 12800) -> str:
    """Format pooled evidence grouped by sub-question, ranked, with real document filenames."""
    sections: List[str] = []
    total_chars = 0
    for sq in pool.sub_questions:
        recs = sorted(pool.by_subq.get(sq, []), key=lambda r: r.score, reverse=True)
        if not recs:
            continue
        lines = [f"### Sub-question: {sq}"]
        for rec in recs:
            tag = f"[Tool: {rec.source_title}]" if rec.source_type == "tool" else f"[Document: {rec.source_title}]"
            block = f"{tag}\n{rec.text}"
            if total_chars + len(block) > max_chars and sections:
                break
            lines.append(block)
            total_chars += len(block) + 4
        sections.append("\n\n".join(lines))
    return "\n\n---\n\n".join(sections)
