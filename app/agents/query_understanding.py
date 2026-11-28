from __future__ import annotations

import logging
import re
from typing import Dict, List, Tuple

LOGGER = logging.getLogger(__name__)

# Expanded pronoun & implicit-reference detector for follow-up queries (fixes his/her/him/he/she/one gaps)
_PRONOUN_PATTERN = re.compile(
    r"\b(it|its|this|that|these|those|they|them|their|theirs|he|him|his|she|her|hers|"
    r"one|same|here|there|above|such|"
    r"the\s+(?:program|course|subject|fest|club|event|committee|fee|eligibility|"
    r"fellowship|company|professor|prof|dean|director|policy|role))\b",
    re.IGNORECASE,
)

# High-precision DA-IICT domain acronym & institutional disambiguation expansions
_ACRONYM_EXPANSIONS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bdean[\s\-\(\)]*ap\b", re.IGNORECASE), "Dean (Academic Programs) Dean AP"),
    (re.compile(r"\bdean[\s\-\(\)]*r\b", re.IGNORECASE), "Dean (Research)"),
    (re.compile(r"\bdean[\s\-\(\)]*f\b", re.IGNORECASE), "Dean (Faculty)"),
    (re.compile(r"\bmnc\b", re.IGNORECASE), "Mathematics and Computing (MnC)"),
    (re.compile(r"\bevd\b", re.IGNORECASE), "Electronics and VLSI Design (EVD)"),
    (re.compile(r"\bict[\s\-]*cs\b|\bhonours\s+ict\b", re.IGNORECASE), "B.Tech. (Honours) in ICT with minor in Computational Science"),
    (re.compile(r"\bict\b", re.IGNORECASE), "Information and Communication Technology (ICT)"),
    (re.compile(r"\bsot\b", re.IGNORECASE), "School of Technology (SoT)"),
    (re.compile(r"\bsol\b", re.IGNORECASE), "School of Law (SoL)"),
    (re.compile(r"\bpgpc\b", re.IGNORECASE), "Postgraduate Programme Committee (PGPC)"),
    (re.compile(r"\bugpc\b", re.IGNORECASE), "Undergraduate Programme Committee (UGPC)"),
    (re.compile(r"\bdafs\b", re.IGNORECASE), "Direct Admission of Foreign and NRI Students (DAFS)"),
    (re.compile(r"\bacpc\b", re.IGNORECASE), "Admission Committee for Professional Courses (ACPC) Gujarat Category"),
    (re.compile(r"\behc\b", re.IGNORECASE), "Electronics Hobby Club (EHC)"),
    (re.compile(r"\bbtp\b", re.IGNORECASE), "B.Tech Project (BTP)"),
    (re.compile(r"\bdac\b", re.IGNORECASE), "Disciplinary Action Committee (DAC)"),
    (re.compile(r"\bpiaac\b", re.IGNORECASE), "Placements and Internship Affairs Action Committee (PIAAC)"),
    (re.compile(r"\bsbg\b", re.IGNORECASE), "Student Body Government (SBG)"),
    (re.compile(r"\bmstc\b", re.IGNORECASE), "Microsoft Student Technical Club (MSTC)"),
    (re.compile(r"\bcins\b", re.IGNORECASE), "Cyber Information and Network Security Club (CINS)"),
]

_INSTITUTION_HINT_RE = re.compile(r"\b(?:da-?iict|daiict|dau|college|institute|university)\b", re.IGNORECASE)
_DIRECTOR_EXCLUSION_RE = re.compile(r"\b(?:school\s+of|film|movie|documentary|cinema|board\s+of)\b", re.IGNORECASE)


def expand_domain_acronyms(query: str) -> str:
    """Expand institutional abbreviations and disambiguate institute leadership roles for retrieval."""
    if not query:
        return query
    additions: List[str] = []
    q_lower = query.lower()
    for pat, expansion in _ACRONYM_EXPANSIONS:
        if pat.search(query) and expansion.lower() not in q_lower:
            additions.append(expansion)
    if (
        re.search(r"\bdirector\b", query, re.IGNORECASE)
        and not _DIRECTOR_EXCLUSION_RE.search(query)
        and not _INSTITUTION_HINT_RE.search(query)
    ):
        additions.append("Director of the college DA-IICT DAU")
    if not additions:
        return query
    return f"{query} ({' '.join(additions)})"


def rewrite_with_history(query: str, chat_history: List[Dict[str, str]]) -> str:
    """Resolve coreferences/pronouns in follow-up queries using recent conversation history."""
    if not chat_history or not query:
        return query

    if not _PRONOUN_PATTERN.search(query):
        return query

    try:
        from app.services.rag_service import (
            _completion_kwargs,
            _get_generation_model,
            _get_openai_client,
            _strip_think_tags,
        )

        client = _get_openai_client()
        model = _get_generation_model()
        recent_history = chat_history[-4:]
        history_text = "\n".join(
            f"{'User' if m.get('role') == 'user' else 'Assistant'}: {m.get('content', '')[:220]}"
            for m in recent_history
        )
        prompt = (
            "Given the following conversation history and a follow-up question, rewrite the follow-up "
            "question into a standalone, complete search query by replacing ALL pronouns and ambiguous references "
            "(e.g., 'his', 'her', 'it', 'its', 'one', 'they', 'that person', 'this program', 'this policy') with the exact "
            "person name, course code, club, or policy from the conversation history. "
            "Do NOT answer the question. Return ONLY the single rewritten standalone question.\n\n"
            f"Conversation History:\n{history_text}\n\n"
            f"Follow-up Question: {query}\n"
            "Standalone Question:"
        )
        kwargs = _completion_kwargs(model, [{"role": "user", "content": prompt}], stream=False)
        response = client.chat.completions.create(
            **kwargs,
            temperature=0.0,
            max_tokens=64,
            timeout=8,
        )
        rewritten = _strip_think_tags(response.choices[0].message.content or "").strip('"\'')
        if rewritten and len(rewritten) > 3 and not rewritten.lower().startswith("sorry"):
            LOGGER.info("Query rewritten: '%s' -> '%s'", query, rewritten)
            return rewritten
    except Exception as exc:
        LOGGER.warning("Query rewriting failed; falling back to original query: %s", exc)

    return query


_QUESTION_STARTER = re.compile(
    r"^\s*(?:who|what|when|where|which|how|tell|give|list|explain|describe|summarize)\b",
    re.IGNORECASE,
)


def decompose_query(query: str, max_subqueries: int = 4) -> List[str]:
    """
    Decompose compound/multi-part queries into 1-4 atomic retrieval sub-queries.
    Uses fast deterministic clause splitting first, with an LLM fallback for complex
    multi-part queries that do not split cleanly on punctuation/conjunctions.
    """
    q = (query or "").strip()
    if not q:
        return []

    # 1. Deterministic split on explicit multi-part boundaries
    # e.g., "also give...", "and also...", "; ", ", and <question/verb>", ", who is..."
    split_pat = re.compile(
        r"\s*(?:;\s*|\?\s+(?=[A-Za-z])|\band\s+also\b\s*|\balso\b\s+(?=(?:give|tell|explain|list|what|who|how|where|when)\b)|"
        r",\s*(?:and\s+)?(?=(?:who|what|when|where|which|how|tell|give|explain|list)\b)|"
        r"\s+\band\b\s+(?=(?:who|what|when|where|which|how|tell|give|explain|list)\b))",
        re.IGNORECASE,
    )
    raw_parts = [p.strip(" ,.?") for p in split_pat.split(q) if p and p.strip(" ,.?")]

    # Filter out trivial dangling stubs (e.g. "give the name of that person" -> drop or merge)
    clean_parts: List[str] = []
    for part in raw_parts:
        # Skip pure self-referential filler clauses like "give the name of that person"
        if re.fullmatch(r"(?:give|tell\s+me)\s+(?:the\s+)?name\s+of\s+(?:that|this)\s+person", part, re.IGNORECASE):
            continue
        if len(part.split()) >= 2:
            clean_parts.append(part)

    # Restore trailing context (e.g. "at DAU?") to earlier clauses if only the last clause had it
    if len(clean_parts) >= 2:
        last_part = clean_parts[-1]
        tail_match = re.search(r"\b(at\s+(?:DAU|DA-IICT)|in\s+placement)\s*$", last_part, re.IGNORECASE)
        if tail_match:
            suffix = tail_match.group(1)
            clean_parts = [
                p if suffix.lower() in p.lower() else f"{p} {suffix}"
                for p in clean_parts
            ]
        return clean_parts[:max_subqueries]

    # 2. If query is long/multi-part with 'and' connecting distinct clauses, try fast LLM decomposition
    words = q.split()
    has_compound_cue = (
        len(words) >= 12
        and (q.count(" and ") >= 1 or q.count(",") >= 1)
        and bool(re.search(r"\b(who|what|when|where|which|how|also|difference|both)\b", q, re.IGNORECASE))
    )
    if has_compound_cue:
        try:
            from app.services.rag_service import (
                _completion_kwargs,
                _get_generation_model,
                _get_openai_client,
                _strip_think_tags,
            )

            client = _get_openai_client()
            model = _get_generation_model()
            msgs = [
                {
                    "role": "system",
                    "content": (
                        "Split the user's question into 1 to 4 independent, short search sub-queries "
                        "(one per line, no numbering or bullets). If it is already a single topic, return just 1 line."
                    ),
                },
                {"role": "user", "content": q},
            ]
            resp = client.chat.completions.create(
                **_completion_kwargs(model, msgs, stream=False),
                temperature=0.0,
                max_tokens=120,
                timeout=6,
            )
            cleaned_out = _strip_think_tags(resp.choices[0].message.content or "")
            lines = [
                re.sub(r"^\s*[-*\d.)]+\s*", "", line).strip()
                for line in cleaned_out.splitlines()
            ]
            lines = [ln for ln in lines if len(ln.split()) >= 2]
            if 2 <= len(lines) <= max_subqueries:
                LOGGER.info("LLM decomposed query into %d sub-queries: %s", len(lines), lines)
                return lines
        except Exception as exc:
            LOGGER.debug("LLM query decomposition skipped (%s)", exc)

    return [q]


def rewrite_for_second_pass(query: str) -> str:
    """
    Generate a cleaner keyword-focused search query when the first retrieval pass
    returned low-confidence matches or a 'not found' answer.
    """
    if not query or not query.strip():
        return query
    try:
        from app.services.rag_service import (
            _completion_kwargs,
            _get_generation_model,
            _get_openai_client,
            _strip_think_tags,
        )

        client = _get_openai_client()
        model = _get_generation_model()
        msgs = [
            {
                "role": "system",
                "content": (
                    "Rewrite the user's question into a concise keyword-rich DA-IICT / DAU campus "
                    "document search query using full role titles, committee names, or policy names. "
                    "Return ONLY the search query."
                ),
            },
            {"role": "user", "content": query},
        ]
        resp = client.chat.completions.create(
            **_completion_kwargs(model, msgs, stream=False),
            temperature=0.0,
            max_tokens=48,
            timeout=6,
        )
        rewritten = _strip_think_tags(resp.choices[0].message.content or "").strip('"\'')
        if rewritten and len(rewritten) > 3:
            return expand_domain_acronyms(rewritten)
    except Exception as exc:
        LOGGER.debug("Second-pass query reformulation skipped (%s)", exc)
    return expand_domain_acronyms(query)


_AGGREGATION_INTENT_RE = re.compile(
    r"\b(ways?|types?|list\s+(?:all|every)?|all\s+\d+|different|criteria|steps?|rounds?|"
    r"components?|documents?\s+required|scholarships?\s+offered|programs?\s+offered|"
    r"in\s+detail|detailed|elaborate)\b",
    re.IGNORECASE,
)
_ADMISSION_WAYS_RE = re.compile(r"\b(?:admission|admit|apply|ways?\s+.*admission|get\s+admission)\b", re.IGNORECASE)
_VARIANT_PROMPT_VERSION = "v1"
_VARIANT_CACHE: Dict[Tuple[str, str], List[str]] = {}


def detect_aggregation_intent(query: str) -> bool:
    """Return True when the query asks for a list, multiple routes, criteria, or components."""
    return bool(query and _AGGREGATION_INTENT_RE.search(query))


def _keyword_variant(query: str) -> str:
    stop = {
        "what", "are", "the", "is", "how", "can", "one", "get", "in", "for", "of",
        "and", "or", "to", "a", "an", "all", "different", "tell", "me", "list",
        "give", "explain", "describe", "please", "do", "does", "there", "which",
    }
    words = [w for w in re.findall(r"[A-Za-z0-9\-]+", query) if w.lower() not in stop]
    return " ".join(words) if words else query


def generate_query_variants(query: str, max_variants: int = 4, use_llm: bool = True) -> List[str]:
    """
    Generate 1-4 retrieval variants for complex queries (canonical acronym-expanded,
    keyword-style BM25 query, decomposed sub-queries, and HyDE-lite paraphrase).
    Short single-intent queries take the fast path (no LLM call).
    """
    q = (query or "").strip()
    if not q:
        return []

    cache_key = (q, _VARIANT_PROMPT_VERSION)
    if cache_key in _VARIANT_CACHE:
        return list(_VARIANT_CACHE[cache_key])

    expanded = expand_domain_acronyms(q)
    sub_queries = decompose_query(q)
    is_agg = detect_aggregation_intent(q)
    word_count = len(q.split())

    # Fast path: short single-intent queries skip variant expansion LLM call
    if word_count <= 9 and len(sub_queries) <= 1 and not is_agg:
        variants = [expanded]
        _VARIANT_CACHE[cache_key] = variants
        return list(variants)

    variants: List[str] = [expanded]
    seen_lower = {expanded.lower()}

    def _add(v: str) -> None:
        clean = (v or "").strip()
        if clean and clean.lower() not in seen_lower and len(variants) < max_variants:
            seen_lower.add(clean.lower())
            variants.append(clean)

    # Variant 2: Decomposed sub-queries (e.g. MnC and EVD separately)
    for sq in sub_queries:
        _add(expand_domain_acronyms(sq))

    # Variant 3: Admission-route / domain HyDE-lite deterministic anchor when relevant
    if _ADMISSION_WAYS_RE.search(q):
        _add(f"{expanded} All India Category JEE Main Gujarat ACPC NRI Foreign DAFS eligibility selection criteria")
    else:
        _add(_keyword_variant(expanded))

    # Variant 4: Optional LLM HyDE-lite paraphrase only for complex queries still < max_variants
    if use_llm and len(variants) < max_variants and (word_count >= 11 or is_agg):
        try:
            from app.services.rag_service import (
                _completion_kwargs,
                _get_generation_model,
                _get_openai_client,
                _strip_think_tags,
            )

            client = _get_openai_client()
            model = _get_generation_model()
            msgs = [
                {
                    "role": "system",
                    "content": (
                        "Write one concise search query or hypothetical handbook sentence (<=22 words) "
                        "that would appear in a DA-IICT / DAU document answering the user's question."
                    ),
                },
                {"role": "user", "content": expanded},
            ]
            resp = client.chat.completions.create(
                **_completion_kwargs(model, msgs, stream=False),
                temperature=0.0,
                max_tokens=48,
                timeout=5,
            )
            hyde = _strip_think_tags(resp.choices[0].message.content or "").strip('"\'')
            _add(hyde)
        except Exception as exc:
            LOGGER.debug("Variant HyDE generation skipped (%s)", exc)

    _VARIANT_CACHE[cache_key] = variants[:max_variants]
    return list(_VARIANT_CACHE[cache_key])
