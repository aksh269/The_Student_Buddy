from __future__ import annotations

import logging
import re
import os
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
from typing import Any, Dict, Iterable, List, Sequence, Tuple

import numpy as np
from openai import OpenAI
from sentence_transformers import CrossEncoder, SentenceTransformer

from app import config as app_config
from app.config import (
    CONCISE_SYSTEM_PROMPT,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    SYSTEM_PROMPT,
    resolve_openai_model,
)
from app.prompts import CONCISE_USER_PROMPT_TEMPLATE, USER_PROMPT_TEMPLATE
from app.services.entity_index import (
    format_authority_directory_note,
    preferred_authority_chunk_ids,
)
from db.get_connection import get_chroma_client


LOGGER = logging.getLogger(__name__)
CHROMA_COLLECTION_NAME = "documents_collection"
DEFAULT_TOP_K = int(os.getenv("RAG_DEFAULT_TOP_K", "6"))
EMBED_MODEL = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-m3")
RERANKER_MODEL = os.getenv("RAG_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
RETRIEVAL_CANDIDATES = max(20, int(os.getenv("RAG_RETRIEVAL_CANDIDATES", "50")))
RERANK_POOL_SIZE = max(10, int(os.getenv("RAG_RERANK_POOL_SIZE", "30")))
RRF_K = int(os.getenv("RAG_RRF_K", "60"))
EVIDENCE_SCORE_THRESHOLD = float(os.getenv("RAG_EVIDENCE_THRESHOLD", "-2.5"))
NO_DOCUMENTS_MESSAGE = (
    "I could not find relevant documents in the institute knowledge base."
)

QUERY_EMBEDDER: Any | None = None
RERANKER: Any | None = None
_OPENAI_CLIENT: OpenAI | None = None
_GENERATION_MODEL: str | None = None
_BM25_CORPUS_CACHE: Dict[Tuple[str, int], Dict[str, Any]] = {}
_RETRIEVAL_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}

_BM25_STOPWORDS = frozenset(
    {
        "a", "about", "all", "also", "an", "and", "any", "are", "as", "at",
        "be", "been", "being", "both", "by", "can", "could", "describe", "detail",
        "details", "did", "do", "does", "explain", "for", "from", "give", "had",
        "has", "have", "he", "her", "hers", "him", "his", "how", "i", "if", "in",
        "into", "is", "it", "its", "list", "me", "my", "name", "of", "on", "or",
        "person", "please", "she", "should", "such", "summarize", "tell", "that",
        "the", "their", "theirs", "them", "there", "these", "they", "this", "those",
        "to", "was", "were", "what", "when", "where", "which", "who", "whom",
        "why", "will", "with", "would", "you", "your",
    }
)


def _get_default_chroma_path() -> str:
    # Keep the vector database path rooted at the repo so the app can run from
    # either the CLI or the FastAPI entrypoint.
    root = Path(__file__).resolve().parents[2]
    return str(root / "db" / "chroma_db")


def _get_query_embedder() -> SentenceTransformer:
    # Load the embedding model once and reuse it across requests.
    global QUERY_EMBEDDER
    if QUERY_EMBEDDER is None:
        try:
            try:
                QUERY_EMBEDDER = SentenceTransformer(EMBED_MODEL, local_files_only=True)
            except Exception:
                QUERY_EMBEDDER = SentenceTransformer(EMBED_MODEL)
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                f"Unable to load query embedding model {EMBED_MODEL!r}. "
                "The query encoder must match the model used to build ChromaDB."
            ) from exc
    return QUERY_EMBEDDER


def _get_openai_client() -> OpenAI:
    # Create a shared OpenAI-compatible client for the local vLLM server.
    global _OPENAI_CLIENT
    if _OPENAI_CLIENT is None:
        _OPENAI_CLIENT = OpenAI(
            base_url=OPENAI_BASE_URL,
            api_key=OPENAI_API_KEY,
        )
    return _OPENAI_CLIENT


def _get_generation_model() -> str:
    global _GENERATION_MODEL
    if _GENERATION_MODEL is None:
        _GENERATION_MODEL = resolve_openai_model()
    return _GENERATION_MODEL


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9][a-z0-9_-]*", text.lower())


def _tokenize_bm25(text: str) -> List[str]:
    """Tokenize for BM25 while removing high-frequency stopwords that dilute long queries."""
    tokens = _tokenize(text)
    filtered = [tok for tok in tokens if tok not in _BM25_STOPWORDS]
    return filtered or tokens


def _doc_source_key(document: Dict[str, Any]) -> str:
    meta = document.get("metadata") or {}
    source_path = meta.get("source_path") or meta.get("source_file") or ""
    if source_path:
        return str(source_path)
    doc_id = str(document.get("id") or "")
    if "_" in doc_id:
        prefix, tail = doc_id.rsplit("_", 1)
        if tail.isdigit():
            return prefix
    return doc_id


def _diversify_documents(
    documents: Sequence[Dict[str, Any]],
    limit: int,
    max_per_source: int = 2,
) -> List[Dict[str, Any]]:
    """Cap chunks per source file on pass 1 so one verbose PDF cannot flood all top-k slots."""
    if limit <= 0 or not documents:
        return []
    selected: List[Dict[str, Any]] = []
    overflow: List[Dict[str, Any]] = []
    source_counts: Counter[str] = Counter()
    for doc in documents:
        src = _doc_source_key(doc)
        if src and source_counts[src] >= max_per_source:
            overflow.append(doc)
            continue
        source_counts[src] += 1
        selected.append(doc)
        if len(selected) >= limit:
            return selected
    for doc in overflow:
        selected.append(doc)
        if len(selected) >= limit:
            break
    return selected


def _normalize_metadata(metadata: Dict[str, Any] | None) -> Dict[str, Any]:
    metadata = metadata or {}
    return {
        **metadata,
        "source_file": metadata.get("source_file") or metadata.get("file") or "",
        "source_path": metadata.get("source_path") or metadata.get("path") or "",
        "document_title": metadata.get("document_title")
        or metadata.get("title")
        or metadata.get("file_name")
        or metadata.get("ai_title")
        or "",
        "chunk_index": metadata.get("chunk_index", metadata.get("chunk")),
        "section": metadata.get("section") or "",
    }


def _dense_documents(
    query: str,
    candidate_count: int,
    collection_name: str,
) -> List[Dict[str, Any]]:
    """Retrieve a broad dense candidate set from the shared BGE-M3 space."""
    client = get_chroma_client(persist_dir=_get_default_chroma_path())
    collection = client.get_collection(name=collection_name)

    query_embedding = np.asarray(
        _get_query_embedder().encode(
            [query],
            normalize_embeddings=True,
        )[0]
    ).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=candidate_count,
        include=["documents", "metadatas", "distances"],
    )

    if not results:
        return []

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]
    ids = results.get("ids", [[]])[0]

    output: List[Dict[str, Any]] = []
    for index, text in enumerate(documents):
        output.append(
            {
                "id": ids[index] if index < len(ids) else None,
                "text": text,
                "metadata": _normalize_metadata(
                    metadatas[index] if index < len(metadatas) else {}
                ),
                "distance": distances[index] if index < len(distances) else None,
            }
        )

    return output


def _bm25_scores(query: str, documents: Sequence[Dict[str, Any]]) -> List[Tuple[int, float]]:
    query_terms = set(_tokenize_bm25(query))
    if not query_terms:
        return []

    tokenized = [
        _tokenize_bm25(
            f"{document.get('text', '')} "
            f"{document.get('metadata', {}).get('source_file', '')} "
            f"{document.get('metadata', {}).get('document_title', '')} "
            f"{document.get('metadata', {}).get('keywords', '')}"
        )
        for document in documents
    ]
    document_frequency = Counter(
        term for terms in tokenized for term in set(terms)
    )
    average_length = sum(len(terms) for terms in tokenized) / max(len(tokenized), 1)
    scored = []
    for index, terms in enumerate(tokenized):
        frequencies = Counter(terms)
        length = len(terms)
        score = 0.0
        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            idf = math.log(
                1
                + (len(tokenized) - document_frequency[term] + 0.5)
                / (document_frequency[term] + 0.5)
            )
            denominator = frequency + 1.5 * (
                1 - 0.75 + 0.75 * length / max(average_length, 1)
            )
            score += idf * frequency * 2.5 / denominator
        if score:
            scored.append((index, score))
    return sorted(scored, key=lambda item: item[1], reverse=True)


def _build_bm25_index(
    documents: Sequence[str],
    metadatas: Sequence[Dict[str, Any]],
    ids: Sequence[Any],
) -> Dict[str, Any]:
    candidates: List[Dict[str, Any]] = []
    doc_lengths: List[int] = []
    postings: Dict[str, List[Tuple[int, int]]] = {}

    for idx, text in enumerate(documents):
        meta = _normalize_metadata(metadatas[idx] if idx < len(metadatas) else {})
        candidates.append(
            {
                "id": ids[idx] if idx < len(ids) else None,
                "text": text,
                "metadata": meta,
                "distance": None,
            }
        )
        terms = _tokenize_bm25(
            f"{text} {meta.get('source_file', '')} {meta.get('document_title', '')} {meta.get('keywords', '')}"
        )
        doc_lengths.append(len(terms))
        for term, freq in Counter(terms).items():
            postings.setdefault(term, []).append((idx, freq))

    n_docs = len(candidates)
    avg_len = sum(doc_lengths) / max(n_docs, 1)
    idfs = {
        term: math.log(1 + (n_docs - len(df_list) + 0.5) / (len(df_list) + 0.5))
        for term, df_list in postings.items()
    }
    return {
        "candidates": candidates,
        "doc_lengths": doc_lengths,
        "avg_len": avg_len,
        "postings": postings,
        "idfs": idfs,
    }


def _score_cached_bm25(query: str, index_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    query_terms = set(_tokenize_bm25(query))
    if not query_terms:
        return []
    postings = index_data["postings"]
    idfs = index_data["idfs"]
    doc_lengths = index_data["doc_lengths"]
    avg_len = max(index_data["avg_len"], 1.0)
    candidates = index_data["candidates"]

    scores: Counter[int] = Counter()
    for term in query_terms:
        idf = idfs.get(term)
        if idf is None:
            continue
        for doc_idx, freq in postings[term]:
            denom = freq + 1.5 * (1 - 0.75 + 0.75 * doc_lengths[doc_idx] / avg_len)
            scores[doc_idx] += idf * freq * 2.5 / denom

    return [candidates[idx] for idx, _ in scores.most_common(RETRIEVAL_CANDIDATES)]


def _lexical_documents(
    query: str,
    collection_name: str,
) -> List[Dict[str, Any]]:
    client = get_chroma_client(persist_dir=_get_default_chroma_path())
    collection = client.get_collection(name=collection_name)

    try:
        col_count = collection.count()
    except Exception:
        col_count = None

    # Use inverted-index cache for real persisted Chroma collections; bypass for MagicMock test doubles
    if isinstance(col_count, int) and col_count > 0:
        cache_key = (collection_name, col_count)
        cached = _BM25_CORPUS_CACHE.get(cache_key)
        if cached is None:
            result = collection.get(include=["documents", "metadatas"])
            if not isinstance(result, dict):
                return []
            cached = _build_bm25_index(
                result.get("documents") or [],
                result.get("metadatas") or [],
                result.get("ids") or [],
            )
            _BM25_CORPUS_CACHE[cache_key] = cached
        return _score_cached_bm25(query, cached)

    result = collection.get(include=["documents", "metadatas"])
    if not isinstance(result, dict):
        return []
    documents = result.get("documents") or []
    metadatas = result.get("metadatas") or []
    ids = result.get("ids") or []
    candidates = [
        {
            "id": ids[index] if index < len(ids) else None,
            "text": text,
            "metadata": _normalize_metadata(
                metadatas[index] if index < len(metadatas) else {}
            ),
            "distance": None,
        }
        for index, text in enumerate(documents)
    ]
    return [
        candidates[index]
        for index, _ in _bm25_scores(query, candidates)[:RETRIEVAL_CANDIDATES]
    ]


def _entity_and_canonical_bonus(query: str, doc: Dict[str, Any]) -> float:
    """Compute a small RRF-scale bonus for matching programme/level/category/year and canonical docs."""
    from app.services.normalization import extract_query_entities

    entities = extract_query_entities(query)
    meta = doc.get("metadata") or {}
    source_path = str(meta.get("source_path") or meta.get("source_file") or "").lower()
    text_head = (doc.get("text") or "")[:300].lower()
    combined = f"{source_path} {text_head}"

    bonus = 0.0
    # Prefer canonical / _v2 docs over _tab / _pdf / legacy duplicates
    if str(meta.get("canonical", "")).lower() == "false" or "_tab.md" in source_path or "_pdf.md" in source_path:
        bonus -= 0.004
    elif "_v2.md" in source_path:
        bonus += 0.003

    prog = entities.get("programme")
    if prog:
        prog_low = prog.lower()
        if prog_low in combined or all(tok in combined for tok in prog_low.replace(".", "").split()):
            bonus += 0.008
    level = entities.get("level")
    if level and (level.lower() in str(meta.get("level", "")).lower() or level.lower() in source_path):
        bonus += 0.003
    cat = entities.get("admission_category")
    if cat:
        cat_tok = cat.split("-")[0].lower()
        if cat_tok in combined:
            bonus += 0.005
    yr = entities.get("academic_year")
    if yr and yr in combined:
        bonus += 0.004
    if str(meta.get("doc_type") or "").lower() == "faq":
        bonus += 0.008
    return bonus


def _infer_doc_level(doc: Dict[str, Any]) -> str:
    meta = doc.get("metadata") or {}
    lvl = str(meta.get("level") or "").upper()
    sp = str(meta.get("source_path") or doc.get("id") or "").lower()
    if "undergraduate" in sp or "btech_" in sp or "bs_ms_" in sp:
        return "UG"
    if "postgraduate" in sp or "mtech_" in sp or "msc_" in sp or "mdes_" in sp or "m_sc_" in sp or "m_tech_" in sp or "m_des_" in sp:
        return "PG"
    if "phd" in sp or "doctoral" in sp:
        return "PHD"
    if lvl in {"UG", "PG", "PHD"}:
        return lvl
    return "ALL"


def _filter_by_query_level(documents: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    """Enforce hard level filtering (UG vs PG vs PhD) when the query targets a single level."""
    if not query or not documents:
        return documents
    from app.services.normalization import extract_query_entities

    ents = extract_query_entities(query)
    q_low = query.lower()
    if re.search(r"\b(?:all|compare|both)\b", q_low):
        return documents
    target = (ents.get("level") or "").upper()
    if target not in {"UG", "PG", "PHD"}:
        return documents

    is_faculty_query = bool(re.search(r"\b(?:faculty|professor|assistant\s+professor|associate\s+professor|sabbatical|probation|teaching\s+track)\b", q_low))
    filtered: List[Dict[str, Any]] = []
    for doc in documents:
        meta = doc.get("metadata") or {}
        sp = str(meta.get("source_path") or doc.get("id") or "").lower()
        if not is_faculty_query and "/faculty" in sp or sp.startswith("faculty/"):
            if not is_faculty_query:
                continue
        doc_lvl = _infer_doc_level(doc)
        meta_lvl = str(meta.get("level") or "").upper()
        if doc_lvl == target or (doc_lvl == "ALL" and (not meta_lvl or meta_lvl == "ALL" or target in meta_lvl)):
            filtered.append(doc)
    return filtered if filtered else documents


def _fuse_candidates(
    dense_documents: Sequence[Dict[str, Any]],
    lexical_documents: Sequence[Dict[str, Any]],
    query: str = "",
) -> List[Dict[str, Any]]:
    rrf_k = max(1, int(getattr(app_config, "RRF_K", RRF_K) if hasattr(app_config, "RRF_K") else RRF_K))
    fused: Dict[str, Dict[str, Any]] = {}
    scores: Counter[str] = Counter()
    for rank, document in enumerate(dense_documents, start=1):
        key = str(document.get("id") or document.get("text", ""))
        fused[key] = document
        scores[key] += 1 / (rrf_k + rank)
    for rank, document in enumerate(lexical_documents, start=1):
        key = str(document.get("id") or document.get("text", ""))
        fused.setdefault(key, document)
        scores[key] += 1 / (rrf_k + rank)
    if query and getattr(app_config, "USE_METADATA_FILTERS", True):
        for key, doc in fused.items():
            scores[key] += _entity_and_canonical_bonus(query, doc)
    ranked = [fused[key] for key, _ in scores.most_common(RETRIEVAL_CANDIDATES)]
    return _filter_by_query_level(ranked, query)


def _retrieve_documents(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> List[Dict[str, Any]]:
    candidate_count = max(RETRIEVAL_CANDIDATES, top_k * 8)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_dense = pool.submit(_dense_documents, query, candidate_count, collection_name)
            f_lex = pool.submit(_lexical_documents, query, collection_name)
            dense_documents = f_dense.result()
            lexical_documents = f_lex.result()
    except Exception:
        dense_documents = _dense_documents(query, candidate_count, collection_name)
        lexical_documents = _lexical_documents(query, collection_name)
    return _fuse_candidates(dense_documents, lexical_documents, query=query)


def _get_reranker() -> CrossEncoder:
    global RERANKER
    if RERANKER is None:
        try:
            RERANKER = CrossEncoder(RERANKER_MODEL, local_files_only=True)
        except Exception:
            RERANKER = CrossEncoder(RERANKER_MODEL)
    return RERANKER


def _rerank_documents(
    query: str, documents: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], bool]:
    """Apply query/document interaction scoring via remote RERANKER_URL or local CrossEncoder."""
    if not documents:
        return documents, False

    remote_url = str(getattr(app_config, "RERANKER_URL", "") or os.getenv("RERANKER_URL", "")).strip()
    if remote_url:
        try:
            import requests as _req

            resp = _req.post(
                f"{remote_url.rstrip('/')}/rerank",
                json={"query": query, "passages": [d.get("text", "") for d in documents]},
                timeout=15,
            )
            resp.raise_for_status()
            scores = np.asarray(resp.json()["scores"], dtype=float)
            if len(scores) == len(documents):
                LOGGER.info("Reranked %d passages via remote RERANKER_URL.", len(documents))
                ranked_indices = np.argsort(-scores)
                reranked: List[Dict[str, Any]] = []
                for index in ranked_indices:
                    doc = dict(documents[index])
                    doc["rerank_score"] = float(scores[index])
                    reranked.append(doc)
                return reranked, True
        except Exception as exc:
            LOGGER.warning("Remote reranker unavailable (%s); falling back to local CrossEncoder.", exc)

    try:
        reranker = _get_reranker()
        pairs = [(query, document.get("text", "")) for document in documents]
        scores = np.asarray(reranker.predict(pairs), dtype=float)
        LOGGER.info("Reranked %d passages via local CrossEncoder %s.", len(documents), RERANKER_MODEL)
        ranked_indices = np.argsort(-scores)
        reranked = []
        for index in ranked_indices:
            doc = dict(documents[index])
            doc["rerank_score"] = float(scores[index])
            reranked.append(doc)
        return reranked, True
    except Exception as exc:  # pragma: no cover
        LOGGER.warning(
            "Cross-Encoder reranker %s unavailable; using fused retrieval order: %s",
            RERANKER_MODEL,
            exc,
        )

    return documents, False


def _order_for_context_attention(documents: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep the top-2 highest-ranked chunks upfront and place rank-3 at the end to minimize mid-context drop."""
    docs = list(documents)
    if len(docs) <= 3:
        return docs
    return [docs[0], docs[1], *docs[3:], docs[2]]


def _inject_authority_docs(
    query: str,
    retrieved_documents: List[Dict[str, Any]],
    top_k: int,
    collection_name: str,
) -> List[Dict[str, Any]]:
    """Ensure canonical institutional role chunks are present when an authority/role query runs."""
    preferred_ids = preferred_authority_chunk_ids(query)
    if not preferred_ids:
        return retrieved_documents

    try:
        client = get_chroma_client(persist_dir=_get_default_chroma_path())
        collection = client.get_collection(name=collection_name)
        count = collection.count()
    except Exception:
        return retrieved_documents

    # Bypass in mocked unit tests where count is not a real persisted collection integer
    if not isinstance(count, int) or count <= 0:
        return retrieved_documents

    existing_sources = {_doc_source_key(d) for d in retrieved_documents}
    existing_ids = {str(d.get("id") or "") for d in retrieved_documents}
    needed_ids: List[str] = []
    for cid in preferred_ids:
        prefix = cid.rsplit("_", 1)[0] if "_" in cid else cid
        if cid not in existing_ids and prefix not in existing_sources:
            needed_ids.append(cid)

    if not needed_ids:
        return retrieved_documents

    try:
        res = collection.get(ids=needed_ids, include=["documents", "metadatas"])
    except Exception:
        return retrieved_documents

    res_ids = res.get("ids") or []
    res_docs = res.get("documents") or []
    res_metas = res.get("metadatas") or []
    injected: List[Dict[str, Any]] = []
    for idx, text in enumerate(res_docs):
        if not text:
            continue
        injected.append(
            {
                "id": res_ids[idx] if idx < len(res_ids) else needed_ids[idx],
                "text": text,
                "metadata": _normalize_metadata(res_metas[idx] if idx < len(res_metas) else {}),
                "distance": 0.25,
            }
        )
    if not injected:
        return retrieved_documents

    preferred_sources = {
        (cid.rsplit("_", 1)[0] if "_" in cid else cid) for cid in preferred_ids
    }
    kept_front = [d for d in retrieved_documents if _doc_source_key(d) in preferred_sources]
    kept_other = [d for d in retrieved_documents if _doc_source_key(d) not in preferred_sources]
    merged = kept_front + injected + kept_other
    # Dedupe by id preserving order and cap to top_k
    seen: set[str] = set()
    final_docs: List[Dict[str, Any]] = []
    for doc in merged:
        k = str(doc.get("id") or doc.get("text", ""))
        if k not in seen:
            seen.add(k)
            final_docs.append(doc)
        if len(final_docs) >= top_k:
            break
    return final_docs


def format_clean_source_title(document: Dict[str, Any]) -> str:
    """Build a readable document title with effective year from front-matter, never chunk IDs."""
    meta = document.get("metadata") or {}
    title = str(meta.get("document_title") or meta.get("ai_title") or "").strip()
    if not title:
        raw = str(meta.get("source_file") or meta.get("source_path") or document.get("id") or "Institute Document")
        title = raw.split("/")[-1]
        title = re.sub(r"\.md(_\d+)?$", "", title, flags=re.I).replace("_", " ").strip()
    title = re.sub(r"\s+", " ", title)
    prog = str(meta.get("programme") or "").strip()
    if prog and prog != "ALL" and ";" not in prog and prog.lower() not in title.lower():
        title = f"{prog} — {title}"
    eff = str(meta.get("effective_from") or meta.get("academic_year") or "").strip()
    if eff and eff.upper() != "ALL" and eff not in title:
        return f"{title}, {eff}"
    return title


def _format_context(documents: List[Dict[str, Any]], max_chars: int = 7500) -> str:
    # Build a readable, source-titled context block capped by character budget.
    if not documents:
        return ""
    if str((documents[0].get("metadata") or {}).get("doc_type") or "").lower() == "faq":
        max_chars = min(max_chars, 5500)

    ordered_docs = _order_for_context_attention(documents)
    context_parts: List[str] = []
    total_chars = 0

    for index, document in enumerate(ordered_docs, start=1):
        metadata = document.get("metadata") or {}
        clean_title = format_clean_source_title(document)
        section = metadata.get("section")

        header = f"[Document: {clean_title}"
        if section and section != clean_title:
            header += f" | Section: {section}"
        header += "]"

        body = (document.get("text") or "").strip()
        if not body:
            continue
        block = f"{header}\n{body}"
        if total_chars + len(block) > max_chars and context_parts:
            remaining = max_chars - total_chars
            if remaining > 300:
                context_parts.append(block[:remaining].rstrip() + "\n[...truncated for context budget...]")
            break
        context_parts.append(block)
        total_chars += len(block) + 7

    return "\n\n---\n\n".join(context_parts)


def _expand_short_or_list_chunks(
    query: str,
    retrieved_documents: List[Dict[str, Any]],
    collection_name: str,
) -> List[Dict[str, Any]]:
    """
    When a chunk is a short heading stub (e.g. '# logo' or '## 4. Student Clubs (All 22)')
    or the user asks to list all items in a multi-chunk table, fetch the immediate
    continuation chunks from the same source_path so lists and entity pages are not truncated.
    """
    if not retrieved_documents:
        return retrieved_documents

    wants_full_list = bool(
        re.search(r"\b(list\s+(?:all|every)|all\s+(?:the|\d+)|complete\s+list)\b", query or "", re.IGNORECASE)
    )
    wants_detail = bool(
        re.search(r"\b(in\s+detail|detailed|elaborate|full\s+policy|complete\s+policy)\b", query or "", re.IGNORECASE)
    )

    needs_expand: List[int] = []
    for idx, doc in enumerate(retrieved_documents):
        meta = doc.get("metadata") or {}
        if not meta.get("source_path") or meta.get("chunk_index") is None:
            continue
        text = (doc.get("text") or "").strip()
        if len(text) < 200 or (idx < 3 and wants_full_list and "|" in text) or (idx < 2 and wants_detail):
            needs_expand.append(idx)

    if not needs_expand:
        return retrieved_documents

    try:
        client = get_chroma_client(persist_dir=_get_default_chroma_path())
        collection = client.get_collection(name=collection_name)
    except Exception:
        return retrieved_documents

    expand_set = set(needs_expand)
    expanded: List[Dict[str, Any]] = []
    for idx, doc in enumerate(retrieved_documents):
        if idx not in expand_set:
            expanded.append(doc)
            continue

        meta = doc.get("metadata") or {}
        source_path = meta.get("source_path")
        try:
            base_idx = int(meta.get("chunk_index"))
        except (TypeError, ValueError):
            expanded.append(doc)
            continue

        offsets = (-1, 1, 2, 3) if wants_detail else (1, 2, 3)
        target_ids = [f"{source_path}_{base_idx + offset}" for offset in offsets if base_idx + offset >= 0]
        try:
            res = collection.get(ids=target_ids, include=["documents"])
            extra_map = dict(zip(res.get("ids") or [], res.get("documents") or []))
            parts = []
            if -1 in offsets:
                prev_txt = (extra_map.get(f"{source_path}_{base_idx - 1}") or "").strip()
                if prev_txt:
                    parts.append(prev_txt)
            parts.append((doc.get("text") or "").strip())
            for tid in target_ids:
                if tid.endswith(f"_{base_idx - 1}"):
                    continue
                chunk_txt = (extra_map.get(tid) or "").strip()
                if chunk_txt and chunk_txt not in parts[-1]:
                    parts.append(chunk_txt)
            doc = {**doc, "text": "\n".join(p for p in parts if p)}
        except Exception:
            pass
        expanded.append(doc)

    return expanded


def _dedupe_near_duplicates(documents: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Dedupe retrieved chunks by chunk id and normalized leading-text fingerprint."""
    seen_ids: set[str] = set()
    seen_fps: set[str] = set()
    unique: List[Dict[str, Any]] = []
    for doc in documents:
        doc_id = str(doc.get("id") or "")
        if doc_id and doc_id in seen_ids:
            continue
        text = (doc.get("text") or "").strip()
        fp = re.sub(r"\s+", " ", text[:220].lower()).strip()
        if fp and fp in seen_fps:
            continue
        if doc_id:
            seen_ids.add(doc_id)
        if fp:
            seen_fps.add(fp)
        unique.append(doc)
    return unique


def _prepare_state(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
    max_per_source: int = 2,
) -> Dict[str, Any]:
    cache_key = (query, top_k, rerank, collection_name, max_per_source)
    if getattr(app_config, "USE_RETRIEVAL_CACHE", True) and cache_key in _RETRIEVAL_CACHE:
        return dict(_RETRIEVAL_CACHE[cache_key])

    # Retrieve broad candidates first (50 dense + 50 BM25), dedupe before reranking, then rerank top 30.
    raw_candidates = _retrieve_documents(
        query=query,
        top_k=top_k,
        collection_name=collection_name,
    )
    raw_candidates = _dedupe_near_duplicates(raw_candidates)
    candidate_limit = max(top_k, RERANK_POOL_SIZE) if rerank else top_k
    retrieved_documents = _diversify_documents(
        raw_candidates, limit=candidate_limit, max_per_source=max_per_source
    )

    rerank_applied = False
    best_rerank_score = None
    if rerank:
        retrieved_documents, rerank_applied = _rerank_documents(
            query, retrieved_documents[:RERANK_POOL_SIZE]
        )
        if rerank_applied and retrieved_documents:
            best_rerank_score = retrieved_documents[0].get("rerank_score")

    retrieved_documents = retrieved_documents[:top_k]
    retrieved_documents = _inject_authority_docs(
        query=query,
        retrieved_documents=retrieved_documents,
        top_k=top_k,
        collection_name=collection_name,
    )
    retrieved_documents = _expand_short_or_list_chunks(
        query=query,
        retrieved_documents=retrieved_documents,
        collection_name=collection_name,
    )

    context = _format_context(retrieved_documents)
    auth_note = format_authority_directory_note(query)
    if auth_note and context:
        context = f"{auth_note}\n\n---\n\n{context}"
    state: Dict[str, Any] = {
        "query": query,
        "rewritten_query": query,
        "retrieved_documents": retrieved_documents,
        "context": context,
        "rerank_applied": rerank_applied,
        "best_rerank_score": best_rerank_score,
        "collection_name": collection_name,
        "top_k": top_k,
    }

    if not retrieved_documents:
        state["answer"] = NO_DOCUMENTS_MESSAGE
    elif getattr(app_config, "USE_RETRIEVAL_CACHE", True):
        if len(_RETRIEVAL_CACHE) > 256:
            _RETRIEVAL_CACHE.clear()
        _RETRIEVAL_CACHE[cache_key] = dict(state)

    return state


def _retrieve_multi_query(
    variants: Sequence[str],
    original_query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
    max_per_source: int = 2,
    pool_size: int = 30,
) -> Dict[str, Any]:
    """
    Feature 1 (Multi-Query Retrieval): run dense (k=30) + BM25 (k=30) per query variant,
    fuse globally with RRF, dedupe by chunk id + near-duplicate text, diversify, and
    optionally cross-encoder rerank the pooled top-30 down to top_k.
    """
    valid_variants = [v.strip() for v in variants if v and v.strip()]
    if len(valid_variants) <= 1:
        return _prepare_state(
            query=valid_variants[0] if valid_variants else original_query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
            max_per_source=max_per_source,
        )

    def _run_variant(variant_q: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        dense = _dense_documents(variant_q, 30, collection_name)
        lexical = _lexical_documents(variant_q, collection_name)[:30]
        return dense, lexical

    variant_results: List[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]] = []
    if len(valid_variants) > 1:
        try:
            with ThreadPoolExecutor(max_workers=min(4, len(valid_variants))) as pool:
                variant_results = list(pool.map(_run_variant, valid_variants))
        except Exception:
            variant_results = [_run_variant(vq) for vq in valid_variants]

    doc_map: Dict[str, Dict[str, Any]] = {}
    rrf_scores: Counter[str] = Counter()
    # Preserve top-1 distinct hit per variant first so compound parts are never crowded out
    guaranteed_keys: List[str] = []
    seen_guaranteed: set[str] = set()
    for dense_list, lex_list in variant_results:
        for doc in (dense_list[:2] + lex_list[:1]):
            k = str(doc.get("id") or doc.get("text", ""))
            doc_map.setdefault(k, doc)
            if k not in seen_guaranteed:
                seen_guaranteed.add(k)
                guaranteed_keys.append(k)
                break
        for rank, doc in enumerate(dense_list, start=1):
            key = str(doc.get("id") or doc.get("text", ""))
            doc_map.setdefault(key, doc)
            rrf_scores[key] += 1 / (RRF_K + rank)
        for rank, doc in enumerate(lex_list, start=1):
            key = str(doc.get("id") or doc.get("text", ""))
            doc_map.setdefault(key, doc)
            rrf_scores[key] += 1 / (RRF_K + rank)

    ordered_keys = guaranteed_keys + [
        k for k, _ in rrf_scores.most_common(max(pool_size * 2, 50)) if k not in seen_guaranteed
    ]
    globally_fused = [doc_map[k] for k in ordered_keys]
    deduped = _dedupe_near_duplicates(globally_fused)
    pooled = _diversify_documents(deduped, limit=max(pool_size, top_k), max_per_source=max_per_source)

    rerank_applied = False
    best_rerank_score = None
    if rerank and pooled:
        pooled, rerank_applied = _rerank_documents(original_query, pooled[:RERANK_POOL_SIZE])
        if rerank_applied and pooled:
            best_rerank_score = pooled[0].get("rerank_score")

    retrieved_documents = pooled[:top_k]
    retrieved_documents = _inject_authority_docs(
        query=original_query,
        retrieved_documents=retrieved_documents,
        top_k=top_k,
        collection_name=collection_name,
    )
    retrieved_documents = _expand_short_or_list_chunks(
        query=original_query,
        retrieved_documents=retrieved_documents,
        collection_name=collection_name,
    )

    context = _format_context(retrieved_documents)
    auth_note = format_authority_directory_note(original_query)
    if auth_note and context:
        context = f"{auth_note}\n\n---\n\n{context}"

    state: Dict[str, Any] = {
        "query": original_query,
        "rewritten_query": " | ".join(valid_variants),
        "retrieved_documents": retrieved_documents,
        "context": context,
        "rerank_applied": rerank_applied,
        "best_rerank_score": best_rerank_score,
        "collection_name": collection_name,
        "top_k": top_k,
    }
    if not retrieved_documents:
        state["answer"] = NO_DOCUMENTS_MESSAGE
    return state


def _prepare_state_multi(
    queries: Sequence[str],
    original_query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> Dict[str, Any]:
    """
    Retrieve candidates per decomposed sub-query, guarantee each sub-query's top distinct
    hits first, and merge remaining candidates with RRF + per-source diversity.
    """
    valid_queries = [q.strip() for q in queries if q and q.strip()]
    if len(valid_queries) <= 1:
        return _prepare_state(
            query=valid_queries[0] if valid_queries else original_query,
            top_k=top_k,
            rerank=rerank,
            collection_name=collection_name,
        )

    per_query_lists: List[List[Dict[str, Any]]] = []
    doc_map: Dict[str, Dict[str, Any]] = {}
    rrf_scores: Counter[str] = Counter()

    for sub_q in valid_queries:
        candidates = _retrieve_documents(
            query=sub_q,
            top_k=top_k,
            collection_name=collection_name,
        )
        per_query_lists.append(candidates)
        for rank, doc in enumerate(candidates, start=1):
            key = str(doc.get("id") or doc.get("text", ""))
            doc_map.setdefault(key, doc)
            rrf_scores[key] += 1 / (RRF_K + rank)

    # Pass 1: guarantee each sub-query gets its top distinct chunk first
    selected_keys: List[str] = []
    seen_keys: set[str] = set()
    source_counts: Counter[str] = Counter()
    candidate_limit = max(top_k, 16) if rerank else top_k

    for sub_list in per_query_lists:
        for doc in sub_list[:5]:
            k = str(doc.get("id") or doc.get("text", ""))
            if k not in seen_keys:
                seen_keys.add(k)
                selected_keys.append(k)
                src = _doc_source_key(doc)
                if src:
                    source_counts[src] += 1
                break

    # Pass 2: round-robin / RRF fill while enforcing per-source diversity
    overflow_keys: List[str] = []
    for k, _ in rrf_scores.most_common(RETRIEVAL_CANDIDATES):
        if k in seen_keys:
            continue
        doc = doc_map[k]
        src = _doc_source_key(doc)
        if src and source_counts[src] >= 2:
            overflow_keys.append(k)
            continue
        seen_keys.add(k)
        selected_keys.append(k)
        if src:
            source_counts[src] += 1
        if len(selected_keys) >= candidate_limit:
            break

    for k in overflow_keys:
        if len(selected_keys) >= candidate_limit:
            break
        if k not in seen_keys:
            seen_keys.add(k)
            selected_keys.append(k)

    retrieved_documents = [doc_map[k] for k in selected_keys]
    rerank_applied = False
    if rerank:
        retrieved_documents, rerank_applied = _rerank_documents(
            original_query, retrieved_documents
        )

    retrieved_documents = retrieved_documents[:top_k]
    retrieved_documents = _inject_authority_docs(
        query=original_query,
        retrieved_documents=retrieved_documents,
        top_k=top_k,
        collection_name=collection_name,
    )
    retrieved_documents = _expand_short_or_list_chunks(
        query=original_query,
        retrieved_documents=retrieved_documents,
        collection_name=collection_name,
    )

    context = _format_context(retrieved_documents)
    auth_note = format_authority_directory_note(original_query)
    if auth_note and context:
        context = f"{auth_note}\n\n---\n\n{context}"
    state: Dict[str, Any] = {
        "query": original_query,
        "rewritten_query": " | ".join(valid_queries),
        "retrieved_documents": retrieved_documents,
        "context": context,
        "rerank_applied": rerank_applied,
        "best_rerank_score": best_rerank_score,
        "collection_name": collection_name,
        "top_k": top_k,
    }
    if not retrieved_documents:
        state["answer"] = NO_DOCUMENTS_MESSAGE
    return state


_ANSWER_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


def _strip_think_tags(text: str) -> str:
    """Remove Qwen3 <think>...</think> reasoning blocks so only the final answer is returned."""
    if not text:
        return text
    cleaned = _THINK_BLOCK_RE.sub("", text)
    if "<think>" in cleaned.lower():
        cleaned = re.split(r"<think>", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    return cleaned.strip()


def _completion_kwargs(model: str, messages: List[Dict[str, str]], stream: bool = False) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {"model": model, "messages": messages}
    if stream:
        kwargs["stream"] = True
    if "qwen3" in (model or "").lower():
        kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
    return kwargs


def post_check_answer(answer: str, context: str) -> str:
    """Drop any sentence that introduces an ungrounded email address absent from context."""
    if not answer or not context:
        return answer
    norm_ctx = (
        context.lower()
        .replace("[at]", "@")
        .replace("[dot]", ".")
        .replace("(at)", "@")
        .replace("(dot)", ".")
    )
    emails = _ANSWER_EMAIL_RE.findall(answer)
    bad_emails = [em for em in emails if em.lower() not in norm_ctx]
    if not bad_emails:
        return answer
    kept_lines: List[str] = []
    for line in answer.splitlines():
        if any(em in line for em in bad_emails):
            continue
        kept_lines.append(line)
    cleaned = "\n".join(kept_lines).strip()
    return cleaned or answer


_TOKENIZER: Any | None = None


def _get_tokenizer() -> Any | None:
    global _TOKENIZER
    if _TOKENIZER is not None:
        return _TOKENIZER
    try:
        from transformers import AutoTokenizer

        for candidate in ("Qwen/Qwen3-14B-AWQ", "Qwen/Qwen2.5-0.5B-Instruct"):
            try:
                _TOKENIZER = AutoTokenizer.from_pretrained(candidate, local_files_only=True)
                return _TOKENIZER
            except Exception:
                continue
    except Exception:
        pass
    _TOKENIZER = False
    return None


def count_tokens(text: str) -> int:
    if not text:
        return 0
    tok = _get_tokenizer()
    if tok:
        try:
            return len(tok.encode(text))
        except Exception:
            pass
    return max(1, (len(text) + 2) // 3)


def fit_messages_to_token_budget(
    messages: List[Dict[str, str]],
    max_output_tokens: int = 380,
    max_model_len: int | None = None,
) -> List[Dict[str, str]]:
    """
    Ensure total input tokens + max_output_tokens + chat template overhead fit within max_model_len (4096).
    Drops oldest chat_history turns first, then drops lowest-ranked context blocks ('---').
    """
    limit = (max_model_len or int(getattr(app_config, "MAX_MODEL_LEN", 4096))) - max_output_tokens - 160
    limit = max(512, limit)

    def _msg_tokens(msgs: List[Dict[str, str]]) -> int:
        return sum(count_tokens(m.get("content", "")) + 8 for m in msgs)

    out = [dict(m) for m in messages]
    # 1. Drop oldest history turns (keep index 0 system and index -1 current user)
    while len(out) > 2 and _msg_tokens(out) > limit:
        out.pop(1)

    if _msg_tokens(out) <= limit:
        return out

    # 2. Drop lowest-ranked context blocks from the final user message
    user_msg = out[-1]["content"]
    if "\n\n---\n\n" in user_msg:
        blocks = user_msg.split("\n\n---\n\n")
        while len(blocks) > 1 and _msg_tokens(out[:-1] + [{"role": "user", "content": "\n\n---\n\n".join(blocks)}]) > limit:
            # Drop second-to-last block first to preserve tail/question if embedded
            drop_idx = len(blocks) - 2 if len(blocks) > 2 else len(blocks) - 1
            blocks.pop(drop_idx)
        out[-1]["content"] = "\n\n---\n\n".join(blocks)

    # 3. Hard character trim on user message if still over budget
    while _msg_tokens(out) > limit and len(out[-1]["content"]) > 400:
        cur = out[-1]["content"]
        out[-1]["content"] = cur[: max(400, int(len(cur) * 0.8))]
    return out


_FRIENDLY_LLM_ERROR = (
    "The StudentBuddy language model is temporarily slow or unreachable. "
    "Please try again in a few moments."
)

_SITUATIONAL_RE = re.compile(
    r"\b(?:what\s+happens|will\s+this\s+work|can\s+(?:she|he|they)|is\s+(?:the\s+)?student\s+eligible|"
    r"what\s+penalt(?:y|ies)|what\s+are\s+(?:her|his)\s+options|what\s+will\s+(?:it|the\s+student)\s+cost|"
    r"what\s+consequences|what\s+support\s+can|i\s+have\s+\d|a\s+student\s+(?:has|is|was|with|admitted|whose|fractures|caught|skipped|could\s+not)|"
    r"an\s+(?:industry|m\.?\s*sc|m\.?\s*tech)|cpi\s+of\s+\d|spi\s+(?:is|of)\s+\d)\b",
    re.I,
)
_LONG_RE = re.compile(
    r"\b(?:describe|explain|compare|eligibility\s+and\s+selection|structure\s+and\s+eligibility|"
    r"rules\s+students\s+must\s+follow|composition\s+and\s+responsibilities|step-by-step|"
    r"purposes,\s*limits|in\s+detail|detailed|elaborate|full\s+policy|salary,\s*teaching\s+load)\b",
    re.I,
)


def classify_question_type(query: str) -> str:
    """Classify a query into Short, Long, or Situational."""
    q = (query or "").strip()
    if _SITUATIONAL_RE.search(q):
        return "Situational"
    if _LONG_RE.search(q) or len(q.split()) >= 18:
        return "Long"
    return "Short"


def token_budget_for_type(qtype: str) -> int:
    return {"Short": 250, "Long": 700, "Situational": 600}.get(qtype, 450)


def _ends_mid_sentence(text: str) -> bool:
    s = (text or "").rstrip()
    if not s:
        return False
    return s[-1] not in ".!?*`)]\"'"


def _trim_to_last_sentence(text: str) -> str:
    s = (text or "").rstrip()
    m = list(re.finditer(r"[.!?](?=\s|$)", s))
    if m:
        return s[: m[-1].end()] + " Ask me to continue for the rest."
    return s + " Ask me to continue for the rest."


def verify_situational_arithmetic(answer: str) -> str:
    """Check explicit simple arithmetic (A + B = C, A x B = C) in situational answers."""
    if not answer:
        return answer
    # Check patterns like "2,500 + 1,000 = 3,500" or "4 x 300 = 1,200"
    def _num(s: str) -> float:
        return float(s.replace(",", ""))

    m_add = re.search(r"([\d,]+)\s*\+\s*([\d,]+)\s*=\s*(?:Rs\.?\s*)?([\d,]+)", answer)
    if m_add:
        a, b, c = _num(m_add.group(1)), _num(m_add.group(2)), _num(m_add.group(3))
        if abs((a + b) - c) > 1e-6:
            return answer + f"\n\n*(Arithmetic check note: {int(a)} + {int(b)} = {int(a + b)}.)*"
    m_mul = re.search(r"([\d,]+(?:\.\d+)?)\s*[x×\*]\s*([\d,]+(?:\.\d+)?)\s*=\s*(?:Rs\.?\s*)?([\d,]+(?:\.\d+)?)", answer)
    if m_mul:
        a, b, c = _num(m_mul.group(1)), _num(m_mul.group(2)), _num(m_mul.group(3))
        if abs((a * b) - c) > 1e-2:
            return answer + f"\n\n*(Arithmetic check note: {a:g} × {b:g} = {a * b:g}.)*"
    return answer


def _generate_answer(query: str, context: str, chat_history: List[Dict[str, str]] = None) -> str:
    # Ask the model for the final response using the retrieved context within token budget.
    client = _get_openai_client()
    chat_history = chat_history or []
    use_concise = bool(getattr(app_config, "CONCISE_SYNTHESIS", False))
    sys_prompt = CONCISE_SYSTEM_PROMPT if use_concise else SYSTEM_PROMPT
    user_tmpl = CONCISE_USER_PROMPT_TEMPLATE if use_concise else USER_PROMPT_TEMPLATE
    qtype = classify_question_type(query)
    max_out = token_budget_for_type(qtype)

    messages = [
        {"role": "system", "content": sys_prompt},
    ]
    messages.extend(chat_history)
    user_content = user_tmpl.format(query=query, context=context)
    user_content += f"\nQuestion type: {qtype}."
    messages.append({"role": "user", "content": user_content})
    messages = fit_messages_to_token_budget(messages, max_output_tokens=max_out)
    model = _get_generation_model()
    comp_kwargs = _completion_kwargs(model, messages, stream=False)
    comp_kwargs["max_tokens"] = max_out
    comp_kwargs.setdefault("timeout", 45)
    try:
        try:
            response = client.chat.completions.create(
                **comp_kwargs,
                extra_body={"repetition_penalty": 1.15},
            )
        except Exception:
            response = client.chat.completions.create(**comp_kwargs)
    except Exception as exc:
        LOGGER.error("LLM generation failed: %s", exc)
        return _FRIENDLY_LLM_ERROR
    from app.services.guardrails import has_repetition_or_contradiction, validate_and_sanitize_output

    choice = response.choices[0]
    raw_text = choice.message.content or ""
    finish_reason = getattr(choice, "finish_reason", None)

    if finish_reason == "length" or (isinstance(finish_reason, str) and len(raw_text.split()) >= 20 and _ends_mid_sentence(raw_text)):
        cont_msgs = fit_messages_to_token_budget(
            messages
            + [
                {"role": "assistant", "content": raw_text},
                {"role": "user", "content": "Finish the incomplete sentence and remaining key points concisely in 2 to 4 sentences."},
            ],
            max_output_tokens=220,
        )
        cont_kwargs = _completion_kwargs(model, cont_msgs, stream=False)
        cont_kwargs["max_tokens"] = 220
        cont_kwargs.setdefault("timeout", 30)
        try:
            cont_resp = client.chat.completions.create(**cont_kwargs)
            cont_txt = _strip_think_tags(cont_resp.choices[0].message.content or "")
            if cont_txt:
                raw_text = (raw_text.rstrip() + " " + cont_txt.lstrip()).strip()
        except Exception:
            pass
        if _ends_mid_sentence(raw_text):
            raw_text = _trim_to_last_sentence(raw_text)

    issue = has_repetition_or_contradiction(raw_text)
    if issue:
        LOGGER.warning("Detected %s in generated answer; regenerating once.", issue)
        retry_msgs = fit_messages_to_token_budget(
            messages + [
                {
                    "role": "system",
                    "content": "Your previous draft had repetition or self-contradiction. Rewrite concisely without repeating any sentence.",
                }
            ],
            max_output_tokens=max_out,
        )
        retry_kwargs = _completion_kwargs(model, retry_msgs, stream=False)
        retry_kwargs["max_tokens"] = max_out
        retry_kwargs.setdefault("timeout", 45)
        try:
            retry_resp = client.chat.completions.create(
                **retry_kwargs,
                extra_body={"repetition_penalty": 1.2},
            )
            raw_text = retry_resp.choices[0].message.content or raw_text
        except Exception:
            pass

    answer = validate_and_sanitize_output(
        raw_text,
        context=context if use_concise else "",
        query=query,
    )
    if qtype == "Situational":
        answer = verify_situational_arithmetic(answer)
    return answer


def _stream_answer_tokens(query: str, context: str, chat_history: List[Dict[str, str]] = None) -> Iterable[str]:
    # Stream response tokens from the model and return the full answer.
    client = _get_openai_client()
    chat_history = chat_history or []
    use_concise = bool(getattr(app_config, "CONCISE_SYNTHESIS", False))
    sys_prompt = CONCISE_SYSTEM_PROMPT if use_concise else SYSTEM_PROMPT
    user_tmpl = CONCISE_USER_PROMPT_TEMPLATE if use_concise else USER_PROMPT_TEMPLATE
    qtype = classify_question_type(query)
    max_out = token_budget_for_type(qtype)

    messages = [
        {"role": "system", "content": sys_prompt},
    ]
    messages.extend(chat_history)
    user_content = user_tmpl.format(query=query, context=context)
    user_content += f"\nQuestion type: {qtype}."
    messages.append({"role": "user", "content": user_content})
    messages = fit_messages_to_token_budget(messages, max_output_tokens=max_out)
    model = _get_generation_model()
    stream_kwargs = _completion_kwargs(model, messages, stream=True)
    stream_kwargs["max_tokens"] = max_out
    stream_kwargs.setdefault("timeout", 45)
    try:
        response = client.chat.completions.create(**stream_kwargs)
    except Exception as exc:
        LOGGER.error("LLM streaming failed: %s", exc)
        yield _FRIENDLY_LLM_ERROR
        return

    answer_parts: List[str] = []
    pending = ""
    in_think = False
    checked_prefix = False

    for chunk in response:
        token = _extract_stream_text(chunk)
        if not token:
            continue
        if in_think:
            pending += token
            end_idx = pending.lower().find("</think>")
            if end_idx != -1:
                after = pending[end_idx + len("</think>") :].lstrip("\r\n ")
                in_think = False
                pending = ""
                if after:
                    answer_parts.append(after)
                    yield after
            continue

        if not checked_prefix:
            pending += token
            stripped = pending.lstrip()
            if stripped.lower().startswith("<think>"):
                in_think = True
                checked_prefix = True
                end_idx = pending.lower().find("</think>")
                if end_idx != -1:
                    after = pending[end_idx + len("</think>") :].lstrip("\r\n ")
                    in_think = False
                    pending = ""
                    if after:
                        answer_parts.append(after)
                        yield after
                continue
            if len(stripped) < 7 and "<think>".startswith(stripped.lower()):
                continue
            checked_prefix = True
            out = pending
            pending = ""
            answer_parts.append(out)
            yield out
            continue

        answer_parts.append(token)
        yield token

    if pending and not in_think:
        answer_parts.append(pending)
        yield pending

    full_streamed = "".join(answer_parts).strip()
    if full_streamed and len(full_streamed.split()) >= 20 and _ends_mid_sentence(full_streamed):
        cont_msgs = fit_messages_to_token_budget(
            messages
            + [
                {"role": "assistant", "content": full_streamed},
                {"role": "user", "content": "Finish the incomplete sentence and remaining key points concisely in 2 to 4 sentences."},
            ],
            max_output_tokens=200,
        )
        cont_kwargs = _completion_kwargs(model, cont_msgs, stream=False)
        cont_kwargs["max_tokens"] = 200
        cont_kwargs.setdefault("timeout", 25)
        try:
            cont_resp = client.chat.completions.create(**cont_kwargs)
            cont_txt = _strip_think_tags(cont_resp.choices[0].message.content or "")
            if cont_txt:
                suffix = " " + cont_txt.lstrip()
                answer_parts.append(suffix)
                yield suffix
        except Exception:
            pass

    return "".join(answer_parts).strip()


def _extract_stream_text(chunk: Any) -> str:
    # Handle both OpenAI chunk objects and simple dict-based test doubles.
    if isinstance(chunk, dict):
        choices = chunk.get("choices") or []
        if not choices:
            return ""
        delta = choices[0].get("delta") or {}
        return delta.get("content") or ""

    choices = getattr(chunk, "choices", None) or []
    if not choices:
        return ""

    delta = getattr(choices[0], "delta", None)
    if delta is None:
        return ""

    return getattr(delta, "content", "") or ""


def run_rag_query(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    rerank: bool = False,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> Dict[str, Any]:
    # Execute the full RAG flow and return a structured response.
    state = _prepare_state(
        query=query,
        top_k=top_k,
        rerank=rerank,
        collection_name=collection_name,
    )

    if "answer" in state:
        return state

    state["answer"] = _generate_answer(query=query, context=state["context"])
    return state
