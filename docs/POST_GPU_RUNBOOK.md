# Post-GPU Execution Runbook

Checklist to complete all pending GPU, reranker, and end-to-end evaluations once a Lightning AI GPU instance is allocated.

## Priority Order (if GPU time is short)
1. **Priority 1 (Highest):** Environment check + download `BAAI/bge-reranker-v2-m3` + run **End-to-End Final** and **End-to-End Baseline (`E0`)** on `eval/gold.jsonl` + like-for-like old-metric evaluation (`eval/generate_eval_matrix.py`).
2. **Priority 2:** Run **Same-k Ladder** (`k=5`, `k=8`) and **E4** (Hybrid + Reranker), **E11** (Prompt), **E12** (Abstention Threshold).
3. **Priority 3:** Run **E5** (with reranker), **E6** (with reranker), **E7** (LLM expansion), **E8** (Chunking ablation), **E13** (Judge/generator swap), and offline old-vs-new file-level retrieval comparison.
4. **Priority 4:** Capture screenshots, regenerate charts (`scripts/make_report.py`), run `pytest -q`, and update `README.md`.

---

## Step 1: Environment Check
- **Goal:** Verify GPU visibility, model endpoint reachability, and `BAAI/bge-reranker-v2-m3` availability.
- **Commands:**
  ```bash
  nvidia-smi
  python -c "import torch; print('CUDA:', torch.cuda.is_available())"
  curl -sS -H "Authorization: Bearer your-strong-secret-key" <VLLM_BASE_URL>/models
  python -c "from sentence_transformers import CrossEncoder; CrossEncoder('BAAI/bge-reranker-v2-m3'); print('reranker ok')"
  ```
- **Expected Output:** `CUDA: True`, HTTP `200` from `/v1/models`, and `reranker ok`.
- **README Section to Update:** Section 4.1 (Setup).

## Step 2: Start & Verify Model Endpoint
- **Goal:** Confirm `app/config.py` points to the active vLLM URL and a single test query succeeds.
- **Command:**
  ```bash
  python -c "from app.agents.orchestrator import Orchestrator; print(Orchestrator().run('Who is the Director General of DAU?', rerank=True))"
  ```
- **Expected Output:** Grounded answer citing `placements/placement_statistics_2025_26_v2.md` with `rerank_applied: True`.
- **README Section to Update:** Section 4.1 (Setup).

## Step 3: Run Pending Retrieval & End-to-End Experiments
- **3a. Same-k Retrieval Ladder (`k=5` and `k=8`, with and without reranker):**
  - **Command:** `command to be confirmed` (extend `configs/experiments.yaml` with `E1_k8`, `E2_k8`, `E3_k8`, and reranker-enabled variants, then run `python eval/run_experiments.py --exp E1 E2 E3 E6_k5 E1_k8 E2_k8 E3_k8 E6_k8`)
  - **Expected Output:** `results/E1_k8.json`, `results/E2_k8.json`, `results/E3_k8.json`
  - **README Table to Update:** Section 4.4 (Same-k Retrieval Ladder).

- **3b. Reranker & Retrieval Sweeps (`E4`, `E5`, `E6`, `E7`, `E8`):**
  - **Commands:**
    ```bash
    python eval/run_experiments.py --exp E4 E5_k20 E5_k60 E5_k100 E6_k3 E6_k5 E6_k8 E6_k10
    # E7 (LLM expansion) & E8 (chunking 256/512/1024): command to be confirmed
    ```
  - **Expected Output:** `results/E4.json`, `results/E5_*.json`, `results/E6_*.json`, `results/E7.json`, `results/E8.json`.
  - **README Section to Update:** Section 4.4 & Section 4.5 (Pending Experiments).

- **3c. End-to-End Baseline (`E0`), Prompt (`E11`), Threshold (`E12`), Model Swap (`E13`), and Final System:**
  - **Commands:**
    ```bash
    # E0 baseline & E_final end-to-end on eval/gold.jsonl:
    # command to be confirmed (extend eval/run_experiments.py or run eval/run_eval.py + eval/generate_eval_matrix.py)
    python eval/run_eval.py --with-llm --rerank --tag final_eval
    python eval/generate_eval_matrix.py
    ```
  - **Expected Output:** `results/E0_e2e.json`, `results/E_final_e2e.json`, `results/E11.json`, `results/E12.json`, `results/E13.json`, `eval/final_eval_matrix.md`.
  - **README Tables to Update:** Section 4.5, Section 4.6 (Worked Examples), Section 5 (Final Before/After Table).

## Step 4: Offline Old-vs-New File-Level Retrieval Comparison
- **Goal:** Parse `Top Sources` from `eval/eval_with_rerank_answers.md` and compare file-level Hit@k against the new retrieval pipeline by failure bucket (`boilerplate_polluted`, `router_misrouted`, `data_present_missed`, `duplicate_documents`).
- **Command:** `command to be confirmed` (offline parser script comparing `eval/eval_with_rerank_answers.md` vs `eval/gold.jsonl` and `results/E9.json`).
- **Expected Output:** `results/readme_numbers.json`
- **README Table to Update:** Section 4.5 / Section 5 (Failure-Bucket Before/After).

## Step 5: Capture UI Screenshots
- **Goal:** Capture all 6 required UI screenshots in `docs/screenshots/`.
- **Commands (local servers):**
  ```bash
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
  cd frontend && npm run dev -- --port 3000
  ```
- **Files to Save:** `chat_home.png`, `normal_answer.png`, `clarification_question.png`, `abstention.png`, `guardrail_refusal.png`, `eval_report.png`.
- **README Section to Update:** Section 4.7 (Screenshots).

## Step 6: Regenerate Charts & Tables
- **Command:**
  ```bash
  python scripts/make_report.py
  ```
- **Expected Output:** Updated PNGs in `docs/img/` and `results/summary_table.md`.
- **README Section to Update:** Replace all `> **PENDING (GPU run):**` blocks in `README.md`.

## Step 7: Re-Run Unit Tests
- **Command:**
  ```bash
  pytest -q
  ```
- **Expected Output:** Full pass count (previously `48 passed in 61.65s`).
- **README Section to Update:** Section 4.1 & Appendix D.

## Step 8: Final Consistency Check
- Verify every number in `README.md` traces directly to `results/*.json`, `eval/eval_with_rerank*.md`, or `data_audit/inventory.csv`.
- Verify all Mermaid diagrams render cleanly and no `PENDING` cells remain for completed runs.

---

## Execution Log (Updated)
- **Completed:**
  - Preflight check against `VLLM_BASE_URL/models` (`Qwen/Qwen3-14B-AWQ`, `max_model_len=4096`).
  - `E1`, `E2`, `E3`, `E1_k8`, `E2_k8`, `E3_k8`, `E5_k20/60/100`, `E6_k3/5/8/10`, `E7_none`, `E7_entity_alias`, `E9`, `E10`, `E14`, `ablation_no_metadata`, `vague_set_eval`, `E11_old_prompt` (`n=40`), `e2e_final` (`n=132`, `rerank=False`), `stress_test` (`1,2,4,8,16` x 90s), and `ui_test_report.md` (19/19 PASS).
  - Full `pytest -q`: `53 passed in 53.45s`.
- **Remaining (needs `RERANKER_URL` on Lightning GPU & Chrome remote debugging approval):**
  - Start `scripts/reranker_server.py` via `scripts/lightning_setup.sh` on Lightning GPU, set `RERANKER_URL` in `.env`, then run `E4`, `E12`, and reranker-enabled `E_final`.
  - Optional: `E8` (chunking at 256/512/1024 per-size ChromaDB collections).
  - Capture UI screenshots in `docs/screenshots/`.
