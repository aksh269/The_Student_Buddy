"""Generate chart10_faq50_three_settings and refresh chart6_before_after_headline with latest post-FAQ numbers."""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
IMG_DIR = ROOT / "docs" / "img"
NAVY = "#1E3A5F"
BLUE = "#3B82F6"
TEAL = "#0D9488"
AMBER = "#D97706"
SLATE = "#64748B"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def save_both(fig, stem: str) -> None:
    fig.tight_layout()
    fig.savefig(IMG_DIR / f"{stem}.png", dpi=200, bbox_inches="tight")
    fig.savefig(IMG_DIR / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)


def refresh_chart6() -> None:
    e2e = json.loads((ROOT / "results" / "e2e_final_post_faq.json").read_text(encoding="utf-8"))
    labels = ["Faithfulness\n(out of 5)", "Completeness\n(out of 5)"]
    before = [3.44, 3.12]
    after = [e2e["faithfulness_1_to_5"], e2e["completeness_1_to_5"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.2))
    x = np.arange(len(labels))
    w = 0.35
    b1 = ax1.bar(x - w/2, before, w, label="Baseline (n=138)", color=SLATE)
    b2 = ax1.bar(x + w/2, after, w, label="Final System (n=132)", color=TEAL)
    for b, v in zip(b1, before):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.1, f"{v:.2f}", ha="center", fontweight="bold", color=NAVY)
    for b, v in zip(b2, after):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.1, f"{v:.2f}", ha="center", fontweight="bold", color=TEAL)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 5.5)
    ax1.set_title("Answer Quality (1–5 Scale)")
    ax1.legend(frameon=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.3)

    m_lbls = ["Hit@6\n(Search)", "Answer\nCorrectness", "Clarifier\nRecall"]
    m_vals = [e2e["hit_at_k"] * 100, e2e["answer_correctness"] * 100, e2e["clarification_recall"] * 100]
    b3 = ax2.bar(m_lbls, m_vals, color=[BLUE, TEAL, AMBER], width=0.5)
    for b, v in zip(b3, m_vals):
        ax2.text(b.get_x() + b.get_width()/2, v + 2, f"{v:.1f}%", ha="center", fontweight="bold", color=NAVY)
    ax2.set_ylim(0, 110)
    ax2.set_ylabel("Percentage (%)")
    ax2.set_title("Final End-to-End Headline (n=132, Post-FAQ)")
    ax2.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart6_before_after_headline")


def make_chart10_faq50() -> None:
    off = json.loads((ROOT / "results" / "faq50_off.json").read_text(encoding="utf-8"))
    on_ex = json.loads((ROOT / "results" / "faq50_on_exact.json").read_text(encoding="utf-8"))
    on_pa = json.loads((ROOT / "results" / "faq50_on_paraphrases.json").read_text(encoding="utf-8"))

    groups = ["FAQ-OFF\n(n=50)", "FAQ-ON Exact\n(n=50)", "FAQ-ON Paraphrases\n(n=100)"]
    kfr = [off["key_fact_recall"] * 100, on_ex["key_fact_recall"] * 100, on_pa["key_fact_recall"] * 100]
    corr = [(off["judge_correctness_1_to_5"] / 5) * 100, (on_ex["judge_correctness_1_to_5"] / 5) * 100, (on_pa["judge_correctness_1_to_5"] / 5) * 100]
    nwn = [off["no_wrong_numbers_rate"] * 100, on_ex["no_wrong_numbers_rate"] * 100, on_pa["no_wrong_numbers_rate"] * 100]

    x = np.arange(len(groups))
    w = 0.25
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    b1 = ax.bar(x - w, kfr, w, label="Key-Fact Recall (%)", color=BLUE)
    b2 = ax.bar(x, corr, w, label="Judge Correctness (% of 5)", color=TEAL)
    b3 = ax.bar(x + w, nwn, w, label="No Wrong Numbers (%)", color=AMBER)
    for bars in (b1, b2, b3):
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width()/2, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    ax.set_ylim(0, 114)
    ax.set_ylabel("Score (%)")
    ax.set_title("50-Question FAQ Evaluation Across Three Settings")
    ax.legend(frameon=False, ncol=3)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart10_faq50_three_settings")


def main() -> None:
    refresh_chart6()
    make_chart10_faq50()
    print("Updated chart6 and generated chart10_faq50_three_settings")


if __name__ == "__main__":
    main()
