#!/usr/bin/env python3
"""
step4_visualize_results.py
===========================
Generates three publication-ready figures from the MST-FActScore pilot results.

  Figure 1: Hallucination Breakdown (stacked bar chart)
  Figure 2: FActScore Comparison — Original vs. Corrected (grouped bar chart)
  Figure 3: Summary Table (matplotlib table image)

Figures are saved to outputs/ at 300 DPI.

Usage (from pilot/ directory):
    python step4_visualize_results.py
"""

import json
import os

try:
    import matplotlib
    matplotlib.use("Agg")  # non-interactive backend
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    import numpy as np
except ImportError:
    raise SystemExit(
        "matplotlib and numpy are required. "
        "Install them with: pip install matplotlib numpy"
    )

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUTS_DIR = os.path.join(SCRIPT_DIR, "outputs")
RESULTS_FILE = os.path.join(OUTPUTS_DIR, "pilot_mst_results.json")

FIG1_PATH = os.path.join(OUTPUTS_DIR, "pilot_figure1_hallucination_breakdown.png")
FIG2_PATH = os.path.join(OUTPUTS_DIR, "pilot_figure2_factscore_comparison.png")
FIG3_PATH = os.path.join(OUTPUTS_DIR, "pilot_figure3_summary_table.png")

LANGUAGES = ["en", "ar", "ta"]
LANG_LABELS = {"en": "English", "ar": "Arabic", "ta": "Tamil"}

# Color palette
COLOR_CONFIRMED = "#d62728"   # red   — confirmed hallucinations
COLOR_SOURCE_GAP = "#ff7f0e"  # orange — source gaps
COLOR_WD_SUPPORT = "#2ca02c"  # green  — wikidata supported (reclassified)
COLOR_ORIG = "#1f77b4"        # blue   — original FActScore
COLOR_CORR = "#ff7f0e"        # orange — corrected FActScore

FONT_SIZE = 13
TITLE_SIZE = 14
DPI = 300

plt.rcParams.update({
    "font.size": FONT_SIZE,
    "axes.titlesize": TITLE_SIZE,
    "axes.labelsize": FONT_SIZE,
    "xtick.labelsize": FONT_SIZE,
    "ytick.labelsize": FONT_SIZE,
    "legend.fontsize": FONT_SIZE - 1,
})


# ---------------------------------------------------------------------------
# Figure 1: Hallucination Breakdown (stacked bar)
# ---------------------------------------------------------------------------

def plot_figure1(results: dict) -> None:
    """Stacked bar chart showing breakdown of unsupported facts per language."""
    langs = LANGUAGES
    x = np.arange(len(langs))

    confirmed = [results[l]["confirmed_hallucinations"] for l in langs]
    source_gaps = [results[l]["source_gaps"] for l in langs]
    wd_supported = [results[l]["wikidata_supported"] for l in langs]

    fig, ax = plt.subplots(figsize=(8, 6))

    bars_confirmed = ax.bar(x, confirmed, color=COLOR_CONFIRMED, label="Confirmed Hallucinations", zorder=3)
    bars_sg = ax.bar(x, source_gaps, bottom=confirmed, color=COLOR_SOURCE_GAP, label="Source Gaps", zorder=3)
    bars_wd = ax.bar(
        x,
        wd_supported,
        bottom=[c + s for c, s in zip(confirmed, source_gaps)],
        color=COLOR_WD_SUPPORT,
        label="Wikidata Supported",
        zorder=3,
    )

    # Value annotations
    for i in range(len(langs)):
        total_bar = confirmed[i] + source_gaps[i] + wd_supported[i]
        if confirmed[i] > 0:
            ax.text(
                x[i], confirmed[i] / 2, str(confirmed[i]),
                ha="center", va="center", color="white", fontsize=11, fontweight="bold"
            )
        if source_gaps[i] > 0:
            ax.text(
                x[i], confirmed[i] + source_gaps[i] / 2, str(source_gaps[i]),
                ha="center", va="center", color="white", fontsize=11, fontweight="bold"
            )
        if wd_supported[i] > 0:
            ax.text(
                x[i], confirmed[i] + source_gaps[i] + wd_supported[i] / 2,
                str(wd_supported[i]),
                ha="center", va="center", color="white", fontsize=11, fontweight="bold"
            )

    ax.set_xticks(x)
    ax.set_xticklabels([LANG_LABELS[l] for l in langs])
    ax.set_ylabel("Fact Count")
    ax.set_title("Breakdown of Wikipedia-Unsupported Facts")
    ax.legend(loc="upper left")
    ax.yaxis.grid(True, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(FIG1_PATH, dpi=DPI)
    plt.close(fig)
    print(f"[OK] Figure 1 saved to {FIG1_PATH}")


# ---------------------------------------------------------------------------
# Figure 2: FActScore Comparison (grouped bar)
# ---------------------------------------------------------------------------

def plot_figure2(results: dict) -> None:
    """Grouped bar chart: Original vs. Corrected FActScore per language."""
    langs = LANGUAGES
    x = np.arange(len(langs))
    width = 0.35

    orig_fs = [results[l]["original_factscore"] for l in langs]
    corr_fs = [results[l]["corrected_factscore"] for l in langs]

    fig, ax = plt.subplots(figsize=(8, 6))

    bars_orig = ax.bar(x - width / 2, orig_fs, width, color=COLOR_ORIG, label="Original FActScore", zorder=3)
    bars_corr = ax.bar(x + width / 2, corr_fs, width, color=COLOR_CORR, label="Corrected FActScore", zorder=3)

    # Annotate with values
    for bar in bars_orig:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.005,
            f"{bar.get_height():.3f}",
            ha="center", va="bottom", fontsize=11
        )
    for bar in bars_corr:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.005,
            f"{bar.get_height():.3f}",
            ha="center", va="bottom", fontsize=11
        )

    # Draw gap arrows
    for i in range(len(langs)):
        gap = corr_fs[i] - orig_fs[i]
        if gap > 0.005:
            ax.annotate(
                f"+{gap:.3f}",
                xy=(x[i], max(orig_fs[i], corr_fs[i]) + 0.03),
                ha="center", va="bottom", fontsize=10,
                color="#555555",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([LANG_LABELS[l] for l in langs])
    ax.set_ylabel("FActScore")
    ax.set_ylim(0, 1.05)
    ax.set_title("Original vs. Corrected FActScore by Language")
    ax.legend(loc="upper right")
    ax.yaxis.grid(True, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(FIG2_PATH, dpi=DPI)
    plt.close(fig)
    print(f"[OK] Figure 2 saved to {FIG2_PATH}")


# ---------------------------------------------------------------------------
# Figure 3: Summary Table
# ---------------------------------------------------------------------------

def plot_figure3(results: dict) -> None:
    """Render the pilot results as a formatted matplotlib table image."""
    col_labels = [
        "Language", "Total", "Unsup", "Conf.Hall",
        "WD Supp", "Src Gap", "SrcGap%", "OrigFS", "CorrFS",
    ]

    rows = []
    for lang in LANGUAGES:
        r = results[lang]
        rows.append([
            LANG_LABELS[lang],
            str(r["total_facts"]),
            str(r["unsupported"]),
            str(r["confirmed_hallucinations"]),
            str(r["wikidata_supported"]),
            str(r["source_gaps"]),
            f"{r['source_gap_pct']:.1f}%",
            f"{r['original_factscore']:.3f}",
            f"{r['corrected_factscore']:.3f}",
        ])

    fig, ax = plt.subplots(figsize=(14, 3))
    ax.axis("off")

    tbl = ax.table(
        cellText=rows,
        colLabels=col_labels,
        cellLoc="center",
        loc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(12)
    tbl.scale(1.2, 2.0)

    # Style header row
    for col_idx in range(len(col_labels)):
        tbl[0, col_idx].set_facecolor("#2c3e50")
        tbl[0, col_idx].set_text_props(color="white", fontweight="bold")

    # Alternating row colors
    row_colors = ["#ecf0f1", "#ffffff"]
    for row_idx in range(1, len(rows) + 1):
        for col_idx in range(len(col_labels)):
            tbl[row_idx, col_idx].set_facecolor(row_colors[(row_idx - 1) % 2])

    ax.set_title(
        "MST-FActScore Pilot Results Summary",
        fontsize=TITLE_SIZE,
        fontweight="bold",
        pad=20,
    )

    fig.tight_layout()
    fig.savefig(FIG3_PATH, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Figure 3 saved to {FIG3_PATH}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """Generate all three figures from pilot_mst_results.json."""
    os.makedirs(OUTPUTS_DIR, exist_ok=True)

    if not os.path.exists(RESULTS_FILE):
        raise SystemExit(
            f"Results file not found: {RESULTS_FILE}\n"
            "Run step3_pilot_mst_analysis.py first."
        )

    with open(RESULTS_FILE, "r", encoding="utf-8") as fh:
        results = json.load(fh)

    print(f"[INFO] Loaded results for languages: {list(results.keys())}")

    plot_figure1(results)
    plot_figure2(results)
    plot_figure3(results)

    print("\n[OK] All figures generated successfully.")
    print(f"     Output directory: {OUTPUTS_DIR}")


if __name__ == "__main__":
    main()
