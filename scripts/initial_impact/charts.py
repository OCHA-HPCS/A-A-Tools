"""Chart generator for Initial Impact reports.

Produces matplotlib charts embedded in Word/Markdown reports:
- Population exposure by wind band (horizontal bar chart)
- Source comparison chart (A&A Cell vs GDACS vs CHD)
- Admin unit exposure breakdown (top 10 bar chart)

All charts saved as PNG files alongside maps.

Roadmap ID: II-11.06
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def generate_report_charts(
    slug: str,
    report,  # InitialImpactReport
    output_dir: Path,
) -> dict[str, Path]:
    """Generate all report charts and return {name: path} mapping.

    Args:
        slug: Event slug.
        report: Populated InitialImpactReport.
        output_dir: Directory to write chart PNGs.

    Returns:
        Dict mapping chart name to output path.
    """
    import matplotlib
    matplotlib.use("Agg")

    output_dir.mkdir(parents=True, exist_ok=True)
    charts: dict[str, Path] = {}

    try:
        path = _chart_population_by_band(report, output_dir)
        if path:
            charts["population_by_band"] = path
    except Exception as e:
        logger.warning("Population band chart failed: %s", e)

    try:
        path = _chart_source_comparison(report, output_dir)
        if path:
            charts["source_comparison"] = path
    except Exception as e:
        logger.warning("Source comparison chart failed: %s", e)

    try:
        path = _chart_admin_exposure(report, output_dir)
        if path:
            charts["admin_exposure"] = path
    except Exception as e:
        logger.warning("Admin exposure chart failed: %s", e)

    return charts


def _chart_population_by_band(report, output_dir: Path) -> Path | None:
    """Horizontal bar chart: population exposed by wind band."""
    import matplotlib.pyplot as plt
    import numpy as np

    h = report.headline
    bands = []
    values = []
    colors = []

    if h.exposed_population_64kt and h.exposed_population_64kt > 0:
        bands.append("≥64 kt\n(Hurricane)")
        values.append(h.exposed_population_64kt)
        colors.append("#FF0000")
    if h.exposed_population_50kt and h.exposed_population_50kt > 0:
        bands.append("≥50 kt\n(Storm)")
        values.append(h.exposed_population_50kt)
        colors.append("#FF6600")
    if h.exposed_population_34kt and h.exposed_population_34kt > 0:
        bands.append("≥34 kt\n(Gale)")
        values.append(h.exposed_population_34kt)
        colors.append("#FFC000")

    if not values:
        return None

    fig, ax = plt.subplots(figsize=(8, 3.5))
    fig.patch.set_facecolor("white")

    y_pos = np.arange(len(bands))
    bars = ax.barh(y_pos, values, color=colors, edgecolor="black", linewidth=0.5, height=0.6)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(bands, fontsize=10, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlabel("Population Exposed", fontsize=10)
    ax.set_title("Population Exposure by Wind Band", fontsize=12, fontweight="bold", pad=10)

    # Value labels on bars
    for bar, val in zip(bars, values):
        ax.text(bar.get_width() + max(values) * 0.02, bar.get_y() + bar.get_height() / 2,
                f"{val:,}", va="center", fontsize=9, fontweight="bold")

    # Add total annotation
    total = sum(values)
    ax.text(0.98, 0.02, f"Total: {total:,}",
            transform=ax.transAxes, ha="right", va="bottom",
            fontsize=10, fontweight="bold", color="#333333",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#E8E8E8", alpha=0.8))

    ax.set_xlim(0, max(values) * 1.25)
    ax.grid(axis="x", linewidth=0.3, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    out = output_dir / "chart_population_bands.png"
    fig.savefig(str(out), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def _chart_source_comparison(report, output_dir: Path) -> Path | None:
    """Grouped bar chart: A&A Cell vs external source estimates."""
    import matplotlib.pyplot as plt
    import numpy as np

    comp = report.sections.source_comparison
    if comp.state == "not_available":
        return None

    labels = []
    values = []
    colors = []

    if comp.aa_population_total > 0:
        labels.append("A&A Cell\n(WorldPop)")
        values.append(comp.aa_population_total)
        colors.append("#2E86C1")

    if comp.gdacs_population_total > 0:
        # Use country-specific if available
        gdacs_val = comp.gdacs_population_country if comp.gdacs_population_country > 0 else comp.gdacs_population_total
        label = "GDACS"
        if comp.gdacs_population_country > 0 and comp.gdacs_population_country != comp.gdacs_population_total:
            label += "\n(country)"
        labels.append(label)
        values.append(gdacs_val)
        colors.append("#E74C3C")

    if comp.chd_population_total > 0:
        labels.append("OCHA CHD")
        values.append(comp.chd_population_total)
        colors.append("#27AE60")

    if len(values) < 2:
        return None  # Need at least 2 sources to compare

    fig, ax = plt.subplots(figsize=(7, 4))
    fig.patch.set_facecolor("white")

    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, values, color=colors, edgecolor="black", linewidth=0.5, width=0.5)

    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=10, fontweight="bold")
    ax.set_ylabel("Population Estimate", fontsize=10)
    ax.set_title("Population Exposure — Source Comparison", fontsize=12, fontweight="bold", pad=10)

    # Value labels on bars
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(values) * 0.02,
                f"{val:,}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    # Ratio annotation
    if comp.ratio is not None:
        ax.text(0.98, 0.95, f"Ratio (A&A/External): {comp.ratio:.2f}",
                transform=ax.transAxes, ha="right", va="top",
                fontsize=9, fontstyle="italic", color="#666666")

    ax.set_ylim(0, max(values) * 1.2)
    ax.grid(axis="y", linewidth=0.3, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"{int(x):,}"))

    fig.tight_layout()
    out = output_dir / "chart_source_comparison.png"
    fig.savefig(str(out), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def _chart_admin_exposure(report, output_dir: Path) -> Path | None:
    """Horizontal bar chart: top 10 admin units by population exposed."""
    import matplotlib.pyplot as plt
    import numpy as np

    priority = report.sections.priority_admin_units
    if not priority:
        return None

    # Top 10
    rows = priority[:10]
    names = [f"{r.admin_name}" for r in rows]
    pop_64 = [r.population_64kt for r in rows]
    pop_50 = [r.population_50kt for r in rows]
    pop_34 = [r.population_34kt for r in rows]

    if not any(p > 0 for p in pop_64 + pop_50 + pop_34):
        return None

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor("white")

    y_pos = np.arange(len(names))
    bar_height = 0.7

    # Stacked bars
    b1 = ax.barh(y_pos, pop_64, height=bar_height, color="#FF0000",
                 edgecolor="black", linewidth=0.3, label="≥64 kt (Hurricane)")
    b2 = ax.barh(y_pos, pop_50, height=bar_height, left=pop_64, color="#FF6600",
                 edgecolor="black", linewidth=0.3, label="≥50 kt (Storm)")
    left_50 = [a + b for a, b in zip(pop_64, pop_50)]
    b3 = ax.barh(y_pos, pop_34, height=bar_height, left=left_50, color="#FFC000",
                 edgecolor="black", linewidth=0.3, label="≥34 kt (Gale)")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(names, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("Population Exposed", fontsize=10)
    ax.set_title("Top Admin Units — Population Exposure by Wind Band",
                 fontsize=12, fontweight="bold", pad=10)

    # Total labels
    totals = [a + b + c for a, b, c in zip(pop_64, pop_50, pop_34)]
    max_total = max(totals) if totals else 1
    for i, total in enumerate(totals):
        if total > 0:
            ax.text(total + max_total * 0.02, i, f"{total:,}",
                    va="center", fontsize=8, fontweight="bold")

    ax.set_xlim(0, max_total * 1.2)
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    ax.grid(axis="x", linewidth=0.3, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"{int(x):,}"))

    fig.tight_layout()
    out = output_dir / "chart_admin_exposure.png"
    fig.savefig(str(out), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out
