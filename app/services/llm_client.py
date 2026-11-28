from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

from openai import OpenAI
import requests

from app.config import (
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    resolve_openai_model,
)

LOGGER = logging.getLogger(__name__)

_OPENAI_CLIENT: OpenAI | None = None
_RESOLVED_MODEL: str | None = None


def get_openai_client() -> OpenAI:
    """Provides a shared OpenAI-compatible client connected to the inference endpoint."""
    global _OPENAI_CLIENT
    if _OPENAI_CLIENT is None:
        _OPENAI_CLIENT = OpenAI(
            base_url=OPENAI_BASE_URL,
            api_key=OPENAI_API_KEY,
        )
    return _OPENAI_CLIENT


def get_active_model() -> str:
    """Discovers and caches the active inference model served by the endpoint."""
    global _RESOLVED_MODEL
    try:
        _RESOLVED_MODEL = resolve_openai_model()
    except Exception as exc:
        LOGGER.warning("Could not dynamically resolve model from vLLM endpoint: %s", exc)
        _RESOLVED_MODEL = "default"
    return _RESOLVED_MODEL


def generate_document_metadata(text: str, filename: str) -> Dict[str, Any]:
    """
    Extracts structured metadata using the same LLM inference endpoint as the RAG assistant.
    Returns:
        {
            "title": str,
            "document_type": str,
            "summary": str,
            "keywords": List[str]
        }
    """
    client = get_openai_client()
    model = get_active_model()

    system_instruction = (
        "You are a document metadata extractor. Analyze the document excerpt and file name. "
        "Return ONLY a valid JSON object with exactly these keys: 'title', 'document_type', 'summary', 'keywords'. "
        "Do not wrap with markdown backticks or commentary."
    )

    prompt = f"""Return ONLY a valid JSON object.
{{
  "title": "<concise official title>",
  "document_type": "<e.g. Academic Policy, Guide, Course Curriculum, Announcement, etc.>",
  "summary": "<2-3 sentence overview of contents and target audience>",
  "keywords": ["<tag1>", "<tag2>", "<tag3>"]
}}

File Name: {filename}
Document Sample:
{text[:4000]}
"""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=600,
        )

        content = response.choices[0].message.content or ""
        content = content.strip()

        # Handle ```json ... ``` code blocks
        if "```" in content:
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
            if match:
                content = match.group(1)
            else:
                json_match = re.search(r"\{.*\}", content, re.DOTALL)
                if json_match:
                    content = json_match.group(0)
        else:
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                content = json_match.group(0)

        parsed = json.loads(content)
        keywords = parsed.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [k.strip() for k in keywords.split(",") if k.strip()]
        elif not isinstance(keywords, list):
            keywords = []

        return {
            "title": str(parsed.get("title") or filename).strip(),
            "document_type": str(parsed.get("document_type") or "Document").strip(),
            "summary": str(parsed.get("summary") or "").strip(),
            "keywords": [str(k).strip() for k in keywords if str(k).strip()],
        }

    except Exception as exc:
        LOGGER.warning("LLM metadata extraction failed for %s: %s. Using heuristic fallback.", filename, exc)
        first_line = text.split("\n", 1)[0].replace("#", "").strip()
        fallback_title = first_line if first_line and len(first_line) < 100 else filename
        return {
            "title": fallback_title,
            "document_type": "Document",
            "summary": text[:250].replace("\n", " ").strip() + ("..." if len(text) > 250 else ""),
            "keywords": [filename.split(".")[0]],
        }
