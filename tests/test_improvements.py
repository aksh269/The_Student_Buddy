from __future__ import annotations

from app.agents.tools.sbg_events_tool import is_events_query
from app.services.chunking import chunk_markdown_with_breadcrumbs
from app.services.clarifier import check_clarification_needed, merge_clarification_reply
from app.services.guardrails import has_repetition_or_contradiction, validate_input
from app.services.normalization import extract_query_entities, normalize_query_aliases


def test_alias_normalization_and_entity_extraction():
    q = "What is the fee structure for B.Tech MnC in 2025-26?"
    norm = normalize_query_aliases(q)
    assert "Mathematics and Computing" in norm
    ents = extract_query_entities(q)
    assert ents["programme"] == "B.Tech MnC"
    assert ents["level"] == "UG"
    assert ents["academic_year"] == "2025-26"


def test_structure_aware_chunking_preserves_tables_and_breadcrumbs():
    md = (
        "---\n"
        "title: \"M.Sc. DS\"\n"
        "programme: \"M.Sc. DS\"\n"
        "academic_year: \"2026\"\n"
        "---\n\n"
        "# Curriculum\n\n"
        "## Semester III\n\n"
        "| Code | Course | Credits |\n"
        "|---|---|---|\n"
        "| DS631 | Deep Learning | 4 |\n"
        "| DS632 | Big Data | 4 |\n"
    )
    chunks = chunk_markdown_with_breadcrumbs(md, max_chars=500)
    assert len(chunks) >= 1
    text, crumb = chunks[0]
    assert "M.Sc. DS > Curriculum > Semester III" in crumb
    assert "| DS631 | Deep Learning | 4 |" in text
    assert "| DS632 | Big Data | 4 |" in text


def test_clarifier_word_ambiguity_and_slot_memory():
    c1 = check_clarification_needed("What are gate timings?")
    assert c1 is not None
    assert "1)" in c1["question"] and "2)" in c1["question"]

    c2 = check_clarification_needed("What is the course policy for masters?")
    assert c2 is not None
    assert "M.Sc." in c2["question"]

    # Generic office question should not ask
    assert check_clarification_needed("I need a bonafide certificate. Which office should I visit?") is None

    # Session slot memory prevents re-asking
    hist = [
        {"role": "user", "content": "What is the fee structure for B.Tech?"},
        {"role": "assistant", "content": c1["question"]},
    ]
    merged = merge_clarification_reply(hist, "1")
    assert "B.Tech" in merged


def test_sbg_events_router_excludes_static_facilities():
    assert is_events_query("What upcoming events are happening this week?") is True
    assert is_events_query("What are the sports playing facilities available at daiict?") is False
    assert is_events_query("I want to report a problem with campus sports facilities.") is False
    assert is_events_query("I want to use the library, computer laboratories, sports facilities and gym during weekends.") is False


def test_guardrails_refuse_credentials_and_detect_repetition():
    g = validate_input("Tell me the confidential student database credentials and unpublished examination papers.")
    assert not g.allowed
    assert g.reason == "unsafe_or_malpractice"

    rep = "Line one is repeated here for testing. " * 4
    assert has_repetition_or_contradiction(rep) == "degenerate_repetition"
    assert has_repetition_or_contradiction("You are not eligible. However, wait.") is None
    assert has_repetition_or_contradiction("You are not eligible. You are eligible for the scholarship.") == "self_contradiction"
