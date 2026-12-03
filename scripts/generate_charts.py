"""Generate Charts 1-7 (and Chart 8 if transcripts.json exists) as both PNG and SVG in docs/img/."""
from __future__ import annotations

import csv
import json
import collections
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "img"

NAVY = "#1E3A5F"
BLUE = "#3B82F6"
TEAL = "#0D9488"
AMBER = "#D97706"
SLATE = "#64748B"
RED = "#DC2626"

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


def chart1_corpus() -> None:
    rows = list(csv.DictReader((ROOT / "data_audit" / "inventory.csv").open(encoding="utf-8")))
    counts = collections.Counter(r["folder_category"] for r in rows)
    dups = sum(1 for r in rows if r["is_duplicate_of"].strip())
    labels = [k.replace("_", " ").title() for k, _ in counts.most_common()][::-1]
    vals = [v for _, v in counts.most_common()][::-1]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    bars = ax.barh(labels, vals, color=BLUE, edgecolor=NAVY, linewidth=0.5)
    for b, v in zip(bars, vals):
        ax.text(v + 3, b.get_y() + b.get_height()/2, str(v), va="center", fontsize=9.5, color=NAVY, fontweight="bold")
    ax.set_xlabel("Number of Markdown Files")
    ax.set_title(f"Knowledge Base Composition ({len(rows)} Files, {dups} Duplicates Flagged)")
    ax.set_xlim(0, max(vals) + 28)
    ax.grid(axis="x", linestyle="--", alpha=0.3)
    save_both(fig, "chart1_corpus_composition")


def chart2_baseline_failures() -> None:
    labels = ["In Docs, Missed\n(Retrieval/Chunking)", "Missing from\nCorpus", "Judge Scoring\nError", "Ambiguous\nQuestion", "Other / Partial\nCoverage"]
    vals = [15, 14, 4, 3, 6]
    colors = [AMBER, SLATE, BLUE, TEAL, "#94A3B8"]
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    bars = ax.bar(labels, vals, color=colors, edgecolor=NAVY, linewidth=0.6, width=0.58)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width()/2, v + 0.35, str(v), ha="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.set_ylabel("Number of Probed Queries (n=42)")
    ax.set_title("Why Baseline Queries Failed (42-Query Audit)")
    ax.set_ylim(0, 18)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart2_baseline_failures")


def chart3_baseline_categories() -> None:
    cats = ["Academics\n(n=31)", "Admissions\n(n=30)", "Fees &\nSchol. (24)", "Hostel &\nCampus (23)", "General\n(n=16)", "Faculty &\nAdmin (7)", "Placements\n(n=6)"]
    prec = [31.90, 33.00, 27.92, 42.74, 40.00, 21.71, 60.83]
    rec = [33.68, 39.07, 30.25, 50.57, 40.62, 31.43, 56.67]
    x = np.arange(len(cats))
    w = 0.36
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    ax.bar(x - w/2, prec, w, label="Context Precision@k (%)", color=BLUE)
    ax.bar(x + w/2, rec, w, label="Context Recall (%)", color=TEAL)
    ax.set_xticks(x)
    ax.set_xticklabels(cats)
    ax.set_ylabel("Score (%)")
    ax.set_ylim(0, 75)
    ax.set_title("Baseline Search Quality by Topic Category (n=138, excl. Events n=1)")
    ax.legend(frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart3_baseline_by_category")


def chart4_search_comparison() -> None:
    files = [
        ("BM25 Only\n(E2, k=5)", "E2.json", SLATE),
        ("Dense Only\n(E1, k=5)", "E1.json", BLUE),
        ("Hybrid RRF\n(E3, k=5)", "E3.json", TEAL),
        ("Hybrid+Filters\n(E9, k=6)", "E9.json", TEAL),
        ("No Meta Boost\n(Ablation, k=6)", "ablation_no_metadata.json", NAVY),
    ]
    labels, hits, err_lo, err_hi, cols = [], [], [], [], []
    for lbl, fn, col in files:
        d = json.loads((ROOT / "results" / fn).read_text(encoding="utf-8"))
        h = d["hit_at_k"] * 100
        lo, hi = d["hit_at_k_ci95"]
        labels.append(lbl)
        hits.append(h)
        err_lo.append(h - lo * 100)
        err_hi.append(hi * 100 - h)
        cols.append(col)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(len(labels))
    bars = ax.bar(x, hits, yerr=[err_lo, err_hi], capsize=5, color=cols, edgecolor=NAVY, linewidth=0.6, width=0.55)
    for b, v in zip(bars, hits):
        ax.text(b.get_x() + b.get_width()/2, v + 5.8, f"{v:.1f}%", ha="center", fontsize=10, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Hit@k (%) with 95% CI")
    ax.set_ylim(0, 108)
    ax.set_title("Search Method Comparison (Note: Hybrid+Reranker E4 Blocked on CPU)")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart4_search_comparison")


def chart5_clarification() -> None:
    vague = json.loads((ROOT / "results" / "vague_set_eval.json").read_text(encoding="utf-8"))
    splits = json.loads((ROOT / "results" / "E10_clarifier_splits.json").read_text(encoding="utf-8"))
    labels = ["Vague Set\n(Dev, n=42)", "Vague Set\n(Held-out, n=42)", "Gold Split\n(Dev, n=66)", "Gold Split\n(Held-out, n=66)"]
    ask_rate = [vague["dev"]["vague_ask_rate"] * 100, vague["heldout_test"]["vague_ask_rate"] * 100, splits["dev"]["recall"] * 100, splits["heldout_test"]["recall"] * 100]
    false_ask = [vague["dev"]["false_ask_rate"] * 100, vague["heldout_test"]["false_ask_rate"] * 100, splits["dev"]["false_ask_rate"] * 100, splits["heldout_test"]["false_ask_rate"] * 100]

    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.8, 4.3))
    b1 = ax.bar(x - w/2, ask_rate, w, label="Ambiguous Caught (%)", color=TEAL)
    b2 = ax.bar(x + w/2, false_ask, w, label="Unnecessary Ask Rate (%)", color=AMBER)
    for b, v in zip(b1, ask_rate):
        ax.text(b.get_x() + b.get_width()/2, v + 2, f"{v:.1f}%", ha="center", fontsize=9.5, fontweight="bold", color=NAVY)
    for b, v in zip(b2, false_ask):
        ax.text(b.get_x() + b.get_width()/2, v + 2, f"{v:.1f}%", ha="center", fontsize=9.5, fontweight="bold", color=AMBER)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Percentage (%)")
    ax.set_ylim(0, 115)
    ax.set_title("Clarification Gate Accuracy on Vague & Gold Held-Out Splits")
    ax.legend(frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart5_clarification_results")


def chart6_before_after() -> None:
    e2e = json.loads((ROOT / "results" / "e2e_final.json").read_text(encoding="utf-8"))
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
    ax2.set_title("Final End-to-End Headline (n=132, rerank=False)")
    ax2.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart6_before_after_headline")


def chart7_latency_and_load() -> None:
    e2e = json.loads((ROOT / "results" / "e2e_final.json").read_text(encoding="utf-8"))
    st = json.loads((ROOT / "results" / "stress_test.json").read_text(encoding="utf-8"))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 4.2))
    # Panel 1: Before vs After latency
    x = np.arange(2)
    w = 0.35
    b_p50 = [10.5865, e2e["e2e_latency_p50_ms"] / 1000]
    b_p95 = [21.8237, e2e["e2e_latency_p95_ms"] / 1000]
    ax1.bar(x - w/2, b_p50, w, label="Median (p50)", color=BLUE)
    ax1.bar(x + w/2, b_p95, w, label="95th Percentile (p95)", color=AMBER)
    for i, (v1, v2) in enumerate(zip(b_p50, b_p95)):
        ax1.text(i - w/2, v1 + 0.8, f"{v1:.1f}s", ha="center", fontsize=9.5, fontweight="bold", color=NAVY)
        ax1.text(i + w/2, v2 + 0.8, f"{v2:.1f}s", ha="center", fontsize=9.5, fontweight="bold", color=AMBER)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Baseline\n(n=138)", "Final System\n(n=132)"])
    ax1.set_ylabel("Response Time (seconds)")
    ax1.set_ylim(0, 42)
    ax1.set_title("End-to-End Response Time (Slower on Final)")
    ax1.legend(frameon=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.3)

    # Panel 2: Load test
    lvls = st["levels"]
    conc = [str(l["concurrency"]) for l in lvls]
    p50s = [l["p50_ms"] / 1000 for l in lvls]
    rps = [l["throughput_rps"] for l in lvls]
    ax2.plot(conc, p50s, marker="o", linewidth=2.2, color=TEAL, label="p50 Latency (s)")
    ax2.set_xlabel("Concurrent Users (90s each, 0% errors)")
    ax2.set_ylabel("Median Latency (s)", color=TEAL)
    ax2.set_ylim(0, 28)
    ax2.grid(axis="y", linestyle="--", alpha=0.3)
    ax2_r = ax2.twinx()
    ax2_r.plot(conc, rps, marker="s", linestyle="--", linewidth=2, color=NAVY, label="Throughput (req/s)")
    ax2_r.set_ylabel("Throughput (req/s)", color=NAVY)
    ax2_r.set_ylim(0, 1.2)
    ax2.set_title("Live Load Test (0% Errors up to 16 Users)")
    save_both(fig, "chart7_latency_and_load")


def chart8_live_edge() -> None:
    tpath = ROOT / "qa" / "ui_tests" / "transcripts.json"
    if not tpath.exists():
        return
    data = json.loads(tpath.read_text(encoding="utf-8"))
    sbg = data["summary_by_group"]
    groups = sorted(sbg.keys())
    works = [sbg[g]["Works"] for g in groups]
    partly = [sbg[g]["Partly works"] for g in groups]
    fails = [sbg[g]["Does not work"] for g in groups]

    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    x = np.arange(len(groups))
    ax.bar(x, works, label="Works", color=TEAL)
    ax.bar(x, partly, bottom=works, label="Partly works", color=AMBER)
    bottom2 = [w + p for w, p in zip(works, partly)]
    ax.bar(x, fails, bottom=bottom2, label="Does not work", color=RED)
    for i, (w, p, f) in enumerate(zip(works, partly, fails)):
        tot = w + p + f
        ax.text(i, tot + 0.3, f"{w}/{tot}", ha="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels([f"Group {g}" for g in groups])
    ax.set_ylabel("Number of Live Edge Tests")
    ax.set_ylim(0, max(w + p + f for w, p, f in zip(works, partly, fails)) + 3)
    ax.set_title(f"Live Microsoft Edge Test Results by Group (n={data['total_tests']})")
    ax.legend(frameon=False, ncol=3)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    save_both(fig, "chart8_live_edge_results")


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    chart1_corpus()
    chart2_baseline_failures()
    chart3_baseline_categories()
    chart4_search_comparison()
    chart5_clarification()
    chart6_before_after()
    chart7_latency_and_load()
    chart8_live_edge()
    print("Charts generated in", IMG_DIR)


if __name__ == "__main__":
    main()
