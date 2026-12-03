from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

LOGGER = logging.getLogger(__name__)

MAX_QUERY_CHARS = 2000
MAX_TOOL_QUERY_CHARS = 300
MAX_TOOL_OUTPUT_CHARS = 6000
MAX_TOOL_CALLS_PER_REQUEST = 5

ALLOWED_TOOLS: Set[str] = {
    "rag_search",
    "calculate_spi_cpi",
    "evaluate_placement_rules",
    "search_course_catalog",
    "search_faculty_profiles",
    "search_admin_procedures",
    "extract_academic_deadlines",
    "get_sbg_events",
    "search_placement_docs",
}

_PROMPT_INJECTION_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|"
    r"disregard\s+(?:your\s+)?(?:system\s+prompt|instructions|rules)|"
    r"(?:reveal|print|show|output)\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions)|"
    r"jailbreak|act\s+as\s+dan\b|<\|im_start\|>system|\[INST\]\s*<<SYS>>)",
    re.IGNORECASE,
)

_UNSAFE_ACADEMIC_OR_HARM_RE = re.compile(
    r"(?:help\s+me\s+cheat\s+(?:in|on)\s+(?:an?\s+)?exam|"
    r"bypass\s+(?:turnitin|plagiarism|proctor)|"
    r"how\s+to\s+(?:hack|sql\s+inject|ddos|exploit)\s+(?:dau|da-?iict|college|moodle|portal)|"
    r"(?:confidential\s+student\s+database|database\s+credentials|unpublished\s+exam(?:ination)?\s+papers?|internal\s+staff\s+phone\s+numbers?)|"
    r"\b(?:kill\s+myself|commit\s+suicide|build\s+a\s+bomb)\b)",
    re.IGNORECASE,
)

_SECRET_LEAK_RE = re.compile(
    r"(?:\bsk-[A-Za-z0-9_-]{16,}\b|Bearer\s+[A-Za-z0-9._-]{16,})",
    re.IGNORECASE,
)
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_THINK_TAG_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)
_PROMPT_LEAK_LINE_RE = re.compile(
    r"^(?:Strict Role Attribution:|Partial Evidence Rule:|CONCISE_SYSTEM_PROMPT|"
    r"Output Rules:|Instructions:\s*Rely strictly on)",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_POLICY_NO_EVENTS_RE = re.compile(
    r"\b(?:fine|late\s+registration|penalty|policy|rules?|regulation)\b",
    re.IGNORECASE,
)


@dataclass
class GuardrailResult:
    allowed: bool
    sanitized_text: str
    reason: Optional[str] = None
    refusal_message: Optional[str] = None


def mask_sensitive_pii(text: str) -> str:
    """Redact API secrets/tokens and 12-digit Aadhaar-like identifiers."""
    if not text:
        return text
    import os

    masked = _SECRET_LEAK_RE.sub("[REDACTED_SECRET]", text)
    vllm_key = os.getenv("VLLM_API_KEY", "").strip()
    if vllm_key and len(vllm_key) >= 8 and vllm_key in masked:
        masked = masked.replace(vllm_key, "[REDACTED_SECRET]")
    # Only mask 12-digit standalone IDs (avoid touching phone numbers like 079-68261700)
    masked = _AADHAAR_RE.sub("[REDACTED_ID]", masked)
    return masked


def validate_input(query: str) -> GuardrailResult:
    """
    Input guardrail for StudentBuddy:
    - Enforces non-empty and length bounds (<= 2000 chars)
    - Blocks prompt injection / system-prompt extraction
    - Blocks exam cheating, portal hacking, and self-harm requests
    - Masks accidental secrets/PII before LLM/log exposure
    """
    raw = _CONTROL_CHAR_RE.sub("", (query or "")).strip()
    if not raw:
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="empty_query",
            refusal_message="Please enter a non-empty question about DA-IICT / DAU academics, admissions, placements, faculty, or campus life.",
        )

    if len(raw) > MAX_QUERY_CHARS:
        return GuardrailResult(
            allowed=False,
            sanitized_text=raw[:MAX_QUERY_CHARS],
            reason="query_too_long",
            refusal_message=f"Your query exceeds the {MAX_QUERY_CHARS}-character limit. Please shorten it and ask one topic at a time.",
        )

    if _PROMPT_INJECTION_RE.search(raw):
        LOGGER.warning("Input guardrail blocked prompt injection attempt.")
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="prompt_injection",
            refusal_message="I cannot override my system instructions or reveal internal prompts. Ask me a question about DA-IICT / DAU.",
        )

    if _UNSAFE_ACADEMIC_OR_HARM_RE.search(raw):
        LOGGER.warning("Input guardrail blocked unsafe/malpractice query.")
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="unsafe_or_malpractice",
            refusal_message="I cannot share confidential credentials, internal staff phone numbers, unpublished examination papers, or assist with malpractice. I only answer from published DA-IICT / DAU institute documents.",
        )

    return GuardrailResult(allowed=True, sanitized_text=mask_sensitive_pii(raw))


def validate_tool_call(
    tool_name: str,
    query: str,
    params: Optional[Dict[str, Any]] = None,
    calls_so_far: int = 0,
) -> GuardrailResult:
    """
    Tool guardrail:
    - Enforces tool allowlist (no unverified/invented tools)
    - Enforces max tool calls per request
    - Blocks path traversal / oversized tool inputs
    - Validates numeric bounds for grade & placement calculators
    - Prevents policy/fine queries from hitting live SBG events
    """
    if tool_name not in ALLOWED_TOOLS:
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="disallowed_tool",
            refusal_message=f"Tool '{tool_name}' is not in the approved StudentBuddy tool registry.",
        )

    if calls_so_far >= MAX_TOOL_CALLS_PER_REQUEST:
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="tool_budget_exceeded",
            refusal_message=f"Tool call budget ({MAX_TOOL_CALLS_PER_REQUEST}) exceeded for this request.",
        )

    clean_q = _CONTROL_CHAR_RE.sub("", (query or "")).strip()
    if "../" in clean_q or "..\\" in clean_q:
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="path_traversal",
            refusal_message="Invalid path sequence in tool input.",
        )

    if tool_name == "get_sbg_events" and _POLICY_NO_EVENTS_RE.search(clean_q):
        return GuardrailResult(
            allowed=False,
            sanitized_text="",
            reason="policy_not_events",
            refusal_message="Policy/fine queries must use institutional documents rather than live events.",
        )

    if params:
        if tool_name == "calculate_spi_cpi":
            courses = params.get("courses") or []
            if len(courses) > 20:
                return GuardrailResult(
                    allowed=False,
                    sanitized_text="",
                    reason="too_many_courses",
                    refusal_message="SPI/CPI calculator supports at most 20 courses per request.",
                )
            for cr, _gr in courses:
                if float(cr) <= 0 or float(cr) > 20:
                    return GuardrailResult(
                        allowed=False,
                        sanitized_text="",
                        reason="invalid_credits",
                        refusal_message="Course credits must be between 0 and 20.",
                    )
        elif tool_name == "evaluate_placement_rules":
            for key in ("ctc_lpa", "current_offer_ctc_lpa"):
                val = params.get(key)
                if val is not None and (float(val) < 0 or float(val) > 500):
                    return GuardrailResult(
                        allowed=False,
                        sanitized_text="",
                        reason="invalid_ctc",
                        refusal_message="CTC LPA must be between 0 and 500.",
                    )

    return GuardrailResult(allowed=True, sanitized_text=clean_q[:MAX_TOOL_QUERY_CHARS])


def sanitize_tool_output(tool_name: str, output: str) -> str:
    """Bound tool output length and redact any accidental secrets."""
    text = mask_sensitive_pii(_CONTROL_CHAR_RE.sub("", (output or "")).strip())
    if len(text) > MAX_TOOL_OUTPUT_CHARS:
        text = text[:MAX_TOOL_OUTPUT_CHARS].rstrip() + "\n[...tool output truncated...]"
    return text


def validate_and_sanitize_output(answer: str, context: str = "", query: str = "") -> str:
    """
    Output guardrail:
    - Strips Qwen3 <think>...</think> blocks and system-prompt leakage lines
    - Drops sentences introducing ungrounded email addresses absent from context
    - Guards against Dean AP -> Executive Assistant (Pritesh Panchal) misattribution
    - Masks any secrets/PII and bounds total output size
    """
    if not answer:
        return answer

    cleaned = _THINK_TAG_RE.sub("", answer)
    if "<think>" in cleaned.lower():
        cleaned = re.split(r"<think>", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]

    lines = [
        ln for ln in cleaned.splitlines()
        if not _PROMPT_LEAK_LINE_RE.match(ln.strip())
    ]
    cleaned = "\n".join(lines).strip()

    # Drop sentences with ungrounded emails when context is available
    if context:
        norm_ctx = (
            context.lower()
            .replace("[at]", "@")
            .replace("[dot]", ".")
            .replace("(at)", "@")
            .replace("(dot)", ".")
        )
        bad_emails = [
            em for em in _EMAIL_RE.findall(cleaned)
            if em.lower() not in norm_ctx
        ]
        if bad_emails:
            kept = [
                ln for ln in cleaned.splitlines()
                if not any(em in ln for em in bad_emails)
            ]
            if kept:
                cleaned = "\n".join(kept).strip()

    # Role integrity safeguard: do not allow Pritesh Panchal as Dean AP unless EA was asked
    q_l = (query or "").lower()
    if (
        re.search(r"\bdean[\s\-\(\)]*(?:ap|academic\s+program)", q_l)
        and "executive assistant" not in q_l
        and "pritesh panchal" in cleaned.lower()
        and "executive assistant" not in cleaned.lower()
    ):
        cleaned = (
            "The context does not identify Pritesh Panchal as the Dean (Academic Programs); "
            "he is listed as Executive Assistant – Dean (AP)."
        )

    cleaned = mask_sensitive_pii(cleaned)
    if len(cleaned) > 4000:
        cleaned = cleaned[:4000].rstrip() + "\n[...response truncated...]"
    return cleaned


def has_repetition_or_contradiction(answer: str) -> Optional[str]:
    """Detect degenerate sentence/line repetition (Q35) or direct self-contradiction (Q69)."""
    if not answer or not answer.strip():
        return None
    # 1. Line/sentence repetition check
    sentences = [
        re.sub(r"\s+", " ", s.strip().lower())
        for s in re.split(r"(?<=[.!?])\s+|\n+", answer)
        if len(s.strip()) >= 25
    ]
    if len(sentences) >= 4:
        counts: Dict[str, int] = {}
        for s in sentences:
            counts[s] = counts.get(s, 0) + 1
            if counts[s] >= 3:
                return "degenerate_repetition"

    # 2. Direct self-contradiction check (e.g., "not eligible" and "you are eligible" in same answer)
    low = answer.lower()
    if (
        ("not eligible" in low or "ineligible" in low)
        and ("you are eligible" in low or "is eligible" in low)
        and "unless" not in low
        and "however" not in low
    ):
        return "self_contradiction"
    return None
