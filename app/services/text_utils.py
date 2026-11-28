from __future__ import annotations

import re
import unicodedata
from typing import List

from langchain_text_splitters import RecursiveCharacterTextSplitter

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 180

splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", "; ", " ", ""],
)

_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+\S|(?:\*{0,2}\s*)?\d+(?:\.\d+){0,4}[.)]?\s+[A-Z][^.!?]{2,}\s*\*{0,2})"
)


def normalize_text(text: str) -> str:
    """Normalize layout noise without adding descriptions or metadata."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = re.sub(r"(?<=[A-Za-z])-\n(?=[a-z])", "", text)
    lines = []
    for line in text.split("\n"):
        lines.append(re.sub(r"[ \t]+", " ", line).strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def split_document(text: str) -> List[str]:
    """Split by headings first, then by paragraph and sentence boundaries."""
    normalized = normalize_text(text)
    if not normalized:
        return []

    sections = []
    current = []
    for line in normalized.split("\n"):
        if current and _HEADING_RE.match(line):
            sections.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        sections.append("\n".join(current).strip())

    chunks = []
    for section in sections:
        if len(section) <= CHUNK_SIZE:
            chunks.append(section)
            continue
        heading = section.split("\n", 1)[0]
        for part in splitter.split_text(section):
            if part != heading and not part.startswith(heading):
                part = f"{heading}\n{part}"
            chunks.append(part)
    return [chunk.strip() for chunk in chunks if chunk.strip()]
