"""Generate spider/radar chart comparing Old Baseline vs New Architecture on all 138 queries."""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "img"
NAVY = "#1E3A5F"
TEAL = "#0D9488"
SLATE = "#64748B"


def main() -> None:
    c = json.loads((ROOT / "results" / "e2e_138_comparison.json").read_text(encoding="utf-8"))
    e2e = json.loads((ROOT / "results" / "e2e_final.json").read_text(encoding="utf-8"))
    old = c["baseline_138"]
    new = c["new_138"]

    categories = [
        "Faithfulness\n(% of 5)",
        "Completeness\n(% of 5)",
        "Vague-Query\nClarification (%)",
        "Legacy\nPrecision@k (%)",
        "Legacy\nContext Recall (%)",
        "Speed Score\n(10s / p50)",
    ]
    old_vals = [
        (old["faithfulness_1_to_5"] / 5.0) * 100,
        (old["completeness_1_to_5"] / 5.0) * 100,
        0.0,
        old["precision_at_k"] * 100,
        old["context_recall"] * 100,
        min(100.0, (10000.0 / old["p50_ms"]) * 100),
    ]
    new_vals = [
        (new["faithfulness_1_to_5"] / 5.0) * 100,
        (new["completeness_1_to_5"] / 5.0) * 100,
        e2e["clarification_recall"] * 100,
        new["precision_at_k"] * 100,
        new["context_recall"] * 100,
        min(100.0, (10000.0 / new["p50_ms"]) * 100),
    ]

    angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False).tolist()
    angles += angles[:1]
    old_plot = old_vals + old_vals[:1]
    new_plot = new_vals + new_vals[:1]

    fig, ax = plt.subplots(figsize=(7.6, 6.8), subplot_kw=dict(polar=True))
    ax.plot(angles, old_plot, color=SLATE, linewidth=2.2, linestyle="--", label="Old Baseline (n=138, rerank=True)")
    ax.fill(angles, old_plot, color=SLATE, alpha=0.15)
    ax.plot(angles, new_plot, color=TEAL, linewidth=2.6, label="New Architecture (n=138, rerank=False)")
    ax.fill(angles, new_plot, color=TEAL, alpha=0.22)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=10, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(["20%", "40%", "60%", "80%", "100%"], fontsize=8.5, color=SLATE)
    ax.set_title("Baseline vs New Architecture (138-Query Spider Comparison)", pad=22, fontsize=13, fontweight="bold", color=NAVY)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=False, fontsize=10)
    fig.tight_layout()
    fig.savefig(IMG_DIR / "chart9_spider_baseline_vs_new.png", dpi=200, bbox_inches="tight")
    fig.savefig(IMG_DIR / "chart9_spider_baseline_vs_new.svg", bbox_inches="tight")
    plt.close(fig)
    print("Generated chart9_spider_baseline_vs_new.png + .svg")


if __name__ == "__main__":
    main()
