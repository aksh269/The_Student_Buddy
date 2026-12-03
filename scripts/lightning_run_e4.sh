#!/usr/bin/env bash
set -euo pipefail

# Run E4 (Hybrid + BAAI/bge-reranker-v2-m3) and E8 (chunking ablation) on Lightning AI GPU.
export HF_HUB_OFFLINE=0
python eval/run_experiments.py --exp E4
echo "E4 completed -> results/E4.json"
