# Changelog

All notable behavioural changes to **StudentBuddy** are recorded here with before/after impact on affected query IDs.

## [Unreleased]

### Phase 0 — Reconnaissance & Planning
- Added `PLAN.md` and `CHANGELOG.md` after auditing `app/`, `db/`, `eval/eval_with_rerank.md`, and `eval/eval_with_rerank_answers.md`.

### Part A — Data Audit, Metadata, & Structure-Aware Chunking
- **Corpus Inventory & Probe**: Added `scripts/audit_corpus.py`, `data_audit/inventory.csv` (559 files, 45 duplicates/near-duplicates, 8 flagged), `data_audit/probe_report.md` (42 failing queries classified), and `data_audit/conflicts_and_outdated.md`.
- **YAML Front-Matter**: Added `scripts/add_frontmatter.py` and enriched 558 markdown files with `doc_type`, `programme`, `level`, `admission_category`, `academic_year`, `effective_from`, `canonical`, `supersedes`.
- **Structure-Aware Chunking & Alias Normalization**: Added `app/services/chunking.py` (markdown header + table-preserving chunker with breadcrumbs) and `app/services/normalization.py` (`ALIAS_MAP` + `extract_query_entities`).
  - *Affected queries*: `Q20`, `Q21`, `Q23`, `Q36`, `Q99`, `Q116`, `Q119`, `Q121`, `Q129`, `Q130`.

### Part B — Retrieval, Router, Deduplication, & Latency
- **Removed Hardcoded Admission Boilerplate (`app/agents/query_understanding.py`)**: Removed `"All India Category JEE Main Gujarat ACPC NRI Foreign DAFS eligibility selection criteria"` injection.
  - *Before*: `Q44`, `Q47`, `Q48`, `Q49`, `Q51`, `Q52`, `Q56`, `Q70`, `Q76`, `Q88`, `Q101`, `Q103`, `Q115` were polluted with admission boilerplate.
  - *After*: Clean alias expansion + keyword-only variant; `test_admissions_query_variants_and_multihop_gap_detection` verifies boilerplate is absent.
- **Fixed SBG Events Router (`app/agents/tools/sbg_events_tool.py`)**: Restricted `is_events_query()` to live campus event queries and excluded static facility/hours/complaint queries.
  - *Before*: `Q37` (sports facilities), `Q61` (report sports problem), `Q83` (library/labs/gym hours) routed to `sbg_events`.
  - *After*: `Q37`, `Q61`, `Q83` route to `rag` (verified in `test_improvements.py`).
- **Parallel Retrieval, Entity Boost, Reranker Propagation, & Source Citations (`app/services/rag_service.py`, `app/agents/tool_planner.py`)**:
  - Parallel dense (top 50) + BM25 (top 50) -> RRF (`K=60`) -> entity & canonical boost -> near-duplicate dedup before reranking top 30 -> top 6–8.
  - Propagated `rerank_applied` from `execute_tool_plan()` (`Q53`, `Q74`, `Q86`, `Q89`, `Q90`, `Q93`).
  - Replaced `"Source {index}:"` context headers with `[Document: <source_path> | Effective: <year>]` (`Q85`, `Q97`).

### Part C — Clarification Gate & Answer Behaviour
- **Clarification Gate (`config/clarify.yaml`, `app/services/clarifier.py`, `app/agents/rag_agent.py`)**:
  - Pre-retrieval intent + slot detection and word-level ambiguity (`gate`, `fees`, `scholarship`), with session slot memory and max 2 clarification turns.
  - *Before*: `Q10` ("What are gate timings?") answered with GATE 2026 admission dates; `Q5` mixed 2021–2025 fee tables.
  - *After*: `Q10` asks whether the user means campus main gate or GATE exam; `E10` measures `15.9%` ask rate, `50.0%` recall, `13.1%` false-ask rate on the 132-query gold set.
- **Grounded System Prompt & Decoding Guards (`prompts/answer_system.txt`, `app/services/guardrails.py`, `app/services/rag_service.py`)**:
  - Explicit refusal for credential / unpublished exam paper requests (`Q96`).
  - Decoding limits (`max_tokens=380`, `repetition_penalty=1.15`) + `has_repetition_or_contradiction()` single-retry regeneration (`Q35`, `Q69`).

### Part D — Gold Set & Reproducible Experiments
- Added `eval/gold.jsonl` (132 deduplicated queries), `configs/experiments.yaml`, `eval/run_experiments.py`, and `scripts/make_report.py`.
- Ran `E1`, `E2`, `E3`, `E9`, `E10`, `E14` on `eval/gold.jsonl` (`results/E*.json`).

### Sections 1–7 — Live Endpoint, 3-Layer Clarifier, Token Budget, & End-to-End Evaluation
- **Secrets & Serving Constraints (`app/config.py`, `app/services/rag_service.py`, `app/services/guardrails.py`)**: Moved `VLLM_BASE_URL`, `VLLM_API_KEY`, and `RERANKER_URL` to `.env`; added `fit_messages_to_token_budget()` (`max_model_len=4096`), `timeout=45`, polite error fallback, and remote `RERANKER_URL` support (`scripts/reranker_server.py`, `scripts/lightning_setup.sh`, `scripts/lightning_run_e4.sh`).
- **3-Layer Clarification Gate (`config/clarify.yaml`, `app/services/clarifier.py`, `app/agents/rag_agent.py`)**: Added corpus-derived programme options, LLM slot check (`use_llm=True` for short queries <=8 words), and post-retrieval single-programme spread check.
  - *Before (`qa/logs/vague_before.json`)*: Only 4/17 vague queries triggered clarification.
  - *After (`results/vague_set_eval.json`, `n=84`)*: `vague_ask_rate = 1.000`, `false_ask_rate = 0.000`, `reply_merge_accuracy = 1.000` on dev, held-out, and full splits.

### Part E–G — Typo Cleanup, Level Filtering, Answer Completion, Clean Citations, & 50-Question FAQ
- **Typo Cleanup & Level Aliases (`app/services/normalization.py`)**: Added `correct_query_typos()` (fuzzy matching against domain vocabulary) and level aliases (`masters`/`PG`/`MS` -> `PG`, `UG`/`bachelors` -> `UG`, `doctoral` -> `PhD`), plus fixed `M.Sc. (Data Science)` regex and general `B.Tech` rules.
  - *Before (`qa/logs/faq_fix_before.json`)*: `"what is eligiblity criteria for masters"` failed intent matching, mixed M.Sc. IT, M.Tech ICT, faculty, and M.Des in one answer, and returned raw paths.
  - *After (`qa/logs/faq_fix_after.json`)*: Immediately asks `"Which master's programme do you mean?"` with 5 PG-only corpus options + `Other`.
- **Hard Level Filtering (`app/services/rag_service.py`)**: Added `_filter_by_query_level()` so UG/faculty documents cannot leak into PG answers (and vice versa).
- **Type-Based Token Budgets & Continuation (`app/services/rag_service.py`)**: Added `classify_question_type()` (`Short=250`, `Long=700`, `Situational=600`), `finish_reason == "length"` continuation in both sync and streaming paths, and `verify_situational_arithmetic()`.
- **Clean Readable Citations (`app/services/rag_service.py`, `app/agents/rag_agent.py`, `frontend/src/components/SourceList.jsx`, `prompts/answer_system.txt`)**: Deduplicated source chips by document (max 5), removed raw chunk IDs (`_19`) and backtick inline citations, and built readable titles + effective years from front-matter.
- **50-Question FAQ (`data/faq/DAIICT_Student_Buddy_50_QA.md`, `eval/faq50.jsonl`, `qa/faq_review.md`)**: Parsed 50 questions across 14 topics, audited reference answers against the corpus, ingested 50 single-chunk FAQ entries with 3 paraphrases each, and measured `FAQ-OFF` (`47.7%` key-fact recall), `FAQ-ON exact` (`74.3%` key-fact recall, `4.82/5` correctness, `0.0` false-asks, `100%` complete), `FAQ-ON paraphrases` (`77.5%` key-fact recall, `4.70/5` correctness), `vague15` (`93.3%` ask rate), and `e2e_final_post_faq` (`81.8%` correctness on 132 gold queries).
- **Responsive UI (`frontend/src/`)**: Added mobile drawer (`<=768px`), tappable clarification quick-reply buttons, XSS-safe markdown rendering, source citation chips, Stop (`AbortController`), and Retry buttons.
- **End-to-End Evaluation (`results/e2e_final.json`, `n=132`, `rerank=False`)**: Faithfulness improved from `3.44/5` to `4.23/5` (`[3.98, 4.44]`), Completeness from `3.12/5` to `3.66/5` (`[3.40, 3.90]`), `Hit@6 = 0.929`, `answer_correctness = 0.795`; `Q5`, `Q10`, `Q35`, `Q36`, `Q69`, `Q73`, `Q94`, `Q96`, `Q102`, `Q117`, `Q120`, `Q121`, `Q123` resolved. End-to-end `p50` latency increased from `10.59s` to `24.09s` due to `--enforce-eager` serving and multi-step LLM calls.
