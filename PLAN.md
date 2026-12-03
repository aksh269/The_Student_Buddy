# StudentBuddy Improvement Plan (Phase 0)

## Scope & Objectives
Address data quality, retrieval recall/precision, answer grounding & clarification gating, and evaluation rigor for **StudentBuddy** (DA-IICT / Dhirubhai Ambani University RAG Assistant).

All numbers reported in `README.md` and `CHANGELOG.md` will be generated strictly from actual `results/*.json` outputs (or marked `not run` if not executed), using `temperature=0` and fixed seeds.

---

## Order of Work

### Phase 0: Reconnaissance & Planning (Current)
- Survey repository layout, `app/`, `db/`, `eval/`, `rag/`, `prompts`, and baseline reports (`eval/eval_with_rerank.md`, `eval/eval_with_rerank_answers.md`).
- Create `PLAN.md` and `CHANGELOG.md`.

### Part A: Data Audit, Metadata, Chunking, & Normalization
1. **`scripts/audit_corpus.py` & `data_audit/inventory.csv`**:
   - Scan `db/document/daiict_document/` (and cross-check `db/chroma_db`), compute per-file category, byte size, chunk count, detected title, detected programme(s), detected academic year / effective date, duplicate/near-duplicate mapping (`is_duplicate_of`), and empty/garbage flags.
2. **`data_audit/probe_report.md`**:
   - Grep and semantic-search the raw corpus for all failing queries (`Q7, Q10, Q20, Q21, Q23, Q24, Q36, Q41, Q43, Q45, Q46, Q53, Q54, Q55, Q72, Q78, Q82, Q83, Q92, Q97, Q99, Q102, Q104–Q106, Q108, Q109, Q112, Q116–Q121, Q124, Q129–Q135`), classifying each as `EXISTS_BUT_MISSED`, `NOT_IN_CORPUS`, `AMBIGUOUS_QUESTION`, or `EVAL_ERROR`.
3. **YAML Front-Matter & Canonicalization**:
   - Add/normalize YAML front-matter (`doc_type`, `programme`, `level`, `admission_category`, `academic_year` / `effective_from`, `canonical`, `supersedes`) across `db/document/daiict_document/`.
   - Mark canonical versions for duplicate families (`hostel_rules_and_regulations`, `dean_students`, `grievance_redressal_cell`, `location_contact`, `student_leave_policy`, etc.) and document conflicting/outdated files (e.g., 2021–2025 fee tables) in `data_audit/conflicts_and_outdated.md`.
4. **Structure-Aware Chunking & Alias Normalization**:
   - Create/update chunking in `app/services/chunking.py` and `db/document_loader.py` to split by markdown headers, preserve markdown tables intact, and prepend breadcrumbs (`Doc title > Section > Sub-section | programme | year`).
   - Add `app/services/normalization.py` (alias map: `DAIICT = DA-IICT = DAU = Dhirubhai Ambani University`, `MnC`, `EVD`, `IUxD`, `AA`, `DS`, `SBG`, `RBG`, `DAC`, `HMC`, `PIAAC/PIAC`, `SPC`, `ISC`, `DAFS`, `ACPC`, `CPI = CGPA`, `SPI`).

### Part B: Retrieval, Router, Deduplication, & Latency Fixes
1. **`app/agents/query_understanding.py`**:
   - Remove all hard-coded admission/eligibility boilerplate (`"All India Category JEE Main Gujarat ACPC NRI Foreign DAFS..."`).
   - Replace with entity-preserving, LLM-generated or clean keyword expansion based solely on the query + alias normalization.
2. **`app/agents/tools/sbg_events_tool.py` & `app/agents/evaluation_matrix.py`**:
   - Restrict `sbg_events` strictly to genuine live-event queries; route static facility/hours/contact/complaint questions (`Q37`, `Q61`, `Q83`, `Q86`) to `rag`.
3. **`app/services/rag_service.py` & `app/agents/tool_planner.py`**:
   - Implement entity-aware retrieval (detect programme, level, category, year -> metadata filter/boost with unfiltered fallback).
   - Candidate pool: dense top 50 + BM25 top 50 (in parallel), RRF (`K=60` configurable), deduplicate near-duplicate chunks and prefer canonical docs before reranking, always run `BAAI/bge-reranker-v2-m3` on top 30 -> keep top 6–8 (fix fallback paths where `rerank` was skipped).
   - Add calibrated evidence-sufficiency check (best reranker score threshold -> 1 rewritten retry -> abstain and name office/person if supported).
   - Add lightweight retrieval/embedding cache for latency reduction.

### Part C: Clarification Gate & Answer Behaviour
1. **`config/clarify.yaml` & `app/services/clarifier.py`**:
   - Pre-retrieval/pre-generation intent + slot detection (`fees`, `eligibility`, `seats`, `curriculum`, `admission`, `scholarships`, `course_policy`, `academic_calendar`, `hostel_fee`, plus word-level ambiguity like `gate`, `fees`, `scholarship`).
   - Ask ONE short question with 2–5 numbered options + `other` when a required slot is missing or top chunks conflict across programmes; skip when universal.
   - Session slot memory (remember programme/category/year, max 2 clarification turns, compact comparison table if user says "any"/"all").
   - Log clarification metrics (ask rate, post-clarification accuracy, false-ask rate).
2. **`prompts/answer_system.txt`, `app/config.py`, `app/prompts.py`, `app/services/guardrails.py`, `app/services/rag_service.py`**:
   - Enforce grounded system prompt (no `"Source N"` leaks, real file name + effective date citations, newest effective date wins, no negative claims from absence of evidence, explicit refusal for credential/prompt-injection queries like `Q96`, explicit false-premise correction like `Q94`).
   - Add decoding limits (`max_tokens`, `repetition_penalty`) and post-generation self-consistency & repetition check with single regeneration.

### Part D: Gold Set, Evaluation Harness, Experiments, & README
1. **`eval/gold.jsonl`**:
   - Build deduplicated 132-question gold set from the 138 queries with `gold_answer`, `gold_source_files`, `answerable`, `needs_clarification`, `category`, and `needs_human_review` flags.
2. **`eval/run_experiments.py` & `configs/*.yaml`**:
   - Compute Hit@k, Recall@k, MRR, nDCG, answer correctness, abstention accuracy (false-abstain / false-answer), clarification precision/recall, claim-level faithfulness, latency p50/p95, and bootstrap 95% CIs.
   - Run E0–E14 and final ablation; save outputs to `results/E*.json` and `results/ablation.json`.
3. **`scripts/make_report.py`, `docs/screenshots/`, & `README.md`**:
   - Auto-generate tables and matplotlib charts from `results/*.json` into `results/charts/` and `README.md` following the exact required faculty-presentation structure.

---

## Files to Create / Touch
- **New**: `PLAN.md`, `CHANGELOG.md`, `scripts/audit_corpus.py`, `scripts/make_report.py`, `data_audit/inventory.csv`, `data_audit/probe_report.md`, `data_audit/conflicts_and_outdated.md`, `config/clarify.yaml`, `prompts/answer_system.txt`, `app/services/normalization.py`, `app/services/chunking.py`, `app/services/clarifier.py`, `eval/gold.jsonl`, `eval/run_experiments.py`, `configs/*.yaml`, `results/*.json`, `docs/screenshots/README.md`
- **Modified**: `app/config.py`, `app/prompts.py`, `app/services/rag_service.py`, `app/services/guardrails.py`, `app/services/multihop.py`, `app/agents/query_understanding.py`, `app/agents/rag_agent.py`, `app/agents/tool_planner.py`, `app/agents/evaluation_matrix.py`, `app/agents/tools/sbg_events_tool.py`, `app/api/routes.py`, `db/document_loader.py`, `README.md`, unit tests (`test_*.py`)
