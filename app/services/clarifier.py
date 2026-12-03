from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from app.services.chunking import parse_frontmatter
from app.services.normalization import correct_query_typos, extract_query_entities

LOGGER = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[2]
CLARIFY_YAML_PATH = REPO_ROOT / "config" / "clarify.yaml"
DOCS_ROOT = REPO_ROOT / "db" / "document" / "daiict_document"

_ALL_ANY_RE = re.compile(r"^\s*(?:any|all|both|compare\s+all|doesn'?t\s+matter|either)\s*$", re.I)
_NEW_QUESTION_RE = re.compile(r"^\s*(?:who|what|when|where|how|why|can\s+i|is\s+there|tell\s+me)\b.*\?$", re.I)
_COURSE_CODE_RE = re.compile(r"\b[A-Z]{2,4}[- ]?\d{3}\b")


@lru_cache(maxsize=1)
def _load_clarify_config() -> Dict[str, Any]:
    if not CLARIFY_YAML_PATH.exists():
        return {"max_clarification_turns": 2, "word_ambiguities": {}, "intents": {}}
    with CLARIFY_YAML_PATH.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache(maxsize=1)
def _load_corpus_programmes() -> Dict[str, Dict[str, List[str]]]:
    """
    Build {doc_type: {level: [programmes...]}} from YAML front-matter in the corpus
    so clarification options reflect programmes that actually exist in the documents.
    """
    mapping: Dict[str, Dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    if not DOCS_ROOT.exists():
        return {}
    for p in DOCS_ROOT.rglob("*.md"):
        if not p.is_file() or p.name == "metadata_log.jsonl":
            continue
        try:
            head = p.read_text(encoding="utf-8", errors="ignore")[:1200]
        except OSError:
            continue
        fm, _ = parse_frontmatter(head)
        dtype = (fm.get("doc_type") or "general").strip()
        progs = [x.strip() for x in (fm.get("programme") or "ALL").split(";") if x.strip() and x.strip() != "ALL"]
        levels = [x.strip() for x in (fm.get("level") or "ALL").split(";") if x.strip() and x.strip() != "ALL"]
        for pr in progs:
            mapping[dtype]["ALL"].add(pr)
            for lv in levels:
                mapping[dtype][lv].add(pr)
    return {
        dt: {lv: sorted(ps) for lv, ps in lvs.items()}
        for dt, lvs in mapping.items()
    }


_PROG_DISPLAY: Dict[str, str] = {
    "M.Sc. IT": "M.Sc. IT",
    "M.Sc. DS": "M.Sc. Data Science",
    "M.Sc. AA": "M.Sc. Agriculture Analytics",
    "M.Tech ICT": "M.Tech ICT",
    "M.Des CD": "M.Des (Communication Design / IUxD)",
    "M.Des IUxD": "M.Des (Communication Design / IUxD)",
}


def _format_corpus_programmes(progs: List[str]) -> List[str]:
    out: List[str] = []
    for p in progs:
        disp = _PROG_DISPLAY.get(p, p)
        if disp not in out:
            out.append(disp)
    return out


def build_corpus_options(doc_type: str = "programme_overview", level: Optional[str] = None) -> List[str]:
    """Derive 2-5 numbered options + Other from actual corpus front-matter."""
    idx = _load_corpus_programmes()
    by_level = idx.get(doc_type) or idx.get("programme_overview") or {}
    if level and by_level.get(level):
        progs = _format_corpus_programmes(by_level[level])
    else:
        progs = _format_corpus_programmes(by_level.get("ALL") or [])

    if len(progs) > 5 and not level:
        return ["UG (B.Tech / BS-MS)", "PG (M.Sc. / M.Tech / M.Des)", "PhD", "Other"]
    if progs:
        return progs[:5] + ["Other"]
    return ["B.Tech ICT", "B.Tech MnC", "M.Sc. IT", "M.Sc. Data Science", "M.Tech ICT", "Other"]


def format_clarification_question(question: str, options: List[str]) -> str:
    numbered = "  ".join(
        f"{idx}) {opt}" if opt.lower() != "other" else f"{idx}) Other"
        for idx, opt in enumerate(options, start=1)
    )
    return f"{question}\n{numbered}"


def extract_session_slots(chat_history: List[Dict[str, str]]) -> Dict[str, Optional[str]]:
    """Recover programme, level, admission_category, academic_year from history (latest overrides)."""
    merged: Dict[str, Optional[str]] = {
        "programme": None,
        "level": None,
        "admission_category": None,
        "academic_year": None,
    }
    for msg in chat_history or []:
        if msg.get("role") != "user":
            continue
        ents = extract_query_entities(msg.get("content", ""))
        for k, v in ents.items():
            if v:
                merged[k] = v
    return merged


def count_clarification_turns(chat_history: List[Dict[str, str]]) -> int:
    count = 0
    for msg in chat_history or []:
        if msg.get("role") == "assistant" and "1)" in (msg.get("content") or "") and "2)" in (msg.get("content") or ""):
            count += 1
    return count


def merge_clarification_reply(chat_history: List[Dict[str, str]], latest_query: str) -> str:
    """
    If the previous assistant turn asked a clarifying question, merge the user's reply
    with the original user question (supports number, programme name, alias, 'any'/'all').
    If the user asks a completely new unrelated question, do not merge.
    """
    if not chat_history or len(chat_history) < 2:
        return latest_query
    last_assistant = chat_history[-1]
    if last_assistant.get("role") != "assistant":
        return latest_query
    asst_text = last_assistant.get("content") or ""
    if "1)" not in asst_text or "2)" not in asst_text:
        return latest_query

    reply = (latest_query or "").strip()
    if _NEW_QUESTION_RE.match(reply) and len(reply.split()) >= 4:
        return latest_query

    orig_user = ""
    for msg in reversed(chat_history[:-1]):
        if msg.get("role") == "user":
            orig_user = msg.get("content", "")
            break
    if not orig_user:
        return latest_query

    if _ALL_ANY_RE.match(reply):
        return f"{orig_user} (compare across all applicable programmes/years in a compact table)"

    m_num = re.fullmatch(r"(\d+)", reply)
    if m_num:
        choice = m_num.group(1)
        m_opt = re.search(rf"{choice}\)\s*([^\n]+?)(?=\s+\d+\)|$)", asst_text)
        if m_opt:
            reply = m_opt.group(1).strip()

    return f"{orig_user} ({reply})"


def _llm_slot_check(query: str, slots: Dict[str, Optional[str]]) -> Optional[Dict[str, Any]]:
    """
    Layer (b): Cheap LLM intent-and-slot check (temp=0, max_tokens=120, JSON)
    used only when Layer (a) rules do not decide.
    """
    try:
        from app.services.rag_service import (
            _completion_kwargs,
            _get_generation_model,
            _get_openai_client,
            _strip_think_tags,
        )

        client = _get_openai_client()
        model = _get_generation_model()
        prompt = (
            "Classify whether this DA-IICT / DAU student query is specific enough to retrieve and answer directly, "
            "or needs clarification (missing programme, level, category, year, or ambiguous term). "
            "Universal questions (bonafide, ID card, wifi, library timings, director/dean name, campus rules) are specific_enough=true.\n"
            "Return ONLY valid JSON: "
            '{"intent":"...","slots_present":[],"slots_missing":[],"ambiguous_terms":[],"is_specific_enough":true}\n\n'
            f"Known session slots: {json.dumps(slots)}\n"
            f"Query: {query}"
        )
        kwargs = _completion_kwargs(model, [{"role": "user", "content": prompt}], stream=False)
        resp = client.chat.completions.create(
            **kwargs,
            temperature=0.0,
            max_tokens=120,
            timeout=8,
        )
        raw = _strip_think_tags(resp.choices[0].message.content or "")
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
    except Exception as exc:
        LOGGER.debug("LLM slot check skipped: %s", exc)
    return None


def check_clarification_needed(
    query: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    enabled: bool = True,
    use_llm: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    3-layer clarification check (Layers a & b; Layer c runs post-retrieval via check_retrieval_spread).
    Returns None if clear, or {"question": str, "reason": str, "options": list[str]}.
    """
    if not enabled or not query or not query.strip():
        return None
    query = correct_query_typos(query)
    if _COURSE_CODE_RE.search(query):
        return None

    cfg = _load_clarify_config()
    max_turns = int(cfg.get("max_clarification_turns", 2))
    if chat_history and count_clarification_turns(chat_history) >= max_turns:
        return None
    if _ALL_ANY_RE.match(query.strip()):
        return None

    # Universal / generic office queries never ask
    univ_pat = (cfg.get("universal_no_clarify") or {}).get("pattern")
    if univ_pat and re.search(univ_pat, query, re.I):
        return None

    session_slots = extract_session_slots(chat_history or [])
    current_slots = extract_query_entities(query)
    slots = {k: current_slots.get(k) or session_slots.get(k) for k in session_slots}

    # Layer (a1): Word-level / bare-phrase ambiguities
    for amb_name, spec in (cfg.get("word_ambiguities") or {}).items():
        pat = spec.get("pattern")
        excl = spec.get("exclude_pattern")
        if pat and re.search(pat, query, re.I):
            if excl and re.search(excl, query, re.I):
                continue
            if amb_name in {"scholarship_scope", "fees_type"} and (slots.get("programme") or slots.get("level")):
                continue
            opts = list(spec.get("options") or [])
            return {
                "reason": f"word_ambiguity:{amb_name}",
                "question": format_clarification_question(spec["question"], opts),
                "options": opts,
            }

    # Layer (a2): Intent-to-required-slots with corpus-derived options
    for intent_name, spec in (cfg.get("intents") or {}).items():
        pat = spec.get("pattern")
        excl = spec.get("exclude_pattern")
        req_slots = spec.get("required_slots") or []
        if not pat or not req_slots:
            continue
        if re.search(pat, query, re.I):
            if excl and re.search(excl, query, re.I):
                continue
            missing = [s for s in req_slots if not slots.get(s)]
            if intent_name == "electives_branch":
                missing = ["programme"]
            if missing:
                if intent_name == "fees" and slots.get("programme") and not re.search(r"\bfee\s+structure\b", query, re.I):
                    continue
                opts = list(spec.get("options") or []) or build_corpus_options(
                    doc_type=spec.get("doc_type", "programme_overview"),
                    level=slots.get("level"),
                )
                q_prompt = spec["question"]
                if slots.get("level") == "PG" and "programme" in missing:
                    q_prompt = "Which master's programme do you mean?"
                return {
                    "reason": f"missing_slots:{','.join(missing)}",
                    "question": format_clarification_question(q_prompt, opts),
                    "options": opts,
                }
            return None  # Intent matched and all required slots are present

    # Skip Layer (b) for long/detailed queries (>8 words) or when programme/level/course/scholarship is named
    if (
        use_llm
        and len(query.split()) <= 8
        and not slots.get("programme")
        and not slots.get("level")
        and not _COURSE_CODE_RE.search(query)
        and not re.search(r"\b(?:hest|cybage|jhulelal|satnaam|mysy|fellowship|nri|dafs|acpc)\b", query, re.I)
    ):
        llm_res = _llm_slot_check(query, slots)
        if llm_res and llm_res.get("is_specific_enough") is False:
            missing = llm_res.get("slots_missing") or llm_res.get("ambiguous_terms") or ["programme"]
            opts = build_corpus_options("programme_overview", level=slots.get("level"))
            return {
                "reason": f"llm_slot_check:{','.join(str(x) for x in missing)}",
                "question": format_clarification_question("Could you clarify which programme or level you mean?", opts),
                "options": opts,
            }

    return None


def check_retrieval_spread(
    query: str,
    retrieved_docs: List[Dict[str, Any]],
    chat_history: Optional[List[Dict[str, str]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Layer (c): Post-retrieval spread check. If top deduped chunks span >=3 programmes
    or years AND the query/session named none, ask instead of mixing programmes/years.
    """
    if not retrieved_docs or len(retrieved_docs) < 3:
        return None
    if _COURSE_CODE_RE.search(query):
        return None
    cfg = _load_clarify_config()
    if chat_history and count_clarification_turns(chat_history) >= int(cfg.get("max_clarification_turns", 2)):
        return None
    univ_pat = (cfg.get("universal_no_clarify") or {}).get("pattern")
    if univ_pat and re.search(univ_pat, query, re.I):
        return None

    ents = extract_query_entities(query)
    sess = extract_session_slots(chat_history or [])
    if ents.get("programme") or sess.get("programme") or ents.get("academic_year") or sess.get("academic_year"):
        return None

    if len(query.split()) > 10:
        return None
    progs: set[str] = set()
    years: set[str] = set()
    for d in retrieved_docs[:6]:
        meta = d.get("metadata") or {}
        doc_progs = [pr.strip() for pr in str(meta.get("programme") or "").split(";") if pr.strip() and pr.strip() != "ALL"]
        if len(doc_progs) == 1:
            progs.add(doc_progs[0])
        yr = str(meta.get("effective_from") or meta.get("academic_year") or "").strip()
        if yr and yr.upper() != "ALL":
            years.add(yr)
    if len(progs) >= 3:
        opts = _format_corpus_programmes(sorted(progs))[:5] + ["Other"]
        return {
            "reason": f"retrieval_spread:{len(progs)}_programmes",
            "question": format_clarification_question("Your question applies to multiple programmes. Which one do you mean?", opts),
            "options": opts,
        }
    if len(years) >= 3:
        opts = sorted(years, reverse=True)[:5] + ["Other"]
        return {
            "reason": f"retrieval_spread:{len(years)}_years",
            "question": format_clarification_question("This rule varies by batch/academic year. Which year do you mean?", opts),
            "options": opts,
        }
    return None
