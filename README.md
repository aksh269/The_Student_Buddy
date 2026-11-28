# StudentBuddy (UniAsist) — DA-IICT / DAU Campus AI Assistant

**StudentBuddy** is a multi-agent, retrieval-augmented campus assistant built for **Dhirubhai Ambani University (DAU, formerly DA-IICT)** students. It answers questions across academic policies, course catalogs, admissions, scholarships, placements, faculty directories, administrative procedures, and live campus events using hybrid dense + lexical search, multi-query expansion, bounded multi-hop retrieval, and tool-aware orchestration.

- **Institution:** Dhirubhai Ambani University (DA-IICT), Gandhinagar
- **Faculty Mentor:** Dr. Amit Mankodi

---

## System Architecture

```mermaid
flowchart TD
    UI["React + Vite Frontend (frontend/src)"] -->|REST / SSE| API["FastAPI Backend (app/main.py, app/api/routes.py)"]
    API --> MEM["Conversation Memory (Redis / In-Memory)"]
    API --> ORCH["Orchestrator & Evaluation Matrix (app/agents/orchestrator.py, evaluation_matrix.py)"]

    ORCH -->|Single-Intent Specialist| SPEC["Specialized Agents (Academic, Placement, Faculty, Admin, Events, Grade)"]
    ORCH -->|General / Compound / Multi-Tool| RAG["LangGraph RagAgent (app/agents/rag_agent.py)"]

    RAG --> RW["Coreference Rewriting & Acronym Expansion (query_understanding.py)"]
    RW --> PLAN{"Tool Planner (tool_planner.py)"}

    PLAN -->|Tool Steps| TOOLS["Tool Registry (SPI/CPI, Placement Rules, Course Catalog, Faculty, Admin, Deadlines, SBG Events)"]
    PLAN -->|RAG Steps| MQ["Multi-Query Retrieval (rag_service.py): Dense BGE-M3 + Cached BM25 -> Global RRF -> Dedupe & Diversity"]

    MQ --> MH{"Multi-Hop Sufficiency Check (multihop.py, max_hops=3)"}
    MH -->|Missing Entity / Route Gap| MQ
    MH -->|Resolved| POOL["Unified Evidence Pool + Authority Directory (entity_index.py)"]
    TOOLS --> POOL

    POOL --> SYNTH["Concise Grounded Synthesis (vLLM Qwen2.5-7B-Instruct + post_check_answer)"]
    SYNTH -->|Streamed / JSON Response| UI
```

### Core Pipeline Components

1. **Query Understanding (`app/agents/query_understanding.py`):**
   - Resolves follow-up pronouns and coreferences against chat history (`rewrite_with_history`).
   - Expands institutional acronyms (`MnC`, `EVD`, `ICT`, `ICT-CS`, `SoT`, `SoL`, `PGPC`, `UGPC`, `DAFS`, `ACPC`, `EHC`, `SBG`, `MSTC`, `CINS`, `Dean AP`).
   - Detects aggregation/list intent (`detect_aggregation_intent`) to raise `top_k` (`9`) and per-source diversity (`4`) dynamically, while keeping factual lookups compact (`top_k=5, max_per_source=2`).
   - Generates cached query variants (`generate_query_variants`) and decomposes compound questions (`decompose_query`).

2. **Hybrid Multi-Query & Authority Retrieval (`app/services/rag_service.py`, `app/services/entity_index.py`):**
   - **Dense retrieval:** `BAAI/bge-m3` normalized embeddings in ChromaDB (`db/chroma_db`).
   - **Lexical retrieval:** Stopword-filtered BM25 over a `(collection_name, count)`-cached inverted index.
   - **Fusion & Deduplication:** Reciprocal Rank Fusion (`RRF_K = 60`), near-duplicate text fingerprinting, per-source diversity capping, optional `BAAI/bge-reranker-v2-m3` cross-encoder reranking, and short-stub continuation expansion.
   - **Entity Directory:** Programmatically extracts canonical leadership and role mappings (`Dean (AP)`, `Dean (Research)`, `Dean (Faculty)`, `Dean (Students)`, `Director General`, `Directors of SoT/SoL`, `Registrar`, and `Executive Assistant – Dean (AP)`) to prevent role misattribution.

3. **Bounded Multi-Hop Retrieval (`app/services/multihop.py`):**
   - Runs up to `max_hops=3` with an `EvidencePool` tracking `{sub_question -> EvidenceRecord}` across hops.
   - Uses cheap slot/entity heuristics (and optional LLM check when ambiguous) to detect missing emails, office/room numbers, admission routes, or scholarship criteria, querying discovered Hop-1 entities in Hop 2.

4. **Tool-Aware Orchestration (`app/agents/tool_planner.py`, `app/agents/tools/`):**
   - Plans and executes existing campus tools alongside RAG retrieval:
     - `calculate_spi_cpi` (`grade_tools.py`)
     - `evaluate_placement_rules` & `search_placement_docs` (`placement_tools.py`)
     - `search_course_catalog` (`academic_tools.py`)
     - `search_faculty_profiles` (`faculty_tools.py`)
     - `search_admin_procedures` (`admin_tools.py`)
     - `extract_academic_deadlines` & `generate_ics_calendar` (`calendar_tools.py`)
     - `get_sbg_events` (`sbg_events_tool.py`)
   - Executes independent steps in parallel and dependent steps sequentially, isolating tool failures with explicit error records so partial evidence is preserved.

5. **Concise Grounded Synthesis (`app/config.py`, `app/prompts.py`, `app/services/rag_service.py`):**
   - Controlled via toggleable flags: `RAG_MULTI_QUERY`, `RAG_MULTI_HOP`, `RAG_TOOL_PLANNER`, and `RAG_CONCISE_SYNTHESIS`.
   - Enforces strict role-to-name attribution, partial-evidence reporting, `[at]`/`[dot]` email normalization, and post-generation email verification (`post_check_answer`).

6. **Dynamic Web-to-Markdown Ingestion (`app/services/web_to_md.py`, `app/api/document_routes.py`):**
   - Converts live college web pages into clean Markdown and ingests them directly into ChromaDB alongside existing institutional documents.

---

## Repository Structure

```text
The_Student_Buddy/
├── app/
│   ├── main.py                     # FastAPI application entrypoint
│   ├── config.py                   # vLLM config, prompts, feature flags
│   ├── prompts.py                  # User & concise synthesis prompt templates
│   ├── api/                        # Chat, auth, and document management routes
│   ├── agents/                     # Orchestrator, evaluation matrix, RagAgent, tool planner & tools
│   ├── services/                   # RAG service, multihop, entity_index, web_to_md, SBG scraper
│   └── memory/                     # Redis + fallback chat history store
├── db/
│   ├── document/daiict_document/   # Curated Markdown knowledge base (~556 docs)
│   ├── document_loader.py          # Chunking + BAAI/bge-m3 ChromaDB ingestion script
│   └── get_connection.py           # ChromaDB client helper
├── eval/
│   ├── dataset.csv                 # 32-query Phase 2 regression dataset
│   ├── heldout_dataset.csv         # 32-query held-out evaluation dataset
│   └── run_eval.py                 # Automated retrieval + LLM evaluation harness
├── frontend/                       # React + Vite chat and document manager UI
├── test_*.py                       # Unit and regression test suites
├── requirements.txt                # Python dependencies
└── API_README.md                   # API endpoint documentation
```

---

## Setup & Running Locally

### 1. Python Environment & Vector Database
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Build local ChromaDB index from db/document/daiict_document/
python3 db/document_loader.py
```

### 2. Start Local LLM Server (`vllm-mlx`) & Backend API
```bash
# Example local Apple Silicon OpenAI-compatible server
vllm-mlx serve mlx-community/Qwen2.5-7B-Instruct-4bit --host 0.0.0.0 --port 8000

# Start FastAPI backend
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

### 3. Start Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Testing & Evaluation

```bash
# Run unit and regression test suites
RAG_OPENAI_MODEL=llama-rag python3 -m pytest \
  test_rag_regression.py test_rag_pipeline.py test_agent_layer.py test_multi_agents.py test_web_to_md.py -v

# Run retrieval-only evaluation on held-out benchmark
python3 eval/run_eval.py --dataset eval/heldout_dataset.csv --retrieval-only --tag heldout_ret

# Run full live-LLM evaluation
python3 eval/run_eval.py --dataset eval/heldout_dataset.csv --with-llm --tag heldout_llm
```
