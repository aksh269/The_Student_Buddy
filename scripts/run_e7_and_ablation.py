from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.run_experiments import run_experiment

GOLD_PATH = REPO_ROOT / "eval" / "gold.jsonl"


def main() -> None:
    gold_items = [json.loads(l) for l in GOLD_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]

    # E7: Query expansion comparison (retrieval-only on 132 queries)
    e7_cfgs = {
        "E7_none": {
            "description": "Query expansion: none (raw query)",
            "mode": "hybrid",
            "rerank": False,
            "rrf_k": 60,
            "pool_size": 50,
            "top_k": 6,
            "use_metadata_filters": True,
            "clarify_gate": False,
            "expansion": "none",
        },
        "E7_entity_alias": {
            "description": "Query expansion: entity-preserving alias normalization",
            "mode": "hybrid",
            "rerank": False,
            "rrf_k": 60,
            "pool_size": 50,
            "top_k": 6,
            "use_metadata_filters": True,
            "clarify_gate": False,
            "expansion": "entity_alias",
        },
    }
    for eid, cfg in e7_cfgs.items():
        run_experiment(eid, cfg, gold_items)

    # Ablation on retrieval (drop metadata/canonical boost vs E9, drop BM25 -> E1, drop Dense -> E2)
    run_experiment(
        "ablation_no_metadata",
        {
            "description": "Ablation: remove entity & canonical metadata boost (k=6)",
            "mode": "hybrid",
            "rerank": False,
            "rrf_k": 60,
            "pool_size": 50,
            "top_k": 6,
            "use_metadata_filters": False,
            "clarify_gate": False,
        },
        gold_items,
    )


if __name__ == "__main__":
    main()
