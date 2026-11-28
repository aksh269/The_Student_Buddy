from __future__ import annotations

import ipaddress
import logging
import re
import socket
import tempfile
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx
import lxml.html
from lxml.etree import Element

from app.services.llm_client import get_active_model, get_openai_client

LOGGER = logging.getLogger(__name__)

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_STRIP_TAGS = {
    "script", "style", "noscript", "svg", "iframe", "canvas",
    "form", "button", "input", "select", "textarea", "nav", "footer", "aside",
}

_BOILERPLATE_RE = re.compile(
    r"\b(nav|navbar|navigation|menu|sidebar|side-bar|breadcrumb|breadcrumbs|footer|"
    r"cookie|gdpr|consent|social-share|share-buttons|skip-link|pagination|pager|ads|advertisement)\b",
    re.IGNORECASE,
)


def validate_web_url(url: str) -> str:
    """Validate that the URL uses http/https and does not target cloud metadata or loopback IPs."""
    url = (url or "").strip()
    if not url:
        raise ValueError("URL cannot be empty.")

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please enter a valid http:// or https:// URL.")

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError("Invalid URL hostname.")

    # Block obvious SSRF metadata/loopback targets
    if hostname in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"}:
        raise ValueError(f"Access to restricted host '{hostname}' is not allowed.")

    try:
        ip_obj = ipaddress.ip_address(hostname)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
            raise ValueError(f"Access to private/internal IP '{hostname}' is not allowed.")
    except ValueError as exc:
        # Not a literal IP (normal domain name) — resolve DNS if possible to catch private bindings
        if "not allowed" in str(exc):
            raise
        try:
            for info in socket.getaddrinfo(hostname, None):
                addr = info[4][0]
                ip_obj = ipaddress.ip_address(addr)
                if ip_obj.is_loopback or ip_obj.is_link_local:
                    raise ValueError(f"Resolved IP for '{hostname}' is restricted.")
        except socket.gaierror:
            # Offline/DNS lookup failure will be surfaced cleanly by httpx fetch
            pass

    return url


def suggest_filename_from_url(url: str, title: str = "") -> str:
    """Generate a clean .md filename matching existing daiict_document naming conventions."""
    parsed = urlparse(url)
    host = re.sub(r"^www\.", "", (parsed.netloc or "")).replace(".", "_")
    path_part = parsed.path.strip("/")
    if path_part:
        # Remove trailing .pdf/.html/.php etc.
        path_part = re.sub(r"\.(html?|php|aspx?|pdf|docx?)$", "", path_part, flags=re.IGNORECASE)
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{host}_{path_part}").strip("_").lower()
    elif title:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", title).strip("_").lower()
    else:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", host).strip("_").lower() or "webpage_document"

    slug = slug[:90].strip("_") or "webpage_document"
    return f"{slug}.md"


def _is_spa_shell(html: str, extracted_text: str) -> bool:
    """Detect JavaScript single-page-app shells that require headless browser rendering."""
    if len(extracted_text.strip()) >= 220:
        return False
    lower = html.lower()
    return any(
        marker in lower
        for marker in (
            'id="root"', "id='root'",
            'id="app"', "id='app'",
            'id="__next"', "id='__next'",
            "enable javascript to run",
            "you need to enable javascript",
        )
    )


def _render_with_playwright(url: str) -> Optional[str]:
    """Optional headless browser fallback if playwright is installed."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(user_agent=_DEFAULT_HEADERS["User-Agent"])
            page.goto(url, wait_until="networkidle", timeout=25000)
            html = page.content()
            browser.close()
            return html
    except Exception as exc:
        LOGGER.warning("Playwright rendering failed for %s: %s", url, exc)
        return None


def _extract_title(root: Element, fallback_url: str) -> str:
    og_title = root.xpath('//meta[@property="og:title"]/@content')
    if og_title and str(og_title[0]).strip():
        return re.sub(r"\s+", " ", str(og_title[0])).strip()

    h1 = root.xpath("//h1")
    if h1:
        h1_txt = re.sub(r"\s+", " ", h1[0].text_content() or "").strip()
        if 2 < len(h1_txt) < 180:
            return h1_txt

    title_el = root.xpath("//title")
    if title_el:
        t = re.sub(r"\s+", " ", title_el[0].text_content() or "").strip()
        # Strip trailing site suffix like " | DA-IICT"
        t = re.split(r"\s+[|\-–—]\s+", t)[0].strip()
        if t:
            return t

    return urlparse(fallback_url).path.strip("/").split("/")[-1] or fallback_url


def _prune_boilerplate(root: Element) -> None:
    """Strip navigation, script/style, cookie banners, and sidebars in-place."""
    to_remove: List[Element] = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if tag in _STRIP_TAGS:
            to_remove.append(el)
            continue
        if tag == "header":
            # Keep <header> inside <article>/<main>, strip top-level site header
            ancestors = {a.tag.lower() for a in el.iterancestors() if isinstance(a.tag, str)}
            if "article" not in ancestors and "main" not in ancestors:
                to_remove.append(el)
                continue

        cls_id = f"{el.get('class', '')} {el.get('id', '')} {el.get('role', '')}".strip()
        if cls_id and _BOILERPLATE_RE.search(cls_id) and tag not in ("body", "html", "main", "article"):
            # Don't accidentally delete the main wrapper if it has 'content' + huge text
            text_len = len((el.text_content() or "").strip())
            if text_len < 1200 or tag in ("nav", "footer", "aside"):
                to_remove.append(el)

    for el in to_remove:
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)


def _score_container(el: Element) -> float:
    """Score an HTML container by non-link text density, headings, and tables."""
    full_text = re.sub(r"\s+", " ", el.text_content() or "").strip()
    if not full_text:
        return 0.0

    link_text_len = sum(
        len(re.sub(r"\s+", " ", a.text_content() or "").strip())
        for a in el.xpath(".//a")
    )
    non_link_len = max(0, len(full_text) - link_text_len)
    heading_cnt = len(el.xpath(".//h1 | .//h2 | .//h3 | .//h4"))
    table_cnt = len(el.xpath(".//table"))
    para_cnt = len(el.xpath(".//p | .//li"))

    score = non_link_len - (1.4 * link_text_len) + (40.0 * heading_cnt) + (80.0 * table_cnt) + (15.0 * para_cnt)
    tag = el.tag.lower() if isinstance(el.tag, str) else ""
    if tag in ("main", "article") or el.get("role") == "main":
        score *= 1.35
    return score


def _select_main_container(root: Element) -> Element:
    """Dynamically pick the richest main-content element regardless of site CSS."""
    body_list = root.xpath("//body")
    body = body_list[0] if body_list else root

    # Prefer explicit semantic landmarks if they hold meaningful content
    body_len = max(1, len((body.text_content() or "").strip()))
    candidates = body.xpath(".//main | .//article | .//*[@role='main'] | .//div | .//section")

    best_el = body
    best_score = _score_container(body)

    for el in candidates:
        el_len = len((el.text_content() or "").strip())
        if el_len < 120:
            continue
        score = _score_container(el)
        # Prefer focused containers over outer wrappers if they preserve >= 35% of body text
        if score > best_score and el_len >= body_len * 0.25:
            best_score = score
            best_el = el
        elif (
            isinstance(el.tag, str)
            and (el.tag.lower() in ("main", "article") or el.get("role") == "main")
            and el_len >= body_len * 0.35
            and score >= best_score * 0.75
        ):
            best_score = score
            best_el = el

    return best_el


def _inline_text(el: Element, base_url: str, skip_tags: set[str] | None = None) -> str:
    """Render inline HTML elements (strong, em, code, a, br) into Markdown."""
    skip_tags = skip_tags or set()
    parts: List[str] = []
    if el.text:
        parts.append(re.sub(r"[ \t\r\n]+", " ", el.text))

    for child in el:
        if not isinstance(child.tag, str):
            if child.tail:
                parts.append(re.sub(r"[ \t\r\n]+", " ", child.tail))
            continue

        tag = child.tag.lower()
        if tag in skip_tags:
            if child.tail:
                parts.append(re.sub(r"[ \t\r\n]+", " ", child.tail))
            continue

        if tag == "br":
            parts.append("  \n")
        elif tag in ("strong", "b"):
            inner = _inline_text(child, base_url, skip_tags).strip()
            if inner:
                parts.append(f"**{inner}**")
        elif tag in ("em", "i"):
            inner = _inline_text(child, base_url, skip_tags).strip()
            if inner:
                parts.append(f"*{inner}*")
        elif tag == "code":
            inner = (child.text_content() or "").strip()
            if inner:
                parts.append(f"`{inner}`")
        elif tag == "a":
            label = _inline_text(child, base_url, skip_tags).strip()
            href = (child.get("href") or "").strip()
            if label and href and not href.startswith(("#", "javascript:", "mailto:")):
                abs_url = urljoin(base_url, href)
                parts.append(f"[{label}]({abs_url})")
            elif label:
                parts.append(label)
        else:
            parts.append(_inline_text(child, base_url, skip_tags))

        if child.tail:
            parts.append(re.sub(r"[ \t\r\n]+", " ", child.tail))

    return "".join(parts)


def _table_to_markdown(table_el: Element, base_url: str) -> str:
    rows: List[List[str]] = []
    for tr in table_el.xpath(".//tr"):
        cells = tr.xpath("./th | ./td")
        if not cells:
            continue
        row_vals = [
            re.sub(r"\s+", " ", _inline_text(c, base_url)).replace("|", "\\|").strip()
            for c in cells
        ]
        if any(row_vals):
            rows.append(row_vals)

    if not rows:
        return ""

    col_count = max(len(r) for r in rows)
    normalized_rows = [r + [""] * (col_count - len(r)) for r in rows]

    header = "| " + " | ".join(normalized_rows[0]) + " |"
    sep = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body_lines = ["| " + " | ".join(r) + " |" for r in normalized_rows[1:]]
    return "\n".join([header, sep, *body_lines])


def _list_to_markdown(list_el: Element, base_url: str, ordered: bool = False, indent: int = 0) -> str:
    lines: List[str] = []
    prefix_space = "  " * indent
    idx = 1
    for li in list_el.xpath("./li"):
        sub_lists = [c for c in li if isinstance(c.tag, str) and c.tag.lower() in ("ul", "ol")]
        item_text = re.sub(r"\s+", " ", _inline_text(li, base_url, skip_tags={"ul", "ol"})).strip()
        bullet = f"{idx}." if ordered else "-"
        if item_text:
            lines.append(f"{prefix_space}{bullet} {item_text}")
            idx += 1

        for sub in sub_lists:
            sub_md = _list_to_markdown(
                sub,
                base_url,
                ordered=(sub.tag.lower() == "ol"),
                indent=indent + 1,
            )
            if sub_md:
                lines.append(sub_md)

    return "\n".join(lines)


def _node_to_markdown(el: Element, base_url: str) -> str:
    if not isinstance(el.tag, str):
        return ""

    tag = el.tag.lower()
    if tag in _STRIP_TAGS:
        return ""

    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        level = int(tag[1])
        text = re.sub(r"\s+", " ", _inline_text(el, base_url)).strip()
        return f"\n{'#' * level} {text}\n" if text else ""

    if tag == "p":
        text = re.sub(r"[ \t]+", " ", _inline_text(el, base_url)).strip()
        return f"\n{text}\n" if text else ""

    if tag == "blockquote":
        inner = re.sub(r"\s+", " ", _inline_text(el, base_url)).strip()
        return f"\n> {inner}\n" if inner else ""

    if tag == "pre":
        code_txt = (el.text_content() or "").strip("\n")
        return f"\n```\n{code_txt}\n```\n" if code_txt.strip() else ""

    if tag == "hr":
        return "\n---\n"

    if tag == "table":
        tbl = _table_to_markdown(el, base_url)
        return f"\n{tbl}\n" if tbl else ""

    if tag in ("ul", "ol"):
        lst = _list_to_markdown(el, base_url, ordered=(tag == "ol"))
        return f"\n{lst}\n" if lst else ""

    # Container element (div, section, main, article, span, etc.)
    child_blocks: List[str] = []
    if el.text and el.text.strip():
        child_blocks.append(re.sub(r"\s+", " ", el.text).strip())

    for child in el:
        if not isinstance(child.tag, str):
            continue
        child_tag = child.tag.lower()
        if child_tag in ("a", "strong", "b", "em", "i", "code", "span"):
            inline = _inline_text(child, base_url).strip()
            if inline:
                child_blocks.append(inline)
        else:
            block = _node_to_markdown(child, base_url)
            if block.strip():
                child_blocks.append(block.strip())

        if child.tail and child.tail.strip():
            child_blocks.append(re.sub(r"\s+", " ", child.tail).strip())

    return "\n\n".join(child_blocks)


def html_to_markdown(html: str, base_url: str) -> Tuple[str, str, str]:
    """
    Dynamically convert arbitrary HTML into clean Markdown.
    Uses `trafilatura` when available, otherwise our adaptive `lxml` DOM scorer +
    structure-preserving Markdown converter.

    Returns (title, markdown_body, extraction_method).
    """
    root = lxml.html.fromstring(html)
    title = _extract_title(root, base_url)

    # Tier 1: Try trafilatura if installed
    try:
        import trafilatura  # type: ignore

        extracted = trafilatura.extract(
            html,
            url=base_url,
            output_format="markdown",
            include_tables=True,
            include_links=True,
            favor_precision=True,
        )
        if extracted and len(extracted.strip()) > 150:
            return title, extracted.strip(), "trafilatura"
    except ImportError:
        pass
    except Exception as exc:
        LOGGER.warning("trafilatura fallback triggered for %s: %s", base_url, exc)

    # Tier 2: Built-in adaptive lxml DOM pruner & structural Markdown converter
    _prune_boilerplate(root)
    main_el = _select_main_container(root)

    # Optional markdownify if installed on top of our pruned main container
    try:
        from markdownify import markdownify as md_convert  # type: ignore

        main_html = lxml.html.tostring(main_el, encoding="unicode")
        body_md = md_convert(main_html, heading_style="ATX", strip=["script", "style"]).strip()
        method = "lxml-markdownify"
    except ImportError:
        body_md = _node_to_markdown(main_el, base_url)
        method = "lxml-adaptive"

    body_md = re.sub(r"\n{3,}", "\n\n", body_md).strip()
    return title, body_md, method


def _clean_markdown_with_llm(raw_md: str, title: str, url: str) -> str:
    """Optional cleanup pass using the shared LLM inference endpoint."""
    try:
        client = get_openai_client()
        model = get_active_model()
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You clean scraped web page text into clean GitHub-Flavored Markdown. "
                        "Preserve every single fact, number, email, table row, and heading faithfully. "
                        "Remove only leftover navigation noise or broken whitespace. Do not invent facts."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Title: {title}\nURL: {url}\n\nClean this Markdown:\n\n{raw_md[:10000]}",
                },
            ],
            temperature=0.0,
            max_tokens=3000,
        )
        cleaned = (resp.choices[0].message.content or "").strip()
        if cleaned and len(cleaned) > 80:
            return cleaned
    except Exception as exc:
        LOGGER.warning("LLM Markdown cleanup failed (%s); keeping adaptive Markdown output.", exc)
    return raw_md


def format_webpage_markdown(
    title: str,
    url: str,
    category: str,
    body_md: str,
) -> str:
    """Wrap converted Markdown with standard UniAsist YAML frontmatter."""
    safe_title = title.replace('"', '\\"').strip()
    today = date.today().isoformat()
    frontmatter = (
        "---\n"
        f'title: "{safe_title}"\n'
        f'url: "{url}"\n'
        f'category: "{category}"\n'
        'source_type: "webpage"\n'
        f'scraped_date: "{today}"\n'
        "---\n\n"
    )
    if not body_md.lstrip().startswith("# "):
        body_md = f"# {title}\n\n{body_md}"
    return f"{frontmatter}{body_md.strip()}\n"


def convert_url_to_markdown(
    url: str,
    category: str = "Academic",
    use_js_render: bool = False,
    clean_with_llm: bool = False,
) -> Dict[str, Any]:
    """
    Fetch any college webpage (or direct PDF/DOCX link), dynamically convert it
    to structured Markdown with YAML frontmatter, and return preview/ingestion data.
    """
    url = validate_web_url(url)

    with httpx.Client(follow_redirects=True, timeout=25.0, headers=_DEFAULT_HEADERS) as client:
        response = client.get(url)
        response.raise_for_status()

    final_url = str(response.url)
    content_type = (response.headers.get("content-type") or "").lower()

    # Handle direct PDF or DOCX URLs cleanly
    if "application/pdf" in content_type or final_url.lower().endswith(".pdf"):
        from app.services.document_manager import extract_text_from_file

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
            tmp.write(response.content)
            tmp.flush()
            extracted = extract_text_from_file(Path(tmp.name))
        if not extracted.strip():
            raise ValueError("The linked PDF contains no extractable text.")
        title = Path(urlparse(final_url).path).stem.replace("_", " ").replace("-", " ") or "PDF Document"
        full_md = format_webpage_markdown(title, final_url, category, extracted)
        return {
            "url": final_url,
            "title": title,
            "suggested_filename": suggest_filename_from_url(final_url, title),
            "content_markdown": full_md,
            "extraction_method": "pdf-url",
            "stats": {
                "line_count": len(full_md.splitlines()),
                "word_count": len(re.findall(r"\b\w+\b", full_md)),
                "char_count": len(full_md),
            },
        }

    if "wordprocessingml" in content_type or final_url.lower().endswith(".docx"):
        from app.services.document_manager import extract_text_from_file

        with tempfile.NamedTemporaryFile(suffix=".docx", delete=True) as tmp:
            tmp.write(response.content)
            tmp.flush()
            extracted = extract_text_from_file(Path(tmp.name))
        if not extracted.strip():
            raise ValueError("The linked Word document contains no extractable text.")
        title = Path(urlparse(final_url).path).stem.replace("_", " ").replace("-", " ") or "Word Document"
        full_md = format_webpage_markdown(title, final_url, category, extracted)
        return {
            "url": final_url,
            "title": title,
            "suggested_filename": suggest_filename_from_url(final_url, title),
            "content_markdown": full_md,
            "extraction_method": "docx-url",
            "stats": {
                "line_count": len(full_md.splitlines()),
                "word_count": len(re.findall(r"\b\w+\b", full_md)),
                "char_count": len(full_md),
            },
        }

    html = response.text
    if use_js_render:
        rendered = _render_with_playwright(final_url)
        if rendered:
            html = rendered

    title, body_md, method = html_to_markdown(html, final_url)

    # Auto-detect SPA shell if user didn't explicitly toggle JS render
    if not use_js_render and _is_spa_shell(html, body_md):
        rendered = _render_with_playwright(final_url)
        if rendered:
            title, body_md, method = html_to_markdown(rendered, final_url)
            method = f"playwright+{method}"

    if not body_md.strip():
        raise ValueError(
            "No readable content could be extracted from this webpage. "
            "If it is a JavaScript-rendered SPA, try enabling 'Render JavaScript'."
        )

    if clean_with_llm:
        body_md = _clean_markdown_with_llm(body_md, title, final_url)
        method = f"{method}+llm-clean"

    full_md = format_webpage_markdown(title, final_url, category, body_md)
    return {
        "url": final_url,
        "title": title,
        "suggested_filename": suggest_filename_from_url(final_url, title),
        "content_markdown": full_md,
        "extraction_method": method,
        "stats": {
            "line_count": len(full_md.splitlines()),
            "word_count": len(re.findall(r"\b\w+\b", full_md)),
            "char_count": len(full_md),
        },
    }
