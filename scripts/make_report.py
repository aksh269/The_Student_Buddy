from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"
IMG_DIR = REPO_ROOT / "docs" / "img"
EVAL_MD = REPO_ROOT / "eval" / "eval_with_rerank.md"


def load_results() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not RESULTS_DIR.exists():
        return out
    for p in sorted(RESULTS_DIR.glob("*.json")):
        try:
            out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
    return out


def generate_markdown_table(results: Dict[str, Dict[str, Any]]) -> str:
    order = [
        "E0", "E1", "E2", "E3", "E4",
        "E5_k20", "E5_k60", "E5_k100",
        "E6_k3", "E6_k5", "E6_k8", "E6_k10",
        "E7", "E8", "E9", "E10", "E11", "E12", "E13", "E14",
    ]
    rows = [
        "| Exp | Description | k | Hit@k (95% CI) | Recall@k | MRR | nDCG@k | Clarify Ask / False-Ask | p50 (ms) | p95 (ms) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for eid in order:
        if eid not in results:
            rows.append(f"| `{eid}` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |")
            continue
        r = results[eid]
        ci = r.get("hit_at_k_ci95", [0.0, 0.0])
        clar = f"{r.get('clarification_ask_rate', 0):.1%} / {r.get('clarification_false_ask_rate', 0):.1%}"
        rows.append(
            f"| `{eid}` | {r.get('description', '')} | {r.get('k', '-')} | "
            f"{r.get('hit_at_k', 0):.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | "
            f"{r.get('recall_at_k', 0):.3f} | {r.get('mrr', 0):.3f} | {r.get('ndcg_at_k', 0):.3f} | "
            f"{clar} | {r.get('latency_p50_ms', 0):.1f} | {r.get('latency_p95_ms', 0):.1f} |"
        )
    return "\n".join(rows)


def generate_charts(results: Dict[str, Dict[str, Any]]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    IMG_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Retrieval comparison (E1, E2, E3, E9, E14)
    eids = [k for k in ["E1", "E2", "E3", "E9", "E14"] if k in results]
    if eids:
        hits = [results[k]["hit_at_k"] for k in eids]
        recalls = [results[k]["recall_at_k"] for k in eids]
        mrrs = [results[k]["mrr"] for k in eids]
        x = list(range(len(eids)))
        w = 0.25
        fig, ax = plt.subplots(figsize=(8.5, 4.2))
        ax.bar([i - w for i in x], hits, width=w, label="Hit@k")
        ax.bar(x, recalls, width=w, label="Recall@k")
        ax.bar([i + w for i in x], mrrs, width=w, label="MRR")
        ax.set_xticks(x)
        ax.set_xticklabels(eids)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("Score")
        ax.set_title("Retrieval Performance Across Completed Experiments (Gold Set, n=132)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(IMG_DIR / "retrieval_comparison.png", dpi=150)
        plt.close(fig)

        # 2. Retrieval-only latency comparison
        p50s = [results[k]["latency_p50_ms"] for k in eids]
        p95s = [results[k]["latency_p95_ms"] for k in eids]
        fig, ax = plt.subplots(figsize=(8.5, 4.2))
        ax.bar([i - 0.18 for i in x], p50s, width=0.36, label="p50 (ms)")
        ax.bar([i + 0.18 for i in x], p95s, width=0.36, label="p95 (ms)")
        ax.set_xticks(x)
        ax.set_xticklabels(eids)
        ax.set_ylabel("Retrieval-Only Latency (ms)")
        ax.set_title("Retrieval-Only Latency (p50 / p95) Across Completed Experiments")
        ax.legend()
        fig.tight_layout()
        fig.savefig(IMG_DIR / "latency_comparison.png", dpi=150)
        plt.close(fig)

    # 3. RRF K sweep (E5)
    e5_ids = [k for k in ["E5_k20", "E5_k60", "E5_k100"] if k in results]
    if e5_ids:
        labels = ["K=20", "K=60", "K=100"]
        x = list(range(len(e5_ids)))
        fig, ax = plt.subplots(figsize=(7, 3.8))
        ax.plot(x, [results[k]["hit_at_k"] for k in e5_ids], marker="o", label="Hit@6")
        ax.plot(x, [results[k]["recall_at_k"] for k in e5_ids], marker="s", label="Recall@6")
        ax.plot(x, [results[k]["ndcg_at_k"] for k in e5_ids], marker="^", label="nDCG@6")
        ax.set_xticks(x)
        ax.set_xticklabels(labels[: len(e5_ids)])
        ax.set_ylim(0.4, 1.0)
        ax.set_ylabel("Score")
        ax.set_title("E5: RRF Constant K Sweep (No Reranker)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(IMG_DIR / "rrf_k_sweep.png", dpi=150)
        plt.close(fig)

    # 4. Final-k sweep (E6)
    e6_ids = [k for k in ["E6_k3", "E6_k5", "E6_k8", "E6_k10"] if k in results]
    if e6_ids:
        labels = [f"k={results[k]['k']}" for k in e6_ids]
        x = list(range(len(e6_ids)))
        fig, ax = plt.subplots(figsize=(7, 3.8))
        ax.plot(x, [results[k]["hit_at_k"] for k in e6_ids], marker="o", label="Hit@k")
        ax.plot(x, [results[k]["recall_at_k"] for k in e6_ids], marker="s", label="Recall@k")
        ax.plot(x, [results[k]["ndcg_at_k"] for k in e6_ids], marker="^", label="nDCG@k")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylim(0.3, 1.0)
        ax.set_ylabel("Score")
        ax.set_title("E6: Final-k Sweep (Pool=50, No Reranker)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(IMG_DIR / "k_sweep.png", dpi=150)
        plt.close(fig)

    # 5. Baseline per-category chart from eval/eval_with_rerank.md
    if EVAL_MD.exists():
        cats, precs, recs = [], [], []
        in_table = False
        for line in EVAL_MD.read_text(encoding="utf-8").splitlines():
            if line.startswith("| Category | Count |"):
                in_table = True
                continue
            if in_table and line.startswith("| :---"):
                continue
            if in_table:
                if not line.startswith("|"):
                    break
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) >= 4:
                    cats.append(parts[0])
                    precs.append(float(parts[2].rstrip("%")))
                    recs.append(float(parts[3].rstrip("%")))
        if cats:
            x = list(range(len(cats)))
            fig, ax = plt.subplots(figsize=(9, 4.2))
            ax.bar([i - 0.18 for i in x], precs, width=0.36, label="Precision@k (%)")
            ax.bar([i + 0.18 for i in x], recs, width=0.36, label="Context Recall (%)")
            ax.set_xticks(x)
            ax.set_xticklabels(cats, rotation=20, ha="right")
            ax.set_ylim(0, 100)
            ax.set_ylabel("Percentage (%)")
            ax.set_title("Baseline Retrieval Metrics by Category (eval_with_rerank.md, n=138)")
            ax.legend()
            fig.tight_layout()
            fig.savefig(IMG_DIR / "retrieval_by_category.png", dpi=150)
            plt.close(fig)

    print(f"Generated charts in {IMG_DIR}")


def main() -> None:
    results = load_results()
    table_md = generate_markdown_table(results)
    out_md = RESULTS_DIR / "summary_table.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_md.write_text(table_md + "\n", encoding="utf-8")
    generate_charts(results)
    print(f"Wrote {out_md} from {len(results)} result files.")


if __name__ == "__main__":
    main()
