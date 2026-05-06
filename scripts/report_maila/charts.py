"""Chart generation — matplotlib-based charts for Maila report.

Produces severity bar charts, stacked housing charts, pillar heatmaps,
and sector-specific visualisations as PNG images with OCHA styling.

Adapted from report/charts.py for SLB context (ward-based, 6 SLB pillars).
"""

import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

from .core import (
    SEVERITY_COLORS, SEVERITY_LABELS, ALL_PHASES, PILLAR_NAMES,
    OCHA_BLUE_HEX, FONT_PRIMARY, FONT_FALLBACK,
)

# ── Matplotlib global styling ──

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": [FONT_PRIMARY, FONT_FALLBACK, "DejaVu Sans"],
    "font.size": 9,
    "axes.titlesize": 11,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "figure.dpi": 150,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

CHART_DIR_NAME = "report_charts"


def _add_bar_labels(ax, bars, fmt="{:.0f}", fontsize=7, min_val=0):
    for bar in bars:
        val = bar.get_height()
        if val <= min_val:
            continue
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_y() + val + (ax.get_ylim()[1] * 0.01),
                fmt.format(val), ha="center", va="bottom",
                fontsize=fontsize, fontweight="bold", color="black")


def _add_stacked_labels(ax, x_positions, layers, fontsize=7, min_val=1):
    bottoms = np.zeros(len(x_positions))
    for layer_vals in layers:
        arr = np.array(layer_vals)
        for i, val in enumerate(arr):
            if val >= min_val:
                y_center = bottoms[i] + val / 2
                ax.text(x_positions[i], y_center, f"{val:.0f}",
                        ha="center", va="center", fontsize=fontsize,
                        fontweight="bold", color="black")
        bottoms += arr


def _ensure_dir(base_path):
    d = base_path / CHART_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _phase_color(phase):
    return SEVERITY_COLORS.get(phase, "#CCCCCC")


def _save(fig, path):
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


# ── Severity overview bar chart ──

def chart_severity_by_geography(chart_data, group_label, output_dir):
    """Horizontal bar chart of severity phase by geographic group."""
    if not chart_data or not chart_data.get("labels"):
        return None

    labels = chart_data["labels"]
    phases = chart_data["regional_phase"]
    pops = chart_data.get("population", [0] * len(labels))

    fig, ax = plt.subplots(figsize=(8, max(3, len(labels) * 0.6)))

    colors = [_phase_color(p) for p in phases]
    y_pos = range(len(labels))
    bars = ax.barh(y_pos, phases, color=colors, edgecolor="white", height=0.6)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Severity Phase")
    ax.set_title(f"Severity Phase by {group_label}")
    ax.set_xlim(0, 5.5)
    ax.invert_yaxis()

    for i, (bar, phase, pop) in enumerate(zip(bars, phases, pops)):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                f"Ph{phase} (pop {pop:,})",
                va="center", fontsize=7, fontweight="bold")

    d = _ensure_dir(output_dir)
    slug = group_label.lower().replace(" ", "_")
    return _save(fig, d / f"severity_by_{slug}.png")


def chart_severity_distribution(severity_rows, output_dir):
    """Bar chart of ward count by severity phase (always shows all 5 phases)."""
    if not severity_rows:
        return None

    from collections import Counter
    counts = Counter(r["severity_phase"] for r in severity_rows)

    fig, ax = plt.subplots(figsize=(6, 4))
    phases = ALL_PHASES[::-1]  # 1..5
    vals = [counts.get(p, 0) for p in phases]
    colors = [_phase_color(p) for p in phases]

    bars = ax.bar(range(len(phases)), vals, color=colors, edgecolor="white")
    ax.set_xticks(range(len(phases)))
    ax.set_xticklabels([f"Phase {p}" for p in phases])
    ax.set_ylabel("Number of Wards")
    ax.set_title("Severity Phase Distribution")

    _add_bar_labels(ax, bars)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "severity_distribution.png")


def chart_pillar_comparison(chart_data, group_label, output_dir):
    """Grouped bar chart comparing pillar scores across geographic groups."""
    if not chart_data or not chart_data.get("labels"):
        return None

    labels = chart_data["labels"]
    pillar_data = chart_data.get("pillar_data", {})

    if not pillar_data:
        return None

    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 2), 5))
    x = np.arange(len(labels))
    n_pillars = len(PILLAR_NAMES)
    width = 0.8 / n_pillars

    pillar_colors = ["#E53935", "#FB8C00", "#FDD835", "#43A047", "#1E88E5", "#8E24AA"]

    for i, pillar in enumerate(PILLAR_NAMES):
        vals = pillar_data.get(pillar, [0] * len(labels))
        offset = (i - n_pillars / 2 + 0.5) * width
        bars = ax.bar(x + offset, vals, width, label=pillar, color=pillar_colors[i % len(pillar_colors)])
        # Data labels on each bar
        for bar in bars:
            val = bar.get_height()
            if val > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, val + 0.05,
                        f"{val:.1f}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("Average Pillar Score (1-5)")
    ax.set_title(f"Pillar Comparison by {group_label}")
    ax.set_ylim(0, 5.5)
    ax.legend(loc="upper right", fontsize=7)

    d = _ensure_dir(output_dir)
    slug = group_label.lower().replace(" ", "_")
    return _save(fig, d / f"pillar_comparison_{slug}.png")


def chart_housing_stacked(chart_data, output_dir):
    """Stacked bar chart of housing damage by geographic group."""
    if not chart_data or not chart_data.get("labels"):
        return None

    labels = chart_data["labels"]
    title = chart_data.get("title", "Housing Damage")
    suffix = chart_data.get("suffix", "")

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 1.5), 5))
    x = np.arange(len(labels))

    # SLB uses 4-tier damage
    minor = chart_data.get("minor", [0] * len(labels))
    moderate = chart_data.get("moderate", [0] * len(labels))
    significant = chart_data.get("significant", [0] * len(labels))
    destroyed = chart_data.get("destroyed", [0] * len(labels))

    ax.bar(x, minor, label="Minor", color="#FFF9C4", edgecolor="white")
    ax.bar(x, moderate, bottom=np.array(minor), label="Moderate", color="#FFE082", edgecolor="white")
    ax.bar(x, significant, bottom=np.array(minor) + np.array(moderate),
           label="Significant", color="#FFB74D", edgecolor="white")
    ax.bar(x, destroyed, bottom=np.array(minor) + np.array(moderate) + np.array(significant),
           label="Destroyed", color="#E65100", edgecolor="white")

    _add_stacked_labels(ax, x, [minor, moderate, significant, destroyed])

    # Add total labels on top of each stacked bar
    totals = np.array(minor) + np.array(moderate) + np.array(significant) + np.array(destroyed)
    for i, total in enumerate(totals):
        if total > 0:
            ax.text(x[i], total + max(totals) * 0.02, f"{int(total)}",
                    ha="center", va="bottom", fontsize=8, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("Number of Houses")
    ax.set_title(title)
    ax.set_ylim(0, max(totals) * 1.15 if len(totals) and max(totals) > 0 else 10)
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), fontsize=8,
              borderaxespad=0, framealpha=0.9)

    d = _ensure_dir(output_dir)
    return _save(fig, d / f"housing_stacked{suffix}.png")


def chart_housing_pie(pie_data, output_dir):
    """Pie chart of overall housing damage distribution."""
    if not pie_data or sum(pie_data.values()) == 0:
        return None

    fig, ax = plt.subplots(figsize=(6, 6))
    labels = [k for k, v in pie_data.items() if v > 0]
    values = [v for v in pie_data.values() if v > 0]
    colors = ["#C6E0B4", "#FFF9C4", "#FFE082", "#FFB74D", "#E65100"][:len(labels)]

    wedges, texts, autotexts = ax.pie(
        values, labels=labels, autopct="%1.0f%%", colors=colors,
        startangle=90, pctdistance=0.85)
    for t in autotexts:
        t.set_fontsize(8)
        t.set_fontweight("bold")
    ax.set_title("Housing Damage Distribution")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "housing_pie.png")


def chart_health_casualties(chart_data, output_dir):
    """Grouped bar chart of casualties (dead, injured, missing) by ward/group."""
    if not chart_data or not chart_data.get("labels"):
        return None

    labels = chart_data["labels"]
    dead = chart_data.get("dead", [0] * len(labels))
    injured = chart_data.get("injured", [0] * len(labels))
    missing = chart_data.get("missing", [0] * len(labels))

    if sum(dead) + sum(injured) + sum(missing) == 0:
        return None

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 1.5), 5))
    x = np.arange(len(labels))
    w = 0.25

    bars_d = ax.bar(x - w, dead, w, label="Dead", color="#E53935")
    bars_i = ax.bar(x, injured, w, label="Injured", color="#FB8C00")
    bars_m = ax.bar(x + w, missing, w, label="Missing", color="#8E24AA")

    _add_bar_labels(ax, bars_d, fontsize=7)
    _add_bar_labels(ax, bars_i, fontsize=7)
    _add_bar_labels(ax, bars_m, fontsize=7)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("Count")
    ax.set_title("Human Impact -- Casualties by Area")
    ax.legend()

    d = _ensure_dir(output_dir)
    return _save(fig, d / "health_casualties.png")


def chart_pillar_heatmap(heatmap_data, output_dir):
    """Heatmap of pillar scores across wards."""
    if not heatmap_data or not heatmap_data.get("wards"):
        return None

    wards = heatmap_data["wards"]
    pillars = heatmap_data["pillars"]
    matrix = np.array(heatmap_data["matrix"])

    fig, ax = plt.subplots(figsize=(max(8, len(pillars) * 1.5),
                                     max(4, len(wards) * 0.4)))

    cmap = mcolors.LinearSegmentedColormap.from_list(
        "severity", ["#C6E0B4", "#FFF9C4", "#FFE082", "#FFB74D", "#E65100"])
    im = ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=1, vmax=5)

    ax.set_xticks(range(len(pillars)))
    ax.set_xticklabels(pillars, rotation=45, ha="right")
    ax.set_yticks(range(len(wards)))
    ax.set_yticklabels(wards, fontsize=7)
    ax.set_title("Pillar Severity Heatmap")

    # Add value labels
    for i in range(len(wards)):
        for j in range(len(pillars)):
            val = matrix[i, j]
            if val > 0:
                color = "white" if val >= 4 else "black"
                ax.text(j, i, f"{val:.0f}", ha="center", va="center",
                        fontsize=7, fontweight="bold", color=color)

    fig.colorbar(im, ax=ax, label="Severity Score", shrink=0.8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "pillar_heatmap.png")


def chart_food_garden_damage(damage_dist, output_dir):
    """Bar chart of food garden damage distribution."""
    if not damage_dist or sum(damage_dist.values()) == 0:
        return None

    fig, ax = plt.subplots(figsize=(6, 4))
    order = ["No Damage", "Minor Damage", "Significant Damage", "Completely"]
    labels = [k for k in order if k in damage_dist]
    values = [damage_dist[k] for k in labels]
    colors = ["#C6E0B4", "#FFE082", "#FFB74D", "#E65100"][:len(labels)]

    bars = ax.bar(range(len(labels)), values, color=colors, edgecolor="white")
    _add_bar_labels(ax, bars)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right")
    ax.set_ylabel("Number of Communities")
    ax.set_title("Food Garden Damage Distribution")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "food_garden_damage.png")


def chart_infrastructure(chart_data, output_dir):
    """Horizontal bar chart of infrastructure condition by ward."""
    if not chart_data or not chart_data.get("labels"):
        return None

    labels = chart_data["labels"]
    destroyed = chart_data.get("destroyed", [0] * len(labels))
    total = chart_data.get("total", [0] * len(labels))

    if sum(total) == 0:
        return None

    fig, ax = plt.subplots(figsize=(8, max(3, len(labels) * 0.5)))
    y = range(len(labels))

    bars_t = ax.barh(y, total, color="#D6EAF8", edgecolor="white", label="Total checked")
    bars_d = ax.barh(y, destroyed, color="#E65100", edgecolor="white", label="Destroyed/inaccessible")

    # Data labels
    for bar in bars_t:
        val = bar.get_width()
        if val > 0:
            ax.text(val + 0.2, bar.get_y() + bar.get_height() / 2,
                    f"{val:.0f}", va="center", fontsize=7)
    for bar in bars_d:
        val = bar.get_width()
        if val > 0:
            ax.text(val + 0.2, bar.get_y() + bar.get_height() / 2,
                    f"{val:.0f}", va="center", fontsize=7, color="#E65100",
                    fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Infrastructure Items")
    ax.set_title("Infrastructure Condition by Ward")
    ax.legend(loc="lower right")
    ax.invert_yaxis()

    d = _ensure_dir(output_dir)
    return _save(fig, d / "infrastructure.png")


# ── Population assessed by ward ──

def chart_population_by_ward(severity_rows, output_dir):
    """Horizontal bar chart of population assessed by ward, coloured by phase."""
    if not severity_rows:
        return None

    sorted_rows = sorted(severity_rows, key=lambda x: x["population_assessed"])
    labels = [r["ward"] for r in sorted_rows]
    pops = [r["population_assessed"] for r in sorted_rows]
    phases = [r["severity_phase"] for r in sorted_rows]
    colors = [_phase_color(p) for p in phases]

    fig, ax = plt.subplots(figsize=(8, max(4, len(labels) * 0.4)))
    bars = ax.barh(range(len(labels)), pops, color=colors, edgecolor="white",
                   height=0.7)

    for bar, pop in zip(bars, pops):
        if pop > 0:
            ax.text(bar.get_width() + max(pops) * 0.01,
                    bar.get_y() + bar.get_height() / 2,
                    f"{pop:,}", va="center", fontsize=7)

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Population Assessed")
    ax.set_title("Population Assessed by Ward")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "population_by_ward.png")


# ── Records by collection date ──

def chart_records_timeline(recs, output_dir):
    """Line chart of cumulative records over collection dates."""
    from collections import Counter
    from datetime import datetime

    dates = []
    for r in recs:
        ds = r.get("date_assessment") or r.get("submission_date", "")
        if ds:
            try:
                dt = datetime.strptime(ds[:10], "%Y-%m-%d")
                dates.append(dt)
            except (ValueError, TypeError):
                pass

    if len(dates) < 2:
        return None

    date_counts = Counter(d.strftime("%Y-%m-%d") for d in dates)
    sorted_dates = sorted(date_counts.keys())
    daily = [date_counts[d] for d in sorted_dates]
    cumulative = []
    total = 0
    for v in daily:
        total += v
        cumulative.append(total)

    fig, ax1 = plt.subplots(figsize=(10, 4))
    x_labels = [d[5:] for d in sorted_dates]  # MM-DD format

    ax1.bar(range(len(x_labels)), daily, color="#D6EAF8", edgecolor="white",
            label="Daily records", alpha=0.7)
    ax1.set_ylabel("Daily Records", color="#2196F3")
    ax1.tick_params(axis="y", labelcolor="#2196F3")

    ax2 = ax1.twinx()
    ax2.plot(range(len(x_labels)), cumulative, color="#E65100",
             linewidth=2, marker="o", markersize=3, label="Cumulative")
    ax2.set_ylabel("Cumulative Records", color="#E65100")
    ax2.tick_params(axis="y", labelcolor="#E65100")

    # Data labels on cumulative line (last point)
    ax2.text(len(x_labels) - 1, cumulative[-1],
             f"  {cumulative[-1]}", fontsize=8, fontweight="bold",
             color="#E65100", va="center")

    ax1.set_xticks(range(len(x_labels)))
    ax1.set_xticklabels(x_labels, rotation=45, ha="right", fontsize=7)
    ax1.set_title("Data Collection Timeline")
    ax1.set_xlabel("Date")

    fig.tight_layout()
    d = _ensure_dir(output_dir)
    return _save(fig, d / "records_timeline.png")


# ── Ward coverage (records per ward) ──

def chart_records_by_ward(severity_rows, output_dir):
    """Horizontal bar of IDA records per ward."""
    if not severity_rows:
        return None

    sorted_rows = sorted(severity_rows, key=lambda x: x.get("n_records", 0))
    labels = [r["ward"] for r in sorted_rows]
    counts = [r.get("n_records", 0) for r in sorted_rows]
    phases = [r["severity_phase"] for r in sorted_rows]
    colors = [_phase_color(p) for p in phases]

    fig, ax = plt.subplots(figsize=(8, max(4, len(labels) * 0.4)))
    bars = ax.barh(range(len(labels)), counts, color=colors,
                   edgecolor="white", height=0.7)

    for bar, cnt in zip(bars, counts):
        if cnt > 0:
            ax.text(bar.get_width() + max(counts) * 0.01,
                    bar.get_y() + bar.get_height() / 2,
                    str(cnt), va="center", fontsize=7)

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Number of IDA Records")
    ax.set_title("Assessment Records by Ward")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "records_by_ward.png")
