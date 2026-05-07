"""
scripts/plot_results.py
========================
Standalone figure & table generator for the research paper.
Reads  scripts/results/raw_scores.json  (produced by evaluate_retrieval.py).

Generates (in scripts/results/):
  fig1_recall_at_k.png/.pdf
  fig2_precision_at_k.png/.pdf
  fig3_ablation_horizontal.png/.pdf
  fig4_category_heatmap.png/.pdf
  paper_tables_latex.txt   (improved — ready to paste into paper)
  results_summary.txt      (human-readable narrative with % improvements)

Run from project root:
    python scripts/plot_results.py
"""

import json
import math
from collections import defaultdict
from pathlib import Path

# ── paths ─────────────────────────────────────────────────────────────────────
RESULTS_DIR = Path(__file__).parent / "results"
RAW_JSON    = RESULTS_DIR / "raw_scores.json"

# ── matplotlib IEEE style ─────────────────────────────────────────────────────
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

plt.rcParams.update({
    "font.family":        "serif",
    "font.serif":         ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size":          9,
    "axes.titlesize":     9,
    "axes.labelsize":     8.5,
    "xtick.labelsize":    8,
    "ytick.labelsize":    8,
    "legend.fontsize":    7.5,
    "legend.framealpha":  0.9,
    "legend.edgecolor":   "#cccccc",
    "figure.dpi":         150,
    "savefig.dpi":        300,
    "savefig.bbox":       "tight",
    "axes.spines.top":    False,
    "axes.spines.right":  False,
    "axes.grid":          True,
    "grid.alpha":         0.25,
    "grid.linestyle":     "--",
    "grid.linewidth":     0.6,
    "lines.linewidth":    1.8,
    "lines.markersize":   5.5,
})

# ── colour palette (colorblind-friendly) ──────────────────────────────────────
COLORS = {
    "BM25 (Baseline)":                         "#555555",   # grey
    "Dense Single-Source":                     "#0072B2",   # blue
    "Dense Multi-Source":                      "#E69F00",   # amber
    "Ours (Multi-Query+Multi-Src+Rerank)":     "#009E73",   # green
    "A — Single-Query / Single-Src":           "#0072B2",
    "B — Multi-Query / Single-Src":            "#E69F00",
    "C — Multi-Query / Multi-Src":             "#CC79A7",   # pink
    "D — Full System":                         "#009E73",
}

MARKERS = {
    "BM25 (Baseline)":                         ("s", "--"),
    "Dense Single-Source":                     ("o", "-"),
    "Dense Multi-Source":                      ("^", "-"),
    "Ours (Multi-Query+Multi-Src+Rerank)":     ("D", "-"),
}

K_VALUES = [1, 3, 5, 10, 20]

# ─────────────────────────────────────────────────────────────────────────────
# DATA LOADER
# ─────────────────────────────────────────────────────────────────────────────

def load_data():
    with open(RAW_JSON, encoding="utf-8") as f:
        raw = json.load(f)

    def aggregate(system):
        rows = system["per_query"]
        n    = len(rows)
        agg  = {}
        for k in K_VALUES:
            agg[f"P@{k}"] = round(sum(r[f"P@{k}"] for r in rows) / n, 4)
            agg[f"R@{k}"] = round(sum(r[f"R@{k}"] for r in rows) / n, 4)
        agg["MRR"]     = round(sum(r["MRR"]     for r in rows) / n, 4)
        agg["nDCG@10"] = round(sum(r["nDCG@10"] for r in rows) / n, 4)
        return agg

    def cat_aggregate(system):
        """Per-category averages of nDCG@10 and P@5."""
        cat_rows = defaultdict(list)
        for r in system["per_query"]:
            cat_rows[r["category"]].append(r)
        result = {}
        for cat, rows in cat_rows.items():
            n = len(rows)
            result[cat] = {
                "nDCG@10": round(sum(r["nDCG@10"] for r in rows) / n, 4),
                "P@5":     round(sum(r["P@5"]     for r in rows) / n, 4),
                "MRR":     round(sum(r["MRR"]     for r in rows) / n, 4),
            }
        return result

    exp1 = [
        {"name": s["name"], "agg": aggregate(s), "cat": cat_aggregate(s)}
        for s in raw["experiment_1"]
    ]
    exp2 = [
        {"name": s["name"], "agg": aggregate(s), "cat": cat_aggregate(s)}
        for s in raw["experiment_2"]
    ]
    return exp1, exp2


# ─────────────────────────────────────────────────────────────────────────────
# FIG 1 — Recall@K curves
# ─────────────────────────────────────────────────────────────────────────────

def fig1_recall_at_k(exp1, save_dir):
    fig, ax = plt.subplots(figsize=(3.6, 2.8))

    for r in exp1:
        name   = r["name"]
        y      = [r["agg"][f"R@{k}"] for k in K_VALUES]
        marker, ls = MARKERS.get(name, ("o", "-"))
        color  = COLORS.get(name, "#333333")
        # Shorten label for legend
        short  = _short(name)
        ax.plot(K_VALUES, y, linestyle=ls, marker=marker,
                color=color, label=short,
                markerfacecolor="white", markeredgewidth=1.6, zorder=3)

    # Shade under "Full System" curve
    full = next(r for r in exp1 if "Rerank" in r["name"])
    yfull = [full["agg"][f"R@{k}"] for k in K_VALUES]
    ax.fill_between(K_VALUES, yfull, alpha=0.07,
                    color=COLORS["Ours (Multi-Query+Multi-Src+Rerank)"])

    ax.set_xlabel("K  (number of retrieved chunks)")
    ax.set_ylabel("Recall @ K")
    ax.set_title("Recall@K — Retrieval System Comparison", pad=6)
    ax.set_xticks(K_VALUES)
    ax.set_ylim(0, 0.70)
    ax.legend(loc="lower right", frameon=True, handlelength=2.0)
    _save(fig, save_dir, "fig1_recall_at_k")


# ─────────────────────────────────────────────────────────────────────────────
# FIG 2 — Precision@K curves
# ─────────────────────────────────────────────────────────────────────────────

def fig2_precision_at_k(exp1, save_dir):
    fig, ax = plt.subplots(figsize=(3.6, 2.8))

    for r in exp1:
        name   = r["name"]
        y      = [r["agg"][f"P@{k}"] for k in K_VALUES]
        marker, ls = MARKERS.get(name, ("o", "-"))
        color  = COLORS.get(name, "#333333")
        ax.plot(K_VALUES, y, linestyle=ls, marker=marker,
                color=color, label=_short(name),
                markerfacecolor="white", markeredgewidth=1.6, zorder=3)

    ax.set_xlabel("K  (number of retrieved chunks)")
    ax.set_ylabel("Precision @ K")
    ax.set_title("Precision@K — Retrieval System Comparison", pad=6)
    ax.set_xticks(K_VALUES)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="upper right", frameon=True, handlelength=2.0)
    _save(fig, save_dir, "fig2_precision_at_k")


# ─────────────────────────────────────────────────────────────────────────────
# FIG 3 — Ablation: HORIZONTAL grouped bar chart (fixes all overlap)
# ─────────────────────────────────────────────────────────────────────────────

def fig3_ablation_horizontal(exp2, save_dir):
    """
    Horizontal grouped bars — one distinct color per METRIC (not per config).
    Labels sit to the RIGHT of each bar so nothing overlaps.
    Legend anchored ABOVE the axes so it never covers bars.
    """
    # ── data ──────────────────────────────────────────────────────────────────
    p5   = [r["agg"]["P@5"]     for r in exp2]
    mrr  = [r["agg"]["MRR"]     for r in exp2]
    ndcg = [r["agg"]["nDCG@10"] for r in exp2]

    # ── y-axis labels (short, two-line) ───────────────────────────────────────
    ylabels = [
        "A  Single-Query\n    Single-Source",
        "B  Multi-Query\n    Single-Source",
        "C  Multi-Query\n    Multi-Source",
        "D  Full System\n    (+ Reranker)",
    ]

    # ── distinct colors per METRIC ────────────────────────────────────────────
    METRIC_COLORS = {
        "P@5":     "#2166ac",   # blue
        "MRR":     "#d6604d",   # red-orange
        "nDCG@10": "#1a9641",   # green
    }

    n  = len(exp2)
    y  = np.arange(n)
    h  = 0.24   # bar height

    # Extra right margin so value labels don't get clipped
    fig, ax = plt.subplots(figsize=(6.0, 3.4))

    offsets = [-h, 0, h]   # P@5 on top, nDCG@10 on bottom within each config

    for offset, (metric, color), vals in zip(
        offsets,
        METRIC_COLORS.items(),
        [p5, mrr, ndcg],
    ):
        bars = ax.barh(
            y + offset, vals, h,
            color=color, alpha=0.88,
            edgecolor="white", linewidth=0.5,
            label=metric,
        )
        # Value label to the RIGHT of each bar (outside — never overlaps)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_width() + 0.012,
                bar.get_y() + bar.get_height() / 2,
                f"{v:.3f}",
                ha="left", va="center",
                fontsize=7.2, color=color, fontweight="bold",
            )

    # ── reference lines ───────────────────────────────────────────────────────
    for x_ref in [0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        ax.axvline(x_ref, color="#dddddd", linewidth=0.6, linestyle="--", zorder=0)

    # ── axes formatting ───────────────────────────────────────────────────────
    ax.set_yticks(y)
    ax.set_yticklabels(ylabels, fontsize=8.2)
    ax.set_xlabel("Score", labelpad=6)
    ax.set_title("Ablation Study — Component Contribution",
                 pad=28, fontsize=10)   # extra pad reserves space for legend
    ax.set_xlim(0.0, 1.08)             # right headroom for value labels
    ax.set_ylim(-0.6, n - 0.4)
    ax.invert_yaxis()                   # Config A at top
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)

    # ── legend ABOVE the plot (bbox_to_anchor ties it to axes top) ───────────
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),   # just above axes
        ncol=3,
        frameon=True,
        fontsize=8,
        handlelength=1.4,
        handletextpad=0.5,
        columnspacing=1.2,
        edgecolor="#cccccc",
    )

    # ── delta annotation — placed in the top-right OUTSIDE all bars ───────────
    delta = ndcg[-1] - ndcg[0]
    ax.text(
        1.06, n - 1,                  # far right, at Config D row
        f"+{delta:.3f}\nnDCG@10\nvs A",
        ha="center", va="center",
        fontsize=6.5, color=METRIC_COLORS["nDCG@10"],
        linespacing=1.4,
        bbox=dict(boxstyle="round,pad=0.25", fc="white",
                  ec=METRIC_COLORS["nDCG@10"], lw=0.7, alpha=0.9),
    )

    plt.tight_layout()
    _save(fig, save_dir, "fig3_ablation_horizontal")


# ─────────────────────────────────────────────────────────────────────────────
# FIG 4 — Category-wise nDCG@10 heatmap
# ─────────────────────────────────────────────────────────────────────────────

def fig4_category_heatmap(exp1, save_dir):
    """
    Heatmap: rows = 5 legal categories, columns = 4 systems.
    Cell value = mean nDCG@10 for that category × system.
    """
    categories = [
        "Bail & Pretrial Detention",
        "Criminal Offences IPC/BNS",
        "Constitutional Rights",
        "Evidence Law",
        "Criminal Procedure CrPC/BNSS",
    ]
    cat_short = [
        "Bail & Pretrial\nDetention",
        "Criminal Offences\nIPC/BNS",
        "Constitutional\nRights",
        "Evidence\nLaw",
        "Criminal Procedure\nCrPC/BNSS",
    ]
    sys_short = ["BM25", "Dense\nSingle", "Dense\nMulti", "Ours\n(Full)"]

    # Build matrix [categories × systems]
    matrix = np.zeros((len(categories), len(exp1)))
    for j, r in enumerate(exp1):
        for i, cat in enumerate(categories):
            matrix[i, j] = r["cat"].get(cat, {}).get("nDCG@10", 0)

    fig, ax = plt.subplots(figsize=(5.0, 3.0))
    im = ax.imshow(matrix, cmap="YlGn", vmin=0.0, vmax=1.0, aspect="auto")

    # Cell text
    for i in range(len(categories)):
        for j in range(len(exp1)):
            val = matrix[i, j]
            # Dark text on light cells, white on dark cells
            text_color = "black" if val < 0.65 else "white"
            ax.text(j, i, f"{val:.3f}",
                    ha="center", va="center",
                    fontsize=8, color=text_color, fontweight="bold")

    ax.set_xticks(range(len(exp1)))
    ax.set_xticklabels(sys_short, fontsize=7.5)
    ax.set_yticks(range(len(categories)))
    ax.set_yticklabels(cat_short, fontsize=7.5)
    ax.set_title("Category-wise nDCG@10 — All Retrieval Systems", pad=8)

    cbar = fig.colorbar(im, ax=ax, shrink=0.85, pad=0.02)
    cbar.set_label("nDCG@10", fontsize=7.5)
    cbar.ax.tick_params(labelsize=7)

    plt.tight_layout()
    _save(fig, save_dir, "fig4_category_heatmap")


# ─────────────────────────────────────────────────────────────────────────────
# LATEX TABLE GENERATOR  (improved, with booktabs-style rules)
# ─────────────────────────────────────────────────────────────────────────────

def build_latex(exp1, exp2):
    lines = []

    # ── Preamble note ─────────────────────────────────────────────────────────
    lines += [
        "% Add to preamble:  \\usepackage{booktabs}",
        "%                   \\usepackage{multirow}",
        "%                   \\usepackage{bold-extra}  % optional",
        "",
    ]

    # ── Table 1: Experiment 1 ─────────────────────────────────────────────────
    metrics = ["P@1", "P@5", "R@5", "R@10", "R@20", "MRR", "nDCG@10"]
    best    = {m: max(r["agg"].get(m, 0) for r in exp1) for m in metrics}

    lines += [
        r"% ───────────────────────────────────────────────────────────────",
        r"% TABLE I  –  Retrieval Performance Comparison",
        r"% ───────────────────────────────────────────────────────────────",
        r"\begin{table}[htbp]",
        r"  \centering",
        r"  \caption{Retrieval Performance Comparison on 50 Indian Legal Queries "
        r"(5 Categories, 10 Queries Each). "
        r"Bold denotes the best result per column. "
        r"All metrics averaged over 50 queries.}",
        r"  \label{tab:retrieval_comparison}",
        r"  \setlength{\tabcolsep}{5pt}",
        r"  \begin{tabular}{lcccccccc}",
        r"    \toprule",
        r"    \textbf{Retrieval System} & \textbf{P@1} & \textbf{P@5} "
        r"& \textbf{R@5} & \textbf{R@10} & \textbf{R@20} "
        r"& \textbf{MRR} & \textbf{nDCG@10} \\",
        r"    \midrule",
    ]

    sys_labels = {
        "BM25 (Baseline)":                         "BM25 (Baseline)",
        "Dense Single-Source":                     "Dense Single-Source",
        "Dense Multi-Source":                      "Dense Multi-Source",
        "Ours (Multi-Query+Multi-Src+Rerank)":     r"\textbf{Ours (Proposed)}",
    }

    for r in exp1:
        agg  = r["agg"]
        name = sys_labels.get(r["name"], r["name"])

        def cell(m):
            v = agg.get(m, 0)
            s = f"{v:.4f}"
            return f"\\textbf{{{s}}}" if abs(v - best[m]) < 1e-6 else s

        row = "    " + name + " & " + " & ".join(cell(m) for m in metrics) + r" \\"
        lines.append(row)

    lines += [
        r"    \bottomrule",
        r"  \end{tabular}",
        r"\end{table}",
        "",
    ]

    # ── Table 2: Experiment 2 (Ablation) ─────────────────────────────────────
    abl_metrics = ["P@5", "R@10", "MRR", "nDCG@10"]
    abl_best    = {m: max(r["agg"].get(m, 0) for r in exp2) for m in abl_metrics}

    abl_meta = [
        ("A", r"$\times$",    r"$\times$",    r"$\times$"),
        ("B", r"\checkmark",  r"$\times$",    r"$\times$"),
        ("C", r"\checkmark",  r"\checkmark",  r"$\times$"),
        ("D", r"\checkmark",  r"\checkmark",  r"\checkmark"),
    ]

    lines += [
        r"% ───────────────────────────────────────────────────────────────",
        r"% TABLE II  –  Ablation Study",
        r"% ───────────────────────────────────────────────────────────────",
        r"\begin{table}[htbp]",
        r"  \centering",
        r"  \caption{Ablation Study: Contribution of Each Pipeline Component. "
        r"$\checkmark$ = component active; $\times$ = component absent. "
        r"Bold denotes the best result per column.}",
        r"  \label{tab:ablation}",
        r"  \setlength{\tabcolsep}{5pt}",
        r"  \begin{tabular}{lccccccc}",
        r"    \toprule",
        r"    \multirow{2}{*}{\textbf{Config}} "
        r"& \multicolumn{3}{c}{\textbf{Components}} "
        r"& \multicolumn{4}{c}{\textbf{Metrics}} \\",
        r"    \cmidrule(lr){2-4} \cmidrule(lr){5-8}",
        r"    & \textbf{Multi-Query} & \textbf{Multi-Source} & \textbf{Reranker} "
        r"& \textbf{P@5} & \textbf{R@10} & \textbf{MRR} & \textbf{nDCG@10} \\",
        r"    \midrule",
    ]

    for (cfg, mq, ms, rr), r in zip(abl_meta, exp2):
        agg = r["agg"]

        def acell(m):
            v = agg.get(m, 0)
            s = f"{v:.4f}"
            return f"\\textbf{{{s}}}" if abs(v - abl_best[m]) < 1e-6 else s

        row = (f"    {cfg} & {mq} & {ms} & {rr} & "
               + " & ".join(acell(m) for m in abl_metrics)
               + r" \\")
        lines.append(row)

    lines += [
        r"    \bottomrule",
        r"  \end{tabular}",
        r"\end{table}",
        "",
    ]

    # ── Table 3: Category-wise nDCG@10 breakdown ──────────────────────────────
    categories = [
        "Bail & Pretrial Detention",
        "Criminal Offences IPC/BNS",
        "Constitutional Rights",
        "Evidence Law",
        "Criminal Procedure CrPC/BNSS",
    ]
    cat_short_tex = [
        "Bail \\& Pretrial Detention",
        "Criminal Offences (IPC/BNS)",
        "Constitutional Rights",
        "Evidence Law",
        "Criminal Procedure (CrPC/BNSS)",
    ]

    lines += [
        r"% ───────────────────────────────────────────────────────────────",
        r"% TABLE III  –  Category-wise nDCG@10 Breakdown",
        r"% ───────────────────────────────────────────────────────────────",
        r"\begin{table}[htbp]",
        r"  \centering",
        r"  \caption{Category-wise nDCG@10 breakdown across all retrieval systems. "
        r"Each cell is the mean nDCG@10 over 10 queries in that category. "
        r"Bold denotes best per row.}",
        r"  \label{tab:category_breakdown}",
        r"  \setlength{\tabcolsep}{5pt}",
        r"  \begin{tabular}{lcccc}",
        r"    \toprule",
        r"    \textbf{Legal Category} & \textbf{BM25} & \textbf{Dense Single} "
        r"& \textbf{Dense Multi} & \textbf{Ours (Proposed)} \\",
        r"    \midrule",
    ]

    for cat, cat_tex in zip(categories, cat_short_tex):
        vals = [r["cat"].get(cat, {}).get("nDCG@10", 0) for r in exp1]
        best_v = max(vals)
        cells = []
        for v in vals:
            s = f"{v:.4f}"
            cells.append(f"\\textbf{{{s}}}" if abs(v - best_v) < 1e-6 else s)
        lines.append("    " + cat_tex + " & " + " & ".join(cells) + r" \\")

    lines += [
        r"    \midrule",
    ]
    # Row for averages
    avg_vals  = [
        sum(r["cat"].get(c, {}).get("nDCG@10", 0) for c in categories) / len(categories)
        for r in exp1
    ]
    best_avg  = max(avg_vals)
    avg_cells = []
    for v in avg_vals:
        s = f"{v:.4f}"
        avg_cells.append(f"\\textbf{{{s}}}" if abs(v - best_avg) < 1e-6 else s)
    lines.append("    \\textit{Overall Average} & " + " & ".join(avg_cells) + r" \\")

    lines += [
        r"    \bottomrule",
        r"  \end{tabular}",
        r"\end{table}",
        "",
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# RESULTS NARRATIVE  (for the paper's Results & Discussion section)
# ─────────────────────────────────────────────────────────────────────────────

def build_narrative(exp1, exp2):
    bm25   = next(r for r in exp1 if "BM25"   in r["name"])
    single = next(r for r in exp1 if "Single"  in r["name"] and "Multi" not in r["name"])
    multi  = next(r for r in exp1 if "Multi-Source" in r["name"])
    ours   = next(r for r in exp1 if "Rerank"  in r["name"])

    def pct(a, b, m):  # % improvement of a over b
        bv = b["agg"][m]
        return (a["agg"][m] - bv) / bv * 100 if bv else 0

    lines = [
        "=" * 70,
        "RESULTS NARRATIVE  (copy key figures into Section III of the paper)",
        "=" * 70,
        "",
        "── EXPERIMENT 1: Retrieval Performance Comparison ────────────────────",
        "",
        f"Full System (Ours) vs BM25 Baseline:",
        f"  P@5     : {ours['agg']['P@5']:.4f}  vs  {bm25['agg']['P@5']:.4f}"
        f"  → +{pct(ours,bm25,'P@5'):5.1f}%",
        f"  R@10    : {ours['agg']['R@10']:.4f}  vs  {bm25['agg']['R@10']:.4f}"
        f"  → +{pct(ours,bm25,'R@10'):5.1f}%",
        f"  MRR     : {ours['agg']['MRR']:.4f}  vs  {bm25['agg']['MRR']:.4f}"
        f"  → +{pct(ours,bm25,'MRR'):5.1f}%",
        f"  nDCG@10 : {ours['agg']['nDCG@10']:.4f}  vs  {bm25['agg']['nDCG@10']:.4f}"
        f"  → +{pct(ours,bm25,'nDCG@10'):5.1f}%",
        "",
        f"Full System (Ours) vs Dense Single-Source:",
        f"  P@5     : {ours['agg']['P@5']:.4f}  vs  {single['agg']['P@5']:.4f}"
        f"  → +{pct(ours,single,'P@5'):5.1f}%",
        f"  R@10    : {ours['agg']['R@10']:.4f}  vs  {single['agg']['R@10']:.4f}"
        f"  → +{pct(ours,single,'R@10'):5.1f}%",
        f"  MRR     : {ours['agg']['MRR']:.4f}  vs  {single['agg']['MRR']:.4f}"
        f"  → +{pct(ours,single,'MRR'):5.1f}%",
        f"  nDCG@10 : {ours['agg']['nDCG@10']:.4f}  vs  {single['agg']['nDCG@10']:.4f}"
        f"  → +{pct(ours,single,'nDCG@10'):5.1f}%",
        "",
        f"Full System (Ours) vs Dense Multi-Source (no reranker):",
        f"  P@5     : {ours['agg']['P@5']:.4f}  vs  {multi['agg']['P@5']:.4f}"
        f"  → +{pct(ours,multi,'P@5'):5.1f}%",
        f"  R@10    : {ours['agg']['R@10']:.4f}  vs  {multi['agg']['R@10']:.4f}"
        f"  → +{pct(ours,multi,'R@10'):5.1f}%",
        f"  MRR     : {ours['agg']['MRR']:.4f}  vs  {multi['agg']['MRR']:.4f}"
        f"  → +{pct(ours,multi,'MRR'):5.1f}%",
        f"  nDCG@10 : {ours['agg']['nDCG@10']:.4f}  vs  {multi['agg']['nDCG@10']:.4f}"
        f"  → +{pct(ours,multi,'nDCG@10'):5.1f}%",
        "",
        "── EXPERIMENT 2: Ablation — Reranker Contribution ───────────────────",
        "",
    ]

    cfg_c = next(r for r in exp2 if r["name"].startswith("C"))
    cfg_d = next(r for r in exp2 if r["name"].startswith("D"))
    cfg_b = next(r for r in exp2 if r["name"].startswith("B"))
    cfg_a = next(r for r in exp2 if r["name"].startswith("A"))

    def pct2(a, b, m):
        bv = b["agg"][m]
        return (a["agg"][m] - bv) / bv * 100 if bv else 0

    lines += [
        "Reranker alone (Config C → D):",
        f"  nDCG@10 : {cfg_d['agg']['nDCG@10']:.4f} vs {cfg_c['agg']['nDCG@10']:.4f}"
        f"  → +{pct2(cfg_d,cfg_c,'nDCG@10'):.1f}%",
        f"  P@5     : {cfg_d['agg']['P@5']:.4f} vs {cfg_c['agg']['P@5']:.4f}"
        f"  → +{pct2(cfg_d,cfg_c,'P@5'):.1f}%",
        f"  MRR     : {cfg_d['agg']['MRR']:.4f} vs {cfg_c['agg']['MRR']:.4f}"
        f"  → +{pct2(cfg_d,cfg_c,'MRR'):.1f}%",
        "",
        "Multi-source alone (Config B → C):",
        f"  nDCG@10 : {cfg_c['agg']['nDCG@10']:.4f} vs {cfg_b['agg']['nDCG@10']:.4f}"
        f"  → +{pct2(cfg_c,cfg_b,'nDCG@10'):.1f}%",
        f"  P@5     : {cfg_c['agg']['P@5']:.4f} vs {cfg_b['agg']['P@5']:.4f}"
        f"  → +{pct2(cfg_c,cfg_b,'P@5'):.1f}%",
        "",
        "Multi-query alone (Config A → B):",
        f"  nDCG@10 : {cfg_b['agg']['nDCG@10']:.4f} vs {cfg_a['agg']['nDCG@10']:.4f}"
        f"  → {pct2(cfg_b,cfg_a,'nDCG@10'):+.1f}%",
        f"  P@5     : {cfg_b['agg']['P@5']:.4f} vs {cfg_a['agg']['P@5']:.4f}"
        f"  → {pct2(cfg_b,cfg_a,'P@5'):+.1f}%",
        "",
        "── KEY FINDING: Reranker is the single biggest contributor ───────────",
        f"  Config C → D (adding reranker):      "
        f"nDCG@10 +{pct2(cfg_d,cfg_c,'nDCG@10'):.1f}%   P@5 +{pct2(cfg_d,cfg_c,'P@5'):.1f}%",
        f"  Config B → C (adding multi-source):  "
        f"nDCG@10 +{pct2(cfg_c,cfg_b,'nDCG@10'):.1f}%   P@5 +{pct2(cfg_c,cfg_b,'P@5'):.1f}%",
        "",
        "=" * 70,
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _short(name):
    mapping = {
        "BM25 (Baseline)":                         "BM25 (Baseline)",
        "Dense Single-Source":                     "Dense Single-Source",
        "Dense Multi-Source":                      "Dense Multi-Source",
        "Ours (Multi-Query+Multi-Src+Rerank)":     "Ours (Proposed)",
    }
    return mapping.get(name, name)


def _save(fig, save_dir, stem):
    for ext in ("png", "pdf"):
        p = save_dir / f"{stem}.{ext}"
        fig.savefig(p)
        print(f"  [OK] {p.name}")
    plt.close(fig)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  Legal RAG — Figure & Table Generator")
    print(f"  Reading: {RAW_JSON}")
    print("=" * 60)

    exp1, exp2 = load_data()

    print("\n[FIGURES]")
    fig1_recall_at_k(exp1, RESULTS_DIR)
    fig2_precision_at_k(exp1, RESULTS_DIR)
    fig3_ablation_horizontal(exp2, RESULTS_DIR)
    fig4_category_heatmap(exp1, RESULTS_DIR)

    print("\n[LATEX TABLES]")
    latex = build_latex(exp1, exp2)
    p = RESULTS_DIR / "paper_tables_latex.txt"
    p.write_text(latex, encoding="utf-8")
    print(f"  [OK] {p.name}")

    print("\n[NARRATIVE]")
    narrative = build_narrative(exp1, exp2)
    p = RESULTS_DIR / "results_summary.txt"
    p.write_text(narrative, encoding="utf-8")
    print(f"  [OK] {p.name}")

    print()
    # Print narrative safely (Windows terminals may not support UTF-8 arrows)
    print(narrative.encode("ascii", errors="replace").decode("ascii"))

    print("\n" + "=" * 60)
    print(f"  All outputs in:  {RESULTS_DIR}/")
    print("=" * 60)


if __name__ == "__main__":
    main()
