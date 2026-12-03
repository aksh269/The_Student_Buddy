from __future__ import annotations

import re
from typing import Dict, List, Tuple


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_TABLE_LINE_RE = re.compile(r"^\s*\|.*\|\s*$")


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """Parse simple YAML front-matter if present, returning (metadata_dict, body_text)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text or "", flags=re.S)
    if not m:
        return {}, text or ""
    raw_fm, body = m.group(1), m.group(2)
    meta: Dict[str, str] = {}
    for line in raw_fm.splitlines():
        if ":" not in line or line.lstrip().startswith("-"):
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, body


def _split_preserving_tables(block: str, max_chars: int, overlap_chars: int) -> List[str]:
    """Split a section body into chunks of <= max_chars while keeping markdown tables intact."""
    lines = block.splitlines()
    segments: List[str] = []
    buf: List[str] = []
    in_table = False

    for line in lines:
        is_tbl = bool(_TABLE_LINE_RE.match(line))
        if is_tbl != in_table and buf:
            segments.append("\n".join(buf).strip())
            buf = []
        in_table = is_tbl
        buf.append(line)
    if buf:
        segments.append("\n".join(buf).strip())

    chunks: List[str] = []
    current = ""
    for seg in segments:
        if not seg:
            continue
        if len(current) + len(seg) + 2 <= max_chars:
            current = f"{current}\n\n{seg}".strip() if current else seg
        else:
            if current:
                chunks.append(current)
            if len(seg) <= max_chars or _TABLE_LINE_RE.match(seg.splitlines()[0]):
                # Keep tables intact even if slightly larger than max_chars
                current = seg
            else:
                # Split oversized prose paragraphs by sentences/words
                words = seg.split(" ")
                part = ""
                for w in words:
                    if len(part) + len(w) + 1 <= max_chars:
                        part = f"{part} {w}".strip() if part else w
                    else:
                        if part:
                            chunks.append(part)
                        tail = part[-overlap_chars:] if overlap_chars and len(part) > overlap_chars else ""
                        part = f"{tail} {w}".strip() if tail else w
                current = part
    if current:
        chunks.append(current)
    return chunks


def chunk_markdown_with_breadcrumbs(
    text: str,
    doc_title: str = "",
    programme: str = "ALL",
    academic_year: str = "",
    max_chars: int = 1200,
    overlap_chars: int = 150,
) -> List[Tuple[str, str]]:
    """
    Structure-aware markdown chunker:
    - Splits by markdown headings (# .. ####)
    - Keeps markdown tables intact
    - Prepends breadcrumb: 'Doc title > Section > Sub-section | programme | year'
    Returns list of (chunk_text, section_breadcrumb).
    """
    fm, body = parse_frontmatter(text)
    title = doc_title or fm.get("title") or "Document"
    prog = fm.get("programme") or programme or "ALL"
    year = fm.get("academic_year") or fm.get("effective_from") or academic_year or ""

    heading_stack: List[Tuple[int, str]] = []
    sections: List[Tuple[str, List[str]]] = []
    current_lines: List[str] = []
    current_crumb = title

    for line in body.splitlines():
        hm = _HEADING_RE.match(line)
        if hm:
            if any(ln.strip() for ln in current_lines):
                sections.append((current_crumb, current_lines))
                current_lines = []
            level = len(hm.group(1))
            h_text = hm.group(2).strip("* ").strip()
            heading_stack = [(lvl, txt) for lvl, txt in heading_stack if lvl < level]
            heading_stack.append((level, h_text))
            parts = [title] + [txt for _, txt in heading_stack if txt.lower() != title.lower()]
            current_crumb = " > ".join(parts)
        else:
            current_lines.append(line)

    if any(ln.strip() for ln in current_lines):
        sections.append((current_crumb, current_lines))

    if not sections and body.strip():
        sections.append((title, body.splitlines()))

    meta_suffix = f" | {prog}" + (f" | {year}" if year else "")
    results: List[Tuple[str, str]] = []
    for crumb, lines in sections:
        sec_text = "\n".join(lines).strip()
        if not sec_text:
            continue
        header = f"[{crumb}{meta_suffix}]"
        for piece in _split_preserving_tables(sec_text, max_chars=max_chars, overlap_chars=overlap_chars):
            results.append((f"{header}\n{piece}", crumb))
    return results
