from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.agents.query_understanding import (
    decompose_query,
    detect_aggregation_intent,
    expand_domain_acronyms,
)
from app.services import rag_service

LOGGER = logging.getLogger(__name__)

_EMAIL_NEED_RE = re.compile(r"\b(email|e-mail|mail\s*id|contact)\b", re.IGNORECASE)
_ROOM_NEED_RE = re.compile(r"\b(office|room|cabin|address|location|block|where)\b", re.IGNORECASE)
_ADMISSION_NEED_RE = re.compile(r"\b(ways?|admission|admit|apply|routes?)\b", re.IGNORECASE)
_CUTOFF_NEED_RE = re.compile(r"\b(cutoff|cutoffs|closing\s+rank|opening\s+rank)\b", re.IGNORECASE)
_SCHOLARSHIP_NEED_RE = re.compile(r"\b(scholarship|fellowship|financial\s+support)\b", re.IGNORECASE)
_PERSON_NAME_RE = re.compile(
    r"\b(?:Prof\.?\s*(?:\(Dr\.?\)\s*)?|Dr\.?\s+|Mr\.?\s+|Smt\.?\s+|Ms\.?\s+)"
    r"([A-Z][a-zA-Z.]+(?:\s+[A-Z][a-zA-Z.]+){0,3})"
)


@dataclass
class EvidenceRecord:
    sub_question: str
    source_type: str  # "rag" or "tool"
    source_id: str
    source_title: str
    text: str
    score: float = 0.0
    hop: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_doc: Optional[Dict[str, Any]] = None


class EvidencePool:
    """Pools normalized RAG and tool evidence across hops, deduped and tracked per sub-question."""

    def __init__(self, sub_questions: Sequence[str]) -> None:
        self.sub_questions: List[str] = [sq.strip() for sq in sub_questions if sq and sq.strip()]
        self.by_subq: Dict[str, List[EvidenceRecord]] = {sq: [] for sq in self.sub_questions}
        self._seen_keys: set[str] = set()
        self._seen_fps: set[str] = set()
        self.hops_used: int = 1
        self.llm_calls: int = 0
        self.discovered_entities: List[str] = []

    def add_rag_docs(self, sub_question: str, docs: Sequence[Dict[str, Any]], hop: int) -> int:
        if sub_question not in self.by_subq:
            self.by_subq[sub_question] = []
            self.sub_questions.append(sub_question)

        added = 0
        for rank, doc in enumerate(docs):
            doc_id = str(doc.get("id") or "")
            text = (doc.get("text") or "").strip()
            fp = re.sub(r"\s+", " ", text[:220].lower()).strip()
            if (doc_id and doc_id in self._seen_keys) or (fp and fp in self._seen_fps):
                continue
            if doc_id:
                self._seen_keys.add(doc_id)
            if fp:
                self._seen_fps.add(fp)

            meta = doc.get("metadata") or {}
            title = str(meta.get("document_title") or meta.get("source_path") or doc_id or "document")
            dist = doc.get("distance")
            score = max(0.0, 1.5 - float(dist)) if dist is not None else max(0.1, 1.0 / (rank + 1))

            rec = EvidenceRecord(
                sub_question=sub_question,
                source_type="rag",
                source_id=doc_id or title,
                source_title=title,
                text=text,
                score=score,
                hop=hop,
                metadata=meta,
                raw_doc=doc,
            )
            self.by_subq[sub_question].append(rec)
            added += 1

            # Track person entities discovered in hop 1 for dependent follow-up hops
            for m in _PERSON_NAME_RE.findall(text[:600]):
                clean_name = m.strip(" .,")
                if len(clean_name.split()) >= 1 and clean_name not in self.discovered_entities:
                    self.discovered_entities.append(clean_name)

        return added

    def add_tool_record(
        self,
        sub_question: str,
        tool_name: str,
        text: str,
        score: float = 1.2,
        hop: int = 1,
    ) -> None:
        if sub_question not in self.by_subq:
            self.by_subq[sub_question] = []
            self.sub_questions.append(sub_question)
        self.by_subq[sub_question].append(
            EvidenceRecord(
                sub_question=sub_question,
                source_type="tool",
                source_id=f"tool:{tool_name}",
                source_title=tool_name,
                text=text.strip(),
                score=score,
                hop=hop,
            )
        )

    def all_rag_docs(self) -> List[Dict[str, Any]]:
        docs: List[Dict[str, Any]] = []
        for sq in self.sub_questions:
            for rec in self.by_subq.get(sq, []):
                if rec.source_type == "rag" and rec.raw_doc is not None:
                    docs.append(rec.raw_doc)
        return docs

    def all_records(self) -> List[EvidenceRecord]:
        out: List[EvidenceRecord] = []
        for sq in self.sub_questions:
            out.extend(self.by_subq.get(sq, []))
        return out


def _subq_missing_gap(subq: str, records: Sequence[EvidenceRecord], discovered_entities: Sequence[str]) -> Optional[str]:
    """Cheap heuristic sufficiency check per sub-question; returns a gap query if missing info."""
    if not records:
        return expand_domain_acronyms(subq)

    joined = "\n".join(r.text for r in records)
    joined_lower = joined.lower()

    if _ADMISSION_NEED_RE.search(subq) and ("btech" in subq.lower() or "mnc" in subq.lower() or "evd" in subq.lower()):
        has_jee = "jee" in joined_lower
        has_acpc = "acpc" in joined_lower
        has_dafs = "dafs" in joined_lower or ("nri" in joined_lower and "80 percentile" in joined_lower)
        if not (has_jee and has_acpc and has_dafs):
            return "B.Tech admission selection criteria All India JEE Main Gujarat ACPC NRI Foreign DAFS eligibility"

    if _ROOM_NEED_RE.search(subq):
        has_room = bool(re.search(r"(?:fb-\d|address:|room|block|first floor|#\s*\d{3,4})", joined_lower))
        if not has_room and discovered_entities:
            return f"{discovered_entities[0]} office address room FB block faculty profile"

    if _EMAIL_NEED_RE.search(subq):
        has_email = ("@" in joined_lower) or ("[at]" in joined_lower)
        if not has_email:
            ent = discovered_entities[0] if discovered_entities else subq
            return f"{ent} email address dau.ac.in"

    if _SCHOLARSHIP_NEED_RE.search(subq) and not ("merit-cum-means" in joined_lower or "8.5" in joined_lower or "dafs" in joined_lower):
        return f"B.Tech Merit and Merit-cum-Means Scholarships eligibility SPI income criteria {subq}"

    if _CUTOFF_NEED_RE.search(subq) and "cutoff" not in joined_lower and "rank" not in joined_lower:
        return f"B.Tech JEE Main ACPC rank cutoff opening closing {subq}"

    return None


def _llm_gap_check(query: str, pool: EvidencePool) -> Optional[str]:
    """Optional cheap LLM sufficiency check only when heuristics are ambiguous."""
    try:
        from app.services.rag_service import (
            _completion_kwargs,
            _get_generation_model,
            _get_openai_client,
            _strip_think_tags,
        )

        client = _get_openai_client()
        model = _get_generation_model()
        snippets = "\n".join(
            f"- [{r.source_title}] {r.text[:220].replace(chr(10), ' ')}"
            for r in pool.all_records()[:6]
        )
        msgs = [
            {
                "role": "system",
                "content": (
                    "Check if the retrieved snippets contain enough information to answer every part of the question. "
                    "Reply ONLY 'SUFFICIENT' or 'MISSING: <short 5-10 word search query for the missing fact>'."
                ),
            },
            {"role": "user", "content": f"Question: {query}\n\nSnippets:\n{snippets}"},
        ]
        resp = client.chat.completions.create(
            **_completion_kwargs(model, msgs, stream=False),
            temperature=0.0,
            max_tokens=40,
            timeout=5,
        )
        pool.llm_calls += 1
        out = _strip_think_tags(resp.choices[0].message.content or "")
        if out.upper().startswith("MISSING:"):
            gap = out.split(":", 1)[1].strip()
            return expand_domain_acronyms(gap) if gap else None
    except Exception as exc:
        LOGGER.debug("LLM sufficiency check skipped (%s)", exc)
    return None


def run_multihop_retrieval(
    query: str,
    initial_state: Dict[str, Any],
    top_k: int = 5,
    rerank: bool = False,
    collection_name: str = rag_service.CHROMA_COLLECTION_NAME,
    max_hops: int = 3,
    use_llm_check: bool = False,
) -> Tuple[EvidencePool, Dict[str, Any]]:
    """
    Bounded multi-hop retrieval loop (max_hops=3):
    Hop 1 -> sufficiency check -> follow-up gap query using discovered entities -> retrieve -> merge.
    Stops early when all sub-questions are satisfied or a hop adds no new relevant chunks.
    """
    sub_qs = decompose_query(query)
    if not sub_qs:
        sub_qs = [query]

    pool = EvidencePool(sub_qs)
    initial_docs = initial_state.get("retrieved_documents") or []
    # Seed hop 1 into the pool
    pool.add_rag_docs(sub_qs[0], initial_docs, hop=1)

    is_agg = detect_aggregation_intent(query)
    hop_top_k = max(top_k, 9) if is_agg else max(top_k, 5)
    max_per_src = 4 if is_agg else 2

    for hop in range(2, max_hops + 1):
        gaps: List[Tuple[str, str]] = []
        for sq in pool.sub_questions:
            # Check sufficiency against the pooled evidence so cross-subq entity attributes are seen
            gap = _subq_missing_gap(sq, pool.all_records(), pool.discovered_entities)
            if gap:
                gaps.append((sq, gap))

        if not gaps and use_llm_check:
            dists = [float(d["distance"]) for d in initial_docs if d.get("distance") is not None]
            if not dists or min(dists) >= 0.78:
                llm_gap = _llm_gap_check(query, pool)
                if llm_gap:
                    gaps.append((query, llm_gap))

        if not gaps:
            break

        added_this_hop = 0
        for sq, gap_q in gaps[:3]:
            hop_state = rag_service._prepare_state(
                query=gap_q,
                top_k=4,
                rerank=rerank,
                collection_name=collection_name,
                max_per_source=2,
            )
            hop_docs = hop_state.get("retrieved_documents") or []
            added_this_hop += pool.add_rag_docs(sq, hop_docs, hop=hop)

        if added_this_hop == 0:
            break
        pool.hops_used = hop

    if pool.hops_used == 1 and initial_state.get("context"):
        return pool, {**initial_state, "hops_used": 1, "llm_calls": pool.llm_calls}

    # Prioritize top-2 hits from later hops alongside top-2 from hop 1 so discovered entities are never buried
    hop1_docs = [r.raw_doc for r in pool.all_records() if r.source_type == "rag" and r.raw_doc is not None and r.hop == 1]
    later_docs = [r.raw_doc for r in pool.all_records() if r.source_type == "rag" and r.raw_doc is not None and r.hop >= 2]
    interleaved = hop1_docs[:3] + later_docs[:4] + hop1_docs[3:] + later_docs[4:]
    final_limit = max(hop_top_k, 8) if is_agg or pool.hops_used > 1 else hop_top_k
    merged_docs = rag_service._diversify_documents(
        interleaved,
        limit=final_limit,
        max_per_source=max_per_src,
    )[:final_limit]

    merged_docs = rag_service._inject_authority_docs(
        query=query,
        retrieved_documents=merged_docs,
        top_k=len(merged_docs),
        collection_name=collection_name,
    )
    merged_docs = rag_service._expand_short_or_list_chunks(
        query=query,
        retrieved_documents=merged_docs,
        collection_name=collection_name,
    )
    context = rag_service._format_context(merged_docs)
    auth_note = rag_service.format_authority_directory_note(query)
    if auth_note and context:
        context = f"{auth_note}\n\n---\n\n{context}"

    final_state = {
        **initial_state,
        "retrieved_documents": merged_docs,
        "context": context,
        "hops_used": pool.hops_used,
        "llm_calls": pool.llm_calls,
    }
    return pool, final_state
