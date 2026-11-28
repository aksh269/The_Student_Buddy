from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field

from app.api.auth import require_admin
from app.db.database import get_document_audit_logs
from app.services.document_manager import (
    create_document,
    delete_document,
    get_document_details,
    list_documents,
    update_document,
    upload_document,
)
from app.services.llm_client import generate_document_metadata
from app.services.web_to_md import convert_url_to_markdown

LOGGER = logging.getLogger(__name__)

document_router = APIRouter(prefix="/documents", tags=["documents"])


# ---------------- SCHEMAS ----------------

class CreateDocumentRequest(BaseModel):
    filename: str = Field(min_length=1, description="Filename (e.g. scholarship_guidelines.md)")
    category: str = Field(default="Academic", description="Target folder/category")
    content: str = Field(min_length=1, description="Full text content in Markdown")
    title: Optional[str] = None
    document_type: Optional[str] = None
    summary: Optional[str] = None
    keywords: Optional[List[str]] = None


class DocumentUpdateRequest(BaseModel):
    content: str = Field(min_length=1, description="Full updated text of the document")
    title: Optional[str] = None
    document_type: Optional[str] = None
    summary: Optional[str] = None
    keywords: Optional[List[str]] = None


class PreviewMetadataRequest(BaseModel):
    content: str = Field(min_length=1)
    filename: str = Field(default="document.md")


class UrlPreviewRequest(BaseModel):
    url: str = Field(min_length=1, description="College webpage URL to fetch and convert to Markdown")
    category: str = Field(default="Academic")
    use_js_render: bool = False
    clean_with_llm: bool = False


class UrlIngestRequest(BaseModel):
    url: str = Field(min_length=1)
    category: str = Field(default="Academic")
    filename: Optional[str] = None
    content: Optional[str] = None
    title: Optional[str] = None
    document_type: Optional[str] = None
    summary: Optional[str] = None
    keywords: Optional[List[str]] = None
    use_js_render: bool = False
    clean_with_llm: bool = False


# ---------------- ROUTES (ADMIN ONLY) ----------------

@document_router.get("")
def get_documents_list(
    search: str = Query(default="", description="Search keyword in title, summary, or path"),
    category: str = Query(default="", description="Category folder filter"),
    file_type: str = Query(default="", description="Filter by file extension: md, pdf, docx, txt"),
    limit: int = Query(default=1000, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Lists all documents in the knowledge base and their indexing state."""
    return list_documents(
        search=search,
        category=category,
        file_type=file_type,
        limit=limit,
        offset=offset,
    )


@document_router.post("/upload")
async def upload_document_file(
    file: UploadFile = File(...),
    category: str = Form(default="Academic"),
    title: Optional[str] = Form(default=None),
    document_type: Optional[str] = Form(default=None),
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Uploads and ingests any supported document format (.pdf, .docx, .doc, .md, .txt)."""
    try:
        file_bytes = await file.read()
        filename = file.filename or "uploaded_document"
        overrides = {}
        if title:
            overrides["title"] = title
        if document_type:
            overrides["document_type"] = document_type

        return upload_document(
            filename=filename,
            file_bytes=file_bytes,
            category=category,
            metadata_overrides=overrides if overrides else None,
            admin_id=admin["id"],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        LOGGER.error("Failed to upload document '%s': %s", getattr(file, "filename", "unknown"), exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload document: {exc}",
        )


@document_router.post("")
def add_document(
    payload: CreateDocumentRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Creates a new text/markdown document, extracts metadata with LLM, and selectively indexes its chunks."""
    try:
        overrides = {}
        if payload.title:
            overrides["title"] = payload.title
        if payload.document_type:
            overrides["document_type"] = payload.document_type
        if payload.summary:
            overrides["summary"] = payload.summary
        if payload.keywords is not None:
            overrides["keywords"] = payload.keywords

        result = create_document(
            filename=payload.filename,
            category=payload.category,
            content=payload.content,
            metadata_overrides=overrides if overrides else None,
            admin_id=admin["id"],
        )
        return result
    except Exception as exc:
        LOGGER.error("Failed to create document '%s': %s", payload.filename, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create document: {exc}",
        )


@document_router.get("/audit/logs")
def get_audit_trail(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Retrieves audit trail of vector DB modifications."""
    logs = get_document_audit_logs(limit=limit)
    return {"logs": logs, "count": len(logs)}


@document_router.post("/preview-metadata")
def preview_metadata(
    payload: PreviewMetadataRequest,
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Uses the shared LLM endpoint to extract and preview document metadata."""
    meta = generate_document_metadata(payload.content, payload.filename)
    return {"status": "ok", "metadata": meta}


@document_router.post("/from-url/preview")
def preview_url_as_markdown(
    payload: UrlPreviewRequest,
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Dynamically fetches a college webpage (or PDF/DOCX link) and converts it to Markdown."""
    try:
        converted = convert_url_to_markdown(
            url=payload.url,
            category=payload.category,
            use_js_render=payload.use_js_render,
            clean_with_llm=payload.clean_with_llm,
        )
        return {"status": "ok", **converted}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        LOGGER.error("Failed to preview URL '%s': %s", payload.url, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch or convert URL: {exc}",
        )


@document_router.post("/from-url")
def ingest_url_document(
    payload: UrlIngestRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Converts a college webpage URL to .md (or uses the edited preview Markdown)
    and ingests it into ChromaDB using the exact same selective pipeline.
    """
    try:
        converted: Optional[Dict[str, Any]] = None
        final_content = (payload.content or "").strip()

        if not final_content:
            converted = convert_url_to_markdown(
                url=payload.url,
                category=payload.category,
                use_js_render=payload.use_js_render,
                clean_with_llm=payload.clean_with_llm,
            )
            final_content = converted["content_markdown"]

        final_filename = (
            (payload.filename or "").strip()
            or (converted["suggested_filename"] if converted else "")
            or "webpage_document.md"
        )
        final_title = (
            (payload.title or "").strip()
            or (converted["title"] if converted else "")
            or None
        )

        overrides: Dict[str, Any] = {}
        if final_title:
            overrides["title"] = final_title
        if payload.document_type:
            overrides["document_type"] = payload.document_type
        if payload.summary:
            overrides["summary"] = payload.summary
        if payload.keywords is not None:
            overrides["keywords"] = payload.keywords

        result = create_document(
            filename=final_filename,
            category=payload.category,
            content=final_content,
            metadata_overrides=overrides if overrides else None,
            admin_id=admin["id"],
        )
        if converted:
            result["extraction_method"] = converted["extraction_method"]
        result["source_url"] = payload.url
        return result
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        LOGGER.error("Failed to ingest URL '%s': %s", payload.url, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest URL document: {exc}",
        )


@document_router.get("/{doc_path:path}")
def get_document(
    doc_path: str,
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Retrieves full document text, YAML frontmatter, stats, and all ChromaDB chunks."""
    try:
        return get_document_details(doc_path)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        LOGGER.error("Failed to read document '%s': %s", doc_path, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not load document: {exc}",
        )


@document_router.put("/{doc_path:path}")
def update_existing_document(
    doc_path: str,
    payload: DocumentUpdateRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Selectively updates ONE document:
    - Extracts/uses metadata using the shared LLM inference endpoint.
    - Purges existing chunks for doc_path from ChromaDB.
    - Re-chunks and re-embeds ONLY this document.
    - Updates file on disk and SQLite audit log.
    """
    try:
        overrides = {}
        if payload.title is not None:
            overrides["title"] = payload.title
        if payload.document_type is not None:
            overrides["document_type"] = payload.document_type
        if payload.summary is not None:
            overrides["summary"] = payload.summary
        if payload.keywords is not None:
            overrides["keywords"] = payload.keywords

        result = update_document(
            source_path=doc_path,
            new_content=payload.content,
            metadata_overrides=overrides if overrides else None,
            admin_id=admin["id"],
        )
        return result
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        LOGGER.error("Failed to update document '%s': %s", doc_path, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update document: {exc}",
        )


@document_router.delete("/{doc_path:path}")
def delete_existing_document(
    doc_path: str,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    """Deletes all chunks for the specified document from ChromaDB."""
    try:
        return delete_document(source_path=doc_path, admin_id=admin["id"])
    except Exception as exc:
        LOGGER.error("Failed to delete document '%s': %s", doc_path, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document vectors: {exc}",
        )
