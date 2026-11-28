from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from sentence_transformers import SentenceTransformer

from app.db.database import get_document_audit_logs, log_document_action
from app.services.llm_client import generate_document_metadata
from app.services.text_utils import normalize_text, split_document
from db.get_connection import get_chroma_client

LOGGER = logging.getLogger(__name__)

CHROMA_COLLECTION_NAME = "documents_collection"
EMBED_MODEL = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-m3")

_EMBEDDER: SentenceTransformer | None = None


def get_base_documents_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "db" / "document" / "daiict_document"


def get_chroma_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "db" / "chroma_db"


def get_shared_embedder() -> SentenceTransformer:
    global _EMBEDDER
    if _EMBEDDER is None:
        device = os.getenv("RAG_EMBED_DEVICE")
        if not device:
            try:
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"
        LOGGER.info("Loading embedding model %s on %s...", EMBED_MODEL, device)
        try:
            _EMBEDDER = SentenceTransformer(EMBED_MODEL, device=device, local_files_only=True)
        except Exception:
            _EMBEDDER = SentenceTransformer(EMBED_MODEL, device=device)
    return _EMBEDDER


def get_chroma_collection():
    client = get_chroma_client(persist_dir=str(get_chroma_dir()))
    return client.get_or_create_collection(name=CHROMA_COLLECTION_NAME)


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Extracts YAML frontmatter if present and returns (frontmatter_dict, remaining_body)."""
    text = text.strip()
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            raw_frontmatter = parts[1].strip()
            body = parts[2].strip()
            try:
                parsed = yaml.safe_load(raw_frontmatter)
                if isinstance(parsed, dict):
                    return parsed, body
            except Exception:
                pass
    return {}, text


def compute_text_stats(text: str) -> Dict[str, int]:
    lines = text.splitlines()
    words = re.findall(r"\b\w+\b", text)
    return {
        "line_count": len(lines),
        "word_count": len(words),
        "char_count": len(text),
    }


def extract_text_from_file(file_path: Path) -> str:
    """Extracts text from PDF, Word (.docx/.doc), or Markdown/Plain text."""
    ext = file_path.suffix.lower()

    if ext == ".pdf":
        txt = []
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                for p in pdf.pages:
                    t = p.extract_text()
                    if t:
                        txt.append(t)
        except Exception:
            pass

        if not txt:
            try:
                import pypdf
                with open(file_path, "rb") as f:
                    reader = pypdf.PdfReader(f)
                    for page in reader.pages:
                        t = page.extract_text()
                        if t:
                            txt.append(t)
            except Exception:
                pass
        return "\n".join(txt).strip()

    elif ext in {".docx", ".doc"}:
        try:
            import docx
            d = docx.Document(file_path)
            parts = [x.text for x in d.paragraphs if x.text.strip()]
            for table in d.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        parts.append(" | ".join(cells))
            return "\n".join(parts).strip()
        except Exception as exc:
            LOGGER.warning("Could not parse Word document %s: %s", file_path, exc)
            return ""

    else:
        return file_path.read_text(encoding="utf-8", errors="ignore").strip()


def list_documents(
    search: str = "",
    category: str = "",
    file_type: str = "",
    limit: int = 1000,
    offset: int = 0,
) -> Dict[str, Any]:
    """
    Lists documents available in the knowledge base, aggregating metadata from
    metadata_log.jsonl, the filesystem, and ChromaDB.
    """
    base_dir = get_base_documents_dir()
    meta_log_path = base_dir / "metadata_log.jsonl"

    log_records: Dict[str, Dict[str, Any]] = {}
    if meta_log_path.exists():
        try:
            with open(meta_log_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                        f_name = record.get("file")
                        if f_name:
                            log_records[f_name] = record
                    except Exception:
                        continue
        except Exception as exc:
            LOGGER.warning("Could not read metadata_log.jsonl: %s", exc)

    all_files = []
    if base_dir.exists():
        for path in base_dir.rglob("*"):
            if path.is_file() and not path.name.startswith(".") and path.name != "metadata_log.jsonl":
                suffix = path.suffix.lower()
                if suffix in {".md", ".pdf", ".docx", ".doc", ".txt"}:
                    all_files.append(path)

    all_files.sort(key=lambda p: str(p.relative_to(base_dir)))

    docs_list = []
    for file_path in all_files:
        rel_path = file_path.relative_to(base_dir).as_posix()
        cat = rel_path.split("/")[0] if "/" in rel_path else "general"
        ext = file_path.suffix.lower()

        if category and category.lower() != "all" and cat.lower() != category.lower():
            continue
        if file_type and file_type.lower() != "all" and ext != (file_type if file_type.startswith(".") else f".{file_type}"):
            continue

        log_data = log_records.get(file_path.name, {})
        title = log_data.get("title") or file_path.name
        doc_type = log_data.get("document_type") or "Document"
        summary = log_data.get("summary") or ""
        keywords = log_data.get("keywords") or []
        chunks_count = log_data.get("chunks", 0)

        if search:
            query = search.lower()
            haystack = f"{rel_path} {title} {doc_type} {summary} {' '.join(keywords)}".lower()
            if query not in haystack:
                continue

        try:
            stat = file_path.stat()
            size_bytes = stat.st_size
            mod_time = datetime.fromtimestamp(stat.st_mtime).isoformat()
        except OSError:
            size_bytes = 0
            mod_time = ""

        docs_list.append({
            "source_path": rel_path,
            "filename": file_path.name,
            "category": cat,
            "file_type": ext.replace(".", ""),
            "is_md": ext == ".md",
            "title": title,
            "document_type": doc_type,
            "summary": summary,
            "keywords": keywords,
            "chunk_count": chunks_count,
            "size_bytes": size_bytes,
            "updated_at": mod_time or log_data.get("time", ""),
        })

    total_count = len(docs_list)
    effective_limit = len(docs_list) if limit <= 0 else limit
    paginated = docs_list[offset : offset + effective_limit]

    return {
        "total": total_count,
        "offset": offset,
        "limit": effective_limit,
        "documents": paginated,
    }


def get_document_details(source_path: str) -> Dict[str, Any]:
    """
    Fetches full content (extracting from PDF/Word/MD), frontmatter, filesystem stats,
    and all ChromaDB chunks for a document.
    """
    source_path = urllib.parse.unquote(source_path).strip().lstrip("/")
    base_dir = get_base_documents_dir()
    file_path = base_dir / source_path

    if not file_path.exists() or not file_path.is_file():
        matching = [p for p in base_dir.rglob(Path(source_path).name) if p.is_file()]
        if matching:
            file_path = matching[0]
            source_path = file_path.relative_to(base_dir).as_posix()
        else:
            raise FileNotFoundError(f"Document '{source_path}' does not exist on disk.")

    ext = file_path.suffix.lower()
    is_md = ext == ".md"
    raw_content = extract_text_from_file(file_path)

    frontmatter = {}
    body_text = raw_content
    if is_md:
        frontmatter, body_text = parse_frontmatter(raw_content)

    stats = compute_text_stats(raw_content)
    try:
        file_stat = file_path.stat()
        stats["size_bytes"] = file_stat.st_size
        stats["last_modified"] = datetime.fromtimestamp(file_stat.st_mtime).isoformat()
    except OSError:
        stats["size_bytes"] = len(raw_content)
        stats["last_modified"] = ""

    chunks = []
    metadata = {
        "title": file_path.name,
        "document_type": "Document",
        "summary": "",
        "keywords": [],
        "content_hash": "",
    }

    try:
        collection = get_chroma_collection()
        res = collection.get(
            where={"source_path": source_path},
            include=["documents", "metadatas"],
        )
    except Exception as exc:
        LOGGER.warning("Initial Chroma query failed for %s: %s. Refreshing connection...", source_path, exc)
        try:
            import db.get_connection
            db.get_connection._CLIENT_CACHE.clear()
            collection = get_chroma_collection()
            res = collection.get(
                where={"source_path": source_path},
                include=["documents", "metadatas"],
            )
        except Exception as retry_exc:
            LOGGER.error("ChromaDB query retry also failed: %s", retry_exc)
            res = {"ids": [], "documents": [], "metadatas": []}

    if res and res.get("ids"):
        for i, chunk_id in enumerate(res["ids"]):
            doc_text = res["documents"][i] if res.get("documents") else ""
            meta = res["metadatas"][i] if res.get("metadatas") else {}

            if i == 0:
                kw_str = meta.get("keywords", "")
                kws = [k.strip() for k in kw_str.split(",") if k.strip()] if isinstance(kw_str, str) else []
                metadata = {
                    "title": meta.get("document_title") or file_path.name,
                    "document_type": meta.get("document_type") or "Document",
                    "summary": meta.get("summary") or "",
                    "keywords": kws,
                    "content_hash": meta.get("content_hash") or "",
                }

            chunks.append({
                "id": chunk_id,
                "chunk_index": meta.get("chunk_index", i),
                "section": meta.get("section", ""),
                "char_length": len(doc_text),
                "text": doc_text,
            })

        chunks.sort(key=lambda c: c["chunk_index"])

    if frontmatter.get("title") and metadata["title"] == file_path.name:
        metadata["title"] = frontmatter["title"]

    return {
        "source_path": source_path,
        "filename": file_path.name,
        "title": metadata.get("title") or file_path.name,
        "file_type": ext.replace(".", ""),
        "is_md": is_md,
        "frontmatter": frontmatter,
        "content": raw_content,
        "stats": stats,
        "metadata": metadata,
        "chunks": chunks,
        "chunk_count": len(chunks),
    }


def upload_document(
    filename: str,
    file_bytes: bytes,
    category: str = "Academic",
    metadata_overrides: Optional[Dict[str, Any]] = None,
    admin_id: str = "admin",
) -> Dict[str, Any]:
    """
    Uploads any document format (.pdf, .docx, .doc, .md, .txt), saves it to disk,
    extracts text, generates LLM metadata, and selectively indexes its chunks into ChromaDB.
    """
    safe_filename = Path(filename).name
    ext = Path(safe_filename).suffix.lower()
    if ext not in {".pdf", ".docx", ".doc", ".md", ".txt"}:
        raise ValueError(f"Unsupported file format '{ext}'. Supported formats: .pdf, .docx, .doc, .md, .txt")

    category = category.strip() or "Academic"
    category = re.sub(r"[^\w\s-]", "", category).strip() or "Academic"

    base_dir = get_base_documents_dir()
    category_dir = base_dir / category
    category_dir.mkdir(parents=True, exist_ok=True)

    target_file = category_dir / safe_filename
    target_file.write_bytes(file_bytes)

    rel_path = target_file.relative_to(base_dir).as_posix()

    # Extract text from the uploaded document
    content = extract_text_from_file(target_file)
    if not content.strip():
        # Clean up empty file
        if target_file.exists():
            target_file.unlink()
        raise ValueError(
            f"No text could be extracted from '{safe_filename}'. "
            "If this is a PDF, please verify that it contains searchable text rather than scanned images."
        )

    file_hash = hashlib.sha256(file_bytes).hexdigest()

    metadata_overrides = metadata_overrides or {}
    title = metadata_overrides.get("title")
    doc_type = metadata_overrides.get("document_type")
    summary = metadata_overrides.get("summary")
    keywords = metadata_overrides.get("keywords")

    if not (title and doc_type and summary and keywords is not None):
        llm_meta = generate_document_metadata(content, safe_filename)
        title = title or llm_meta.get("title", safe_filename)
        doc_type = doc_type or llm_meta.get("document_type", "Document")
        summary = summary or llm_meta.get("summary", "")
        keywords = keywords if keywords is not None else llm_meta.get("keywords", [])

    final_keywords_str = ", ".join(keywords) if isinstance(keywords, list) else str(keywords)

    normalized_text = normalize_text(content)
    chunks = split_document(normalized_text)
    if not chunks:
        chunks = [content[:1200]]

    embedder = get_shared_embedder()
    embeddings = embedder.encode(
        chunks,
        batch_size=8,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    chunk_ids = []
    chunk_metas = []
    for i, c in enumerate(chunks):
        chunk_id = f"{rel_path}_{i}"
        chunk_ids.append(chunk_id)
        chunk_metas.append({
            "source_file": safe_filename,
            "source_path": rel_path,
            "chunk_index": i,
            "content_hash": file_hash,
            "document_title": title,
            "document_type": doc_type,
            "section": c.split("\n", 1)[0][:240],
            "summary": summary,
            "keywords": final_keywords_str,
        })

    collection = get_chroma_collection()
    try:
        existing = collection.get(where={"source_path": rel_path})
        if existing and existing.get("ids"):
            collection.delete(ids=existing["ids"])
    except Exception:
        pass

    collection.upsert(
        ids=chunk_ids,
        documents=chunks,
        embeddings=embeddings.tolist(),
        metadatas=chunk_metas,
    )

    meta_log_path = base_dir / "metadata_log.jsonl"
    try:
        with open(meta_log_path, "a", encoding="utf-8") as f:
            f.write(
                json.dumps({
                    "time": datetime.now().isoformat(),
                    "file": safe_filename,
                    "path": str(target_file),
                    "title": title,
                    "document_type": doc_type,
                    "summary": summary,
                    "keywords": keywords if isinstance(keywords, list) else [keywords],
                    "chunks": len(chunks),
                })
                + "\n"
            )
    except Exception as exc:
        LOGGER.warning("Could not append to metadata_log.jsonl: %s", exc)

    log_document_action(
        source_path=rel_path,
        action="upload",
        admin_id=admin_id,
        chunk_count=len(chunks),
        content_hash=file_hash,
        details=f"Uploaded {safe_filename} ({ext.upper()}) to {category} with {len(chunks)} chunks",
    )

    return {
        "status": "success",
        "source_path": rel_path,
        "filename": safe_filename,
        "file_type": ext.replace(".", ""),
        "chunk_count": len(chunks),
        "content_hash": file_hash,
        "metadata": {
            "title": title,
            "document_type": doc_type,
            "summary": summary,
            "keywords": keywords,
        },
    }


def create_document(
    filename: str,
    category: str,
    content: str,
    metadata_overrides: Optional[Dict[str, Any]] = None,
    admin_id: str = "admin",
) -> Dict[str, Any]:
    """
    Creates a new text/markdown document file, extracts metadata via the shared LLM endpoint,
    and selectively embeds its chunks into ChromaDB.
    """
    filename = filename.strip()
    if not filename:
        raise ValueError("Filename cannot be empty")
    if not (filename.endswith(".md") or filename.endswith(".txt")):
        filename += ".md"

    category = category.strip() or "Academic"
    category = re.sub(r"[^\w\s-]", "", category).strip() or "Academic"

    base_dir = get_base_documents_dir()
    category_dir = base_dir / category
    category_dir.mkdir(parents=True, exist_ok=True)

    file_path = category_dir / filename
    rel_path = file_path.relative_to(base_dir).as_posix()

    # If the document already exists on disk (e.g. re-ingesting an updated URL),
    # delegate to update_document so old ChromaDB chunks are purged before upserting.
    if file_path.exists():
        return update_document(
            source_path=rel_path,
            new_content=content,
            metadata_overrides=metadata_overrides,
            admin_id=admin_id,
        )

    content_bytes = content.encode("utf-8")
    file_hash = hashlib.sha256(content_bytes).hexdigest()

    metadata_overrides = metadata_overrides or {}
    title = metadata_overrides.get("title")
    doc_type = metadata_overrides.get("document_type")
    summary = metadata_overrides.get("summary")
    keywords = metadata_overrides.get("keywords")

    if not (title and doc_type and summary and keywords is not None):
        llm_meta = generate_document_metadata(content, filename)
        title = title or llm_meta.get("title", filename)
        doc_type = doc_type or llm_meta.get("document_type", "Document")
        summary = summary or llm_meta.get("summary", "")
        keywords = keywords if keywords is not None else llm_meta.get("keywords", [])

    final_keywords_str = ", ".join(keywords) if isinstance(keywords, list) else str(keywords)

    normalized_text = normalize_text(content)
    chunks = split_document(normalized_text)
    if not chunks:
        chunks = [content.strip() or "Empty document"]

    embedder = get_shared_embedder()
    embeddings = embedder.encode(
        chunks,
        batch_size=8,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    chunk_ids = []
    chunk_metas = []
    for i, c in enumerate(chunks):
        chunk_id = f"{rel_path}_{i}"
        chunk_ids.append(chunk_id)
        chunk_metas.append({
            "source_file": filename,
            "source_path": rel_path,
            "chunk_index": i,
            "content_hash": file_hash,
            "document_title": title,
            "document_type": doc_type,
            "section": c.split("\n", 1)[0][:240],
            "summary": summary,
            "keywords": final_keywords_str,
        })

    collection = get_chroma_collection()
    collection.upsert(
        ids=chunk_ids,
        documents=chunks,
        embeddings=embeddings.tolist(),
        metadatas=chunk_metas,
    )

    file_path.write_text(content, encoding="utf-8")

    meta_log_path = base_dir / "metadata_log.jsonl"
    try:
        with open(meta_log_path, "a", encoding="utf-8") as f:
            f.write(
                json.dumps({
                    "time": datetime.now().isoformat(),
                    "file": filename,
                    "path": str(file_path),
                    "title": title,
                    "document_type": doc_type,
                    "summary": summary,
                    "keywords": keywords if isinstance(keywords, list) else [keywords],
                    "chunks": len(chunks),
                })
                + "\n"
            )
    except Exception as exc:
        LOGGER.warning("Could not append to metadata_log.jsonl: %s", exc)

    log_document_action(
        source_path=rel_path,
        action="create",
        admin_id=admin_id,
        chunk_count=len(chunks),
        content_hash=file_hash,
        details=f"Created {filename} in {category} with {len(chunks)} chunks",
    )

    return {
        "status": "success",
        "source_path": rel_path,
        "filename": filename,
        "chunk_count": len(chunks),
        "content_hash": file_hash,
        "metadata": {
            "title": title,
            "document_type": doc_type,
            "summary": summary,
            "keywords": keywords,
        },
    }


def update_document(
    source_path: str,
    new_content: str,
    metadata_overrides: Optional[Dict[str, Any]] = None,
    admin_id: str = "admin",
) -> Dict[str, Any]:
    """
    Strict Selective Update:
    1. Re-generates metadata using the shared LLM endpoint (or respects manual edits).
    2. Deletes existing chunks for THIS document ONLY from ChromaDB.
    3. Re-splits and embeds ONLY the new chunks.
    4. Upserts new chunks to ChromaDB.
    5. Saves content to disk and updates audit logs.
    """
    source_path = urllib.parse.unquote(source_path).strip().lstrip("/")
    base_dir = get_base_documents_dir()
    file_path = base_dir / source_path

    if not file_path.exists():
        matching = [p for p in base_dir.rglob(Path(source_path).name) if p.is_file()]
        if matching:
            file_path = matching[0]
            source_path = file_path.relative_to(base_dir).as_posix()
        else:
            raise FileNotFoundError(f"Document '{source_path}' does not exist.")

    content_bytes = new_content.encode("utf-8")
    new_hash = hashlib.sha256(content_bytes).hexdigest()

    metadata_overrides = metadata_overrides or {}
    title = metadata_overrides.get("title")
    doc_type = metadata_overrides.get("document_type")
    summary = metadata_overrides.get("summary")
    keywords = metadata_overrides.get("keywords")

    if not (title and doc_type and summary and keywords is not None):
        llm_meta = generate_document_metadata(new_content, file_path.name)
        title = title or llm_meta.get("title", file_path.name)
        doc_type = doc_type or llm_meta.get("document_type", "Document")
        summary = summary or llm_meta.get("summary", "")
        keywords = keywords if keywords is not None else llm_meta.get("keywords", [])

    final_keywords_str = ", ".join(keywords) if isinstance(keywords, list) else str(keywords)

    normalized_text = normalize_text(new_content)
    new_chunks = split_document(normalized_text)

    if not new_chunks:
        new_chunks = [new_content.strip() or "Empty document"]

    collection = get_chroma_collection()

    try:
        existing = collection.get(where={"source_path": source_path})
        if existing and existing.get("ids"):
            collection.delete(ids=existing["ids"])
            LOGGER.info("Purged %d old chunks for '%s' from ChromaDB", len(existing["ids"]), source_path)
    except Exception as del_err:
        LOGGER.warning("Could not purge existing chunks (may be new document): %s", del_err)

    embedder = get_shared_embedder()
    embeddings = embedder.encode(
        new_chunks,
        batch_size=8,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    chunk_ids = []
    chunk_metas = []
    for i, c in enumerate(new_chunks):
        chunk_id = f"{source_path}_{i}"
        chunk_ids.append(chunk_id)
        chunk_metas.append({
            "source_file": file_path.name,
            "source_path": source_path,
            "chunk_index": i,
            "content_hash": new_hash,
            "document_title": title,
            "document_type": doc_type,
            "section": c.split("\n", 1)[0][:240],
            "summary": summary,
            "keywords": final_keywords_str,
        })

    collection.upsert(
        ids=chunk_ids,
        documents=new_chunks,
        embeddings=embeddings.tolist(),
        metadatas=chunk_metas,
    )
    LOGGER.info("Indexed %d new chunks for '%s' in ChromaDB", len(new_chunks), source_path)

    # If it is editable text or markdown, write to disk
    if file_path.suffix.lower() in {".md", ".txt"}:
        file_path.write_text(new_content, encoding="utf-8")

    meta_log_path = base_dir / "metadata_log.jsonl"
    try:
        with open(meta_log_path, "a", encoding="utf-8") as f:
            f.write(
                json.dumps({
                    "time": datetime.now().isoformat(),
                    "file": file_path.name,
                    "path": str(file_path),
                    "title": title,
                    "document_type": doc_type,
                    "summary": summary,
                    "keywords": keywords if isinstance(keywords, list) else [keywords],
                    "chunks": len(new_chunks),
                })
                + "\n"
            )
    except Exception as exc:
        LOGGER.warning("Could not append to metadata_log.jsonl: %s", exc)

    log_document_action(
        source_path=source_path,
        action="update",
        admin_id=admin_id,
        chunk_count=len(new_chunks),
        content_hash=new_hash,
        details=f"Title: {title} | Chunks: {len(new_chunks)}",
    )

    return {
        "status": "success",
        "source_path": source_path,
        "chunk_count": len(new_chunks),
        "content_hash": new_hash,
        "metadata": {
            "title": title,
            "document_type": doc_type,
            "summary": summary,
            "keywords": keywords,
        },
    }


def delete_document(source_path: str, admin_id: str = "admin") -> Dict[str, Any]:
    """Deletes all chunks for a document from ChromaDB and logs the action."""
    source_path = urllib.parse.unquote(source_path).strip().lstrip("/")
    collection = get_chroma_collection()
    purged_count = 0

    try:
        existing = collection.get(where={"source_path": source_path})
        if existing and existing.get("ids"):
            purged_count = len(existing["ids"])
            collection.delete(ids=existing["ids"])
            LOGGER.info("Deleted %d chunks for '%s' from ChromaDB", purged_count, source_path)
    except Exception as exc:
        LOGGER.warning("Error deleting chunks from ChromaDB: %s", exc)

    log_document_action(
        source_path=source_path,
        action="delete",
        admin_id=admin_id,
        chunk_count=purged_count,
        content_hash="",
        details=f"Deleted {purged_count} chunks from ChromaDB",
    )

    return {
        "status": "success",
        "source_path": source_path,
        "deleted_chunks": purged_count,
    }
