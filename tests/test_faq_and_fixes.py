"""Targeted unit and contract tests for typo correction, level aliases, PG/UG filtering, token budgets, citations, FAQ parsing, and arithmetic check."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.agents.rag_agent import _summarize_documents
from app.services import rag_service
from app.services.clarifier import check_clarification_needed
from app.services.normalization import correct_query_typos, extract_query_entities


def test_typo_correction_and_level_aliases():
    assert "eligibility" in correct_query_typos("what is eligiblity criteria for masters")
    assert "curriculum" in correct_query_typos("give course curriculam")
    assert "scholarship" in correct_query_typos("scholorship details")
    assert "hostel" in correct_query_typos("hostle fees")
    assert "syllabus" in correct_query_typos("sylabus")

    assert extract_query_entities("eligibility for masters")["level"] == "PG"
    assert extract_query_entities("postgraduate admission")["level"] == "PG"
    assert extract_query_entities("undergrad fee structure")["level"] == "UG"
    assert extract_query_entities("bachelors seats")["level"] == "UG"
    assert extract_query_entities("doctoral fellowship")["level"] == "PhD"


def test_screenshot_query_asks_pg_only_options():
    res = check_clarification_needed("what is eligiblity criteria for masters", enabled=True)
    assert res is not None
    assert "master" in res["question"].lower()
    opts_joined = " ".join(res["options"]).lower()
    assert "m.sc." in opts_joined or "m.tech" in opts_joined
    assert "b.tech" not in opts_joined
    assert "bs-ms" not in opts_joined


def test_level_filter_never_mixes_ug_into_pg():
    docs = [
        {"id": "ug1", "text": "BTech EVD", "metadata": {"level": "UG", "source_path": "Admissions/UNDERGRADUATE PROGRAMS/BTech_EVD/NRI.md"}},
        {"id": "pg1", "text": "MSc IT", "metadata": {"level": "PG", "source_path": "Admissions/POSTGRADUATE PROGRAMS/MSC_IT/Admissions.md"}},
        {"id": "fac1", "text": "Faculty", "metadata": {"level": "ALL", "source_path": "faculty/faculty_contract_v2.md"}},
    ]
    filtered = rag_service._filter_by_query_level(docs, "eligibility criteria for masters")
    ids = [d["id"] for d in filtered]
    assert "pg1" in ids
    assert "ug1" not in ids
    assert "fac1" not in ids


def test_answer_type_token_budgets_and_completion():
    assert rag_service.classify_question_type("What is the hostel fee?") == "Short"
    assert rag_service.token_budget_for_type("Short") == 250
    assert rag_service.classify_question_type("Explain the B.Tech. Merit Scholarships in detail") == "Long"
    assert rag_service.token_budget_for_type("Long") == 700
    assert rag_service.classify_question_type("A student has a CPI of 6.2 at the end of third semester. What happens?") == "Situational"
    assert rag_service.token_budget_for_type("Situational") == 600

    # Mock a truncated length response and verify continuation completes it cleanly
    first = MagicMock(choices=[MagicMock(message=MagicMock(content="The candidate must submit proof of passing by"), finish_reason="length")])
    cont = MagicMock(choices=[MagicMock(message=MagicMock(content="30 October 2026."), finish_reason="stop")])
    with patch("app.services.rag_service._get_openai_client") as mock_cli:
        mock_cli.return_value.chat.completions.create.side_effect = [first, cont]
        out = rag_service._generate_answer("Describe the B.Tech. eligibility rules in detail.", "Context text")
    assert not rag_service._ends_mid_sentence(out)
    assert "30 October 2026." in out


def test_clean_citation_titles_dedup_and_cap():
    docs = [
        {"id": f"Admissions/MSC_IT/Admissions.md_{i}", "metadata": {"document_title": "M.Sc. IT Admissions", "effective_from": "2025-26", "source_path": "Admissions/MSC_IT/Admissions.md"}, "distance": 0.1}
        for i in range(4)
    ] + [
        {"id": f"doc_{j}", "metadata": {"document_title": f"Doc {j}", "effective_from": "2026", "source_path": f"doc_{j}.md"}, "distance": 0.2}
        for j in range(6)
    ]
    chips = _summarize_documents(docs)
    assert len(chips) == 5
    assert chips[0]["title"] == "M.Sc. IT Admissions, 2025-26"
    assert "_0" not in chips[0]["title"]


def test_faq50_parsing_counts():
    rows = [json.loads(l) for l in Path("eval/faq50.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 50
    assert len({r["topic"] for r in rows}) == 14


def test_situational_arithmetic_check():
    bad = "The total fine is 2,500 + 1,000 = 4,000."
    checked = rag_service.verify_situational_arithmetic(bad)
    assert "3500" in checked
    good = "The total fine is 2,500 + 1,000 = 3,500."
    assert rag_service.verify_situational_arithmetic(good) == good
