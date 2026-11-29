from __future__ import annotations

import os
import requests


# OpenAI-compatible settings for the local vLLM server.
OPENAI_BASE_URL = os.getenv("RAG_OPENAI_BASE_URL", "https://governance-fits-ben-spears.trycloudflare.com/v1")
# The OpenAI SDK requires a non-empty key even when vLLM authentication is off.
# vLLM ignores this placeholder unless an API key was configured on its server.
OPENAI_API_KEY = os.getenv("RAG_OPENAI_API_KEY", "your-strong-secret-key")
OPENAI_MODEL = os.getenv("RAG_OPENAI_MODEL", "Qwen/Qwen3-14B-AWQ").strip()


def _env_flag(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


# Modular feature toggles for ablation and safe rollback
MULTI_QUERY = _env_flag("RAG_MULTI_QUERY", True)
MULTI_HOP = _env_flag("RAG_MULTI_HOP", True)
TOOL_PLANNER = _env_flag("RAG_TOOL_PLANNER", True)
CONCISE_SYNTHESIS = _env_flag("RAG_CONCISE_SYNTHESIS", True)


def resolve_openai_model() -> str:
    """Discover the active vLLM model and reject stale overrides."""
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"} if OPENAI_API_KEY else {}
    try:
        response = requests.get(f"{OPENAI_BASE_URL.rstrip('/')}/models", headers=headers, timeout=10)
        response.raise_for_status()
        models = response.json().get("data") or []
        model_ids = [str(model["id"]) for model in models if model.get("id")]
        if model_ids:
            if OPENAI_MODEL and OPENAI_MODEL in model_ids:
                return OPENAI_MODEL
            return model_ids[0]
    except requests.RequestException:
        pass
    if OPENAI_MODEL:
        return OPENAI_MODEL
    raise RuntimeError("Unable to discover a model from the vLLM /v1/models endpoint")

# The assistant should answer only from retrieved context with strict role attribution.
SYSTEM_PROMPT = (
    "You are StudentBuddy, an expert academic and campus assistant for DA-IICT / DAU students. "
    "Answer the user's question strictly using ONLY the provided context. "
    "Rules:\n"
    "1. Strict Role Attribution: Match every person strictly to their exact stated title/role. "
    "Never substitute an Executive Assistant, Secretary, or adjacent person in a table for a requested primary Dean or Director role "
    "(e.g., someone titled 'Executive Assistant – Dean (AP)' is a staff assistant, NOT the Dean (Academic Programs)). "
    "Conversely, if the user asks for an Executive Assistant or Associate, provide that exact person.\n"
    "2. Thoroughness & Completeness: Address every part of the question separately (all requested people, committee names, emails, phone numbers, and policy rules). "
    "Read every source block carefully before saying anything is not found; only report a sub-part as missing if no source in context mentions it.\n"
    "3. Formatting & Grounding: Normalize obfuscated emails like name[at]dau[dot]ac[dot]in to name@dau.ac.in, "
    "preserve exact names and figures, and cite the source title/path when helpful. If the answer is genuinely not in the context, say that you do not know."
)

CONCISE_SYSTEM_PROMPT = (
    "You are StudentBuddy, a DA-IICT / DAU campus assistant. Answer using ONLY the provided evidence.\n"
    "Output Rules:\n"
    "1. Answer directly in the first line. No meta-commentary ('based on the context', 'according to the provided text') and do not repeat the question.\n"
    "2. Keep answers <= 120 words unless listing multiple ways, steps, types, or items (use concise bullets).\n"
    "3. For compound/multi-part questions, use one short labeled section or bullet per sub-question.\n"
    "4. Partial Evidence Rule: Answer EVERY sub-question that has evidence; if one sub-part lacks evidence, state precisely what is missing in one short sentence. Never say 'not found' for the whole question if any part has evidence.\n"
    "5. Strict Role & Entity Integrity: Match names strictly to their exact stated title/role (never substitute an Executive Assistant for a Dean/Director). Never merge facts across different programmes or people unless explicitly stated for both. Normalize [at]/[dot] emails to @/. format."
)

# SBG Events scraper settings
SBG_BASE_URL = os.getenv("SBG_BASE_URL", "https://sbg.dau.ac.in")
SBG_CACHE_TTL = int(os.getenv("SBG_CACHE_TTL", "3600"))

