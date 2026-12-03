from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.agents.evaluation_matrix import evaluate_agents
from app.agents.query_understanding import (
    decompose_query,
    expand_domain_acronyms,
    rewrite_with_history,
)
from app.agents import rag_agent, specialized_agents
from app.agents.specialized_agents import FacultyMatcherAgent
from app.config import SYSTEM_PROMPT
from app.prompts import USER_PROMPT_TEMPLATE
from app.services import entity_index, rag_service


def test_compound_dean_ap_and_director_decomposition_and_expansion():
    query = "who is dean ap and give the name of that person also give the name of the director"
    subs = decompose_query(query)
    assert len(subs) == 2
    assert "dean ap" in subs[0].lower()
    assert "director" in subs[1].lower()
    assert "give the name" in subs[1].lower()

    expanded_0 = expand_domain_acronyms(subs[0])
    expanded_1 = expand_domain_acronyms(subs[1])
    assert "Dean (Academic Programs)" in expanded_0
    assert "DA-IICT" in expanded_1


def test_pritesh_panchal_not_misattributed_as_dean_ap():
    entities = entity_index.get_key_entities()
    by_name = {e["name"]: e for e in entities}

    assert "Prof. Bhaskar Chaudhury" in by_name
    assert by_name["Prof. Bhaskar Chaudhury"]["role"] == "Dean (Academic Programs)"

    assert "Pritesh Panchal" in by_name
    assert "Executive Assistant" in by_name["Pritesh Panchal"]["role"]
    assert "NOT the Dean (Academic Programs)" in by_name["Pritesh Panchal"]["office_detail"]

    # Querying Dean AP must only surface the real Dean AP chunk & note, never Pritesh Panchal
    dean_chunks = entity_index.preferred_authority_chunk_ids("give the name of dean ap")
    assert "faculty/boards_of_studies_v2.md_6" in dean_chunks
    assert "faculty/staff_list.md_67" not in dean_chunks

    dean_note = entity_index.format_authority_directory_note("give the name of dean ap")
    assert "Prof. Bhaskar Chaudhury" in dean_note
    assert "Pritesh Panchal" not in dean_note

    # Conversely, querying specifically for Executive Assistant surfaces Pritesh Panchal cleanly
    ea_note = entity_index.format_authority_directory_note("who is the executive assistant to dean ap")
    assert "Pritesh Panchal" in ea_note


def test_prompt_enforces_strict_role_attribution_and_multipart():
    assert "Executive Assistant" in SYSTEM_PROMPT
    assert "Strict Role Attribution" in SYSTEM_PROMPT
    assert "Executive Assistant" in USER_PROMPT_TEMPLATE or "exact roles" in USER_PROMPT_TEMPLATE


def test_registration_deadline_fine_routes_to_rag_not_events():
    result = evaluate_agents(
        "What is the fine for late registration if a student misses the registration deadline?"
    )
    assert result["selected_agent"] == "rag"


def test_followup_pronoun_rewriting_for_rag_and_specialized_agent(monkeypatch):
    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="What is Prof. Bhaskar Chaudhury's email address?")
            )
        ]
    )
    monkeypatch.setattr(rag_service, "_get_openai_client", lambda: fake_client)
    monkeypatch.setattr(rag_service, "_get_generation_model", lambda: "qwen-test")

    history = [
        {"role": "user", "content": "Who is Dean AP?"},
        {"role": "assistant", "content": "Prof. Bhaskar Chaudhury is the Dean (Academic Programs)."},
    ]
    rewritten = rewrite_with_history("what is his email address?", history)
    assert "Bhaskar Chaudhury" in rewritten

    # Ensure BaseSpecializedAgent also invokes rewriting before ChromaDB lookup
    agent = FacultyMatcherAgent()
    captured = {}

    def fake_prepare_state(query, top_k=5, rerank=False, collection_name="documents_collection"):
        captured["query"] = query
        return {
            "query": query,
            "rewritten_query": query,
            "retrieved_documents": [],
            "context": "",
        }

    monkeypatch.setattr(specialized_agents, "_prepare_state", fake_prepare_state)
    monkeypatch.setattr(rag_service, "_prepare_state", fake_prepare_state)
    state_out = agent._gather_node({"query": "what is his email address?", "chat_history": history})
    assert "Bhaskar Chaudhury" in captured["query"]
    assert "Bhaskar Chaudhury" in state_out["rewritten_query"]


def test_bm25_stopwords_and_source_diversity():
    tokens = rag_service._tokenize_bm25("who is the director of the college")
    assert tokens == ["director", "college"]

    flooded = [
        {"id": f"docA.md_{i}", "text": f"chunk {i}", "metadata": {"source_path": "docA.md"}}
        for i in range(5)
    ] + [
        {"id": "docB.md_0", "text": "target B", "metadata": {"source_path": "docB.md"}},
        {"id": "docC.md_0", "text": "target C", "metadata": {"source_path": "docC.md"}},
        {"id": "docD.md_0", "text": "target D", "metadata": {"source_path": "docD.md"}},
    ]
    diversified = rag_service._diversify_documents(flooded, limit=5, max_per_source=2)
    sources = [d["metadata"]["source_path"] for d in diversified]
    assert sources.count("docA.md") == 2
    assert "docB.md" in sources
    assert "docC.md" in sources
    assert "docD.md" in sources


def test_generate_node_runs_second_pass_on_weak_fallback(monkeypatch):
    calls = []

    def fake_generate_answer(query, context, chat_history=None):
        calls.append(context)
        if len(calls) == 1:
            return "The provided context does not contain the answer."
        return "Prof. Bhaskar Chaudhury is the Dean (Academic Programs)."

    monkeypatch.setattr(rag_agent, "_generate_answer", fake_generate_answer)
    monkeypatch.setattr(
        rag_agent,
        "rewrite_for_second_pass",
        lambda q: "Dean (Academic Programs) Prof. Bhaskar Chaudhury",
    )
    monkeypatch.setattr(
        rag_agent,
        "_prepare_state",
        lambda **kwargs: {
            "context": "Source 1: boards_of_studies_v2.md\nDean (Academic Programs): Prof. Bhaskar Chaudhury",
            "retrieved_documents": [{"id": "faculty/boards_of_studies_v2.md_6", "distance": 0.35}],
        },
    )

    out = rag_agent.generate_node(
        {
            "query": "who is dean ap?",
            "rewritten_query": "who is dean ap?",
            "context": "weak context",
            "retrieved_documents": [{"id": "doc_weak_0", "distance": 1.05}],
            "top_k": 5,
            "rerank": False,
            "collection_name": "documents_collection",
        }
    )
    assert len(calls) == 2
    assert "Bhaskar Chaudhury" in out["answer"]


def test_admissions_query_variants_and_multihop_gap_detection():
    from app.agents.query_understanding import detect_aggregation_intent, generate_query_variants
    from app.services.multihop import EvidencePool, _subq_missing_gap

    q = "what are the different ways one can get admission in Btech mnc and evd"
    assert detect_aggregation_intent(q) is True
    variants = generate_query_variants(q, max_variants=4, use_llm=False)
    joined = " ".join(variants)
    assert "Mathematics and Computing" in joined
    assert "Electronics and VLSI Design" in joined
    assert "All India Category JEE Main" not in joined

    pool = EvidencePool([q])
    pool.add_rag_docs(q, [{"id": "BTech_FAQ.md_1", "text": "Admission is based on JEE Main 2026 rank.", "metadata": {}}], hop=1)
    gap = _subq_missing_gap(q, pool.by_subq[q], pool.discovered_entities)
    assert gap is not None
    assert "ACPC" in gap and "DAFS" in gap


def test_multihop_dependent_query_discovers_entity_and_room(monkeypatch):
    from app.services import multihop

    def fake_prepare_state(query, top_k=5, rerank=False, collection_name="documents_collection", max_per_source=2):
        return {
            "retrieved_documents": [
                {
                    "id": "faculty/regular/faculty_bhaskar_chaudhury.md_2",
                    "text": "Address: # 2204, FB-2, DA-IICT, Gandhinagar",
                    "metadata": {"source_path": "faculty/regular/faculty_bhaskar_chaudhury.md"},
                    "distance": 0.3,
                }
            ]
        }

    monkeypatch.setattr(rag_service, "_prepare_state", fake_prepare_state)
    monkeypatch.setattr(rag_service, "_inject_authority_docs", lambda query, retrieved_documents, top_k, collection_name: retrieved_documents)
    monkeypatch.setattr(rag_service, "_expand_short_or_list_chunks", lambda query, retrieved_documents, collection_name: retrieved_documents)

    initial_state = {
        "retrieved_documents": [
            {
                "id": "faculty/boards_of_studies_v2.md_6",
                "text": "Dean (Academic Programs): Prof. Bhaskar Chaudhury - Chairman, dean_ap@dau.ac.in",
                "metadata": {"source_path": "faculty/boards_of_studies_v2.md"},
                "distance": 0.2,
            }
        ]
    }
    pool, final_state = multihop.run_multihop_retrieval(
        query="who is dean ap and what's his email and which office/room",
        initial_state=initial_state,
        top_k=5,
        max_hops=3,
    )
    assert final_state["hops_used"] == 2
    assert "Bhaskar Chaudhury" in pool.discovered_entities
    assert "2204, FB-2" in final_state["context"]


def test_tool_failure_isolation_preserves_other_evidence(monkeypatch):
    from app.agents import tool_planner

    def boom(_query: str) -> str:
        raise RuntimeError("SBG endpoint unreachable")

    monkeypatch.setitem(tool_planner.TOOL_REGISTRY, "get_sbg_events", boom)
    monkeypatch.setattr(
        rag_service,
        "_prepare_state",
        lambda **kwargs: {
            "retrieved_documents": [
                {
                    "id": "student_services/dean_students_v2.md_5",
                    "text": "8 Student Committees: Academic Committee, Sports Committee.",
                    "metadata": {"source_path": "student_services/dean_students_v2.md"},
                    "distance": 0.25,
                }
            ]
        },
    )
    monkeypatch.setattr(rag_service, "_inject_authority_docs", lambda q, docs, k, c: docs)
    monkeypatch.setattr(rag_service, "_expand_short_or_list_chunks", lambda q, docs, c: docs)

    plan = [
        {"id": "s1", "sub_question": "Check live SBG events", "source": "get_sbg_events", "query": "sbg events", "depends_on": []},
        {"id": "s2", "sub_question": "List the 8 student committees", "source": "rag_search", "query": "8 student committees", "depends_on": []},
    ]
    _, state_out = tool_planner.execute_tool_plan("Check live SBG events and list the 8 student committees", plan)
    assert "TOOL_ERROR" in state_out["context"]
    assert "Academic Committee" in state_out["context"]


def test_planner_invalid_json_retries_once_and_falls_back(monkeypatch):
    from app.agents import tool_planner

    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="NOT VALID JSON {{{"))]
    )
    monkeypatch.setattr(rag_service, "_get_openai_client", lambda: fake_client)
    monkeypatch.setattr(rag_service, "_get_generation_model", lambda: "qwen-test")

    plan, llm_calls = tool_planner.plan_query(
        "Calculate my SPI if I get AA in a 4-credit course and check B.Tech Merit Scholarship",
        use_llm=True,
    )
    assert llm_calls == 2  # initial attempt + 1 retry
    assert len(plan) >= 1
    assert any(s["source"] == "calculate_spi_cpi" for s in plan)


def test_adaptive_topk_for_aggregation_vs_factual(monkeypatch):
    from app import config as app_config

    seen = []

    def fake_retrieve_multi_query(variants, original_query, top_k=5, rerank=False, collection_name="documents_collection", max_per_source=2, pool_size=30):
        seen.append((top_k, max_per_source))
        return {"query": original_query, "retrieved_documents": [], "context": ""}

    def fake_prepare_state(query, top_k=5, rerank=False, collection_name="documents_collection", max_per_source=2):
        seen.append((top_k, max_per_source))
        return {"query": query, "retrieved_documents": [], "context": ""}

    monkeypatch.setattr(app_config, "MULTI_QUERY", True)
    monkeypatch.setattr(app_config, "MULTI_HOP", False)
    monkeypatch.setattr(app_config, "TOOL_PLANNER", False)
    monkeypatch.setattr(rag_agent, "_retrieve_multi_query", fake_retrieve_multi_query)
    monkeypatch.setattr(rag_agent, "_prepare_state", fake_prepare_state)

    rag_agent.retrieve_node({"query": "what are the different ways one can get admission in Btech mnc and evd", "top_k": 5})
    rag_agent.retrieve_node({"query": "who is the director of the college", "top_k": 5})

    assert seen[0] == (9, 4)  # aggregation query raised top_k and max_per_source
    assert seen[1] == (5, 2)  # short factual query kept defaults
