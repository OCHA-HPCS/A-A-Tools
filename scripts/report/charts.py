"""Chart generation — matplotlib-based charts for embedding in DOCX/PDF reports.

Produces severity bar charts, stacked housing charts, pillar heatmaps,
and sector-specific visualisations as PNG images with OCHA styling.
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
    """Add value labels above or inside bars. Skip labels for zero/tiny values."""
    for bar in bars:
        val = bar.get_height()
        if val <= min_val:
            continue
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_y() + val + (ax.get_ylim()[1] * 0.01),
                fmt.format(val), ha="center", va="bottom",
                fontsize=fontsize, fontweight="bold")


def _add_stacked_labels(ax, x_positions, layers, fontsize=7, min_val=1):
    """Add value labels inside stacked bar segments. Skip tiny segments."""
    bottoms = np.zeros(len(x_positions))
    for layer_vals in layers:
        arr = np.array(layer_vals)
        for i, val in enumerate(arr):
            if val >= min_val:
                y_center = bottoms[i] + val / 2
                color = "white" if y_center > 2 else "black"
                ax.text(x_positions[i], y_center, f"{val:.0f}",
                        ha="center", va="center", fontsize=fontsize,
                        fontweight="bold", color=color)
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


def _to_bytes(fig):
    """Return PNG bytes for in-memory embedding."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


# ── Severity overview bar chart ──

def chart_severity_by_geography(chart_data, group_label, output_dir):
    """Horizontal bar chart of severity phase by geographic group.

    Args:
        chart_data: dict with 'labels' and 'regional_phase' lists.
        group_label: e.g. "Region", "Sub-group", "Island Type".
        output_dir: Path to save PNG.

    Returns: Path to saved PNG.
    """
    labels = chart_data["labels"]
    values = chart_data.get("regional_phase", chart_data.get("avg_severity", []))
    if not labels:
        return None

    fig, ax = plt.subplots(figsize=(8, max(3, len(labels) * 0.45)))
    colors = [_phase_color(min(max(v, 1), 5)) for v in values]

    y_pos = range(len(labels))
    bars = ax.barh(y_pos, values, color=colors, edgecolor="white", height=0.7)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Severity Phase")
    ax.set_title(f"Severity by {group_label}")
    ax.set_xlim(0, 5.5)
    ax.set_xticks([1, 2, 3, 4, 5])
    ax.invert_yaxis()

    # Value labels with phase name
    from .core import SEVERITY_SHORT
    for bar, val in zip(bars, values):
        label = SEVERITY_SHORT.get(val, "")
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                f"Phase {val} – {label}", va="center", fontsize=8, fontweight="bold")

    # Phase reference lines
    for ph in [2, 3, 4]:
        ax.axvline(x=ph, color="#CCCCCC", linestyle="--", linewidth=0.5, alpha=0.7)

    d = _ensure_dir(output_dir)
    slug = group_label.lower().replace(" ", "_").replace("/", "_")
    return _save(fig, d / f"severity_by_{slug}.png")


# ── Stacked housing damage bar chart ──

def chart_housing_stacked(chart_data, output_dir):
    """Stacked bar chart of housing damage categories.

    Args:
        chart_data: dict with 'labels', 'minor', 'major', 'destroyed'.
        output_dir: Path to save PNG.
    """
    labels = chart_data["labels"]
    if not labels:
        return None

    minor = np.array(chart_data["minor"])
    major = np.array(chart_data["major"])
    destroyed = np.array(chart_data["destroyed"])

    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.7), 5))
    x = np.arange(len(labels))
    w = 0.6

    b1 = ax.bar(x, minor, w, label="Minor damage", color="#FFB74D", edgecolor="white")
    b2 = ax.bar(x, major, w, bottom=minor, label="Major damage",
                color="#FF8A65", edgecolor="white")
    b3 = ax.bar(x, destroyed, w, bottom=minor + major, label="Destroyed",
                color="#E65100", edgecolor="white")

    # Data labels — value inside each segment + total on top
    for i in range(len(labels)):
        bot = 0
        for arr, bars in [(minor, b1), (major, b2), (destroyed, b3)]:
            val = arr[i]
            if val >= 3:
                y_mid = bot + val / 2
                text_color = "white" if bot + val / 2 > 5 else "black"
                ax.text(x[i], y_mid, f"{int(val)}",
                        ha="center", va="center", fontsize=7,
                        fontweight="bold", color=text_color)
            bot += val
        total = minor[i] + major[i] + destroyed[i]
        if total > 0:
            ax.text(x[i], total + max(minor + major + destroyed) * 0.01,
                    f"{int(total)}", ha="center", va="bottom",
                    fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Number of Houses")
    title = chart_data.get("title", "Housing Damage")
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=8)

    d = _ensure_dir(output_dir)
    suffix = chart_data.get("suffix", "")
    return _save(fig, d / f"housing_stacked{suffix}.png")
    return _save(fig, d / "housing_stacked.png")


# ── Housing damage pie chart ──

def chart_housing_pie(pie_data, output_dir):
    """Pie chart of overall housing damage distribution."""
    if not pie_data or sum(pie_data.values()) == 0:
        return None

    labels = list(pie_data.keys())
    sizes = list(pie_data.values())
    colors = ["#FFF9C4", "#FFB74D", "#FF8A65", "#E65100"]

    fig, ax = plt.subplots(figsize=(6, 5))
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct="%1.0f%%",
        startangle=90, pctdistance=0.75,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for t in autotexts:
        t.set_fontsize(9)
        t.set_fontweight("bold")
    ax.set_title("Overall Housing Damage Distribution")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "housing_pie.png")


# ── Displacement bar chart ──

def chart_displacement(chart_data, output_dir):
    """Stacked bar chart of displaced vs remaining population."""
    labels = chart_data.get("labels", [])
    if not labels:
        return None

    displaced = np.array(chart_data["displaced"])
    remaining = np.array(chart_data["remaining"])

    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.7), 5))
    x = np.arange(len(labels))
    w = 0.6

    ax.bar(x, remaining, w, label="Remaining", color="#D6EAF8", edgecolor="white")
    b_disp = ax.bar(x, displaced, w, bottom=remaining, label="Displaced",
                    color="#7030A0", edgecolor="white")

    # Data labels — displaced inside purple, total on top
    for i in range(len(labels)):
        if displaced[i] > 0:
            ax.text(x[i], remaining[i] + displaced[i] / 2,
                    f"{int(displaced[i]):,}", ha="center", va="center",
                    fontsize=7, fontweight="bold", color="white")
        total = remaining[i] + displaced[i]
        if total > 0:
            ax.text(x[i], total + max(remaining + displaced) * 0.01,
                    f"{int(total):,}", ha="center", va="bottom",
                    fontsize=6, fontweight="bold", color="grey")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Population")
    title = chart_data.get("title", "Displacement")
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=8)

    d = _ensure_dir(output_dir)
    suffix = chart_data.get("suffix", "")
    return _save(fig, d / f"displacement{suffix}.png")


# ── Pillar heatmap ──

def chart_pillar_heatmap(heatmap_data, output_dir):
    """Heatmap of pillar scores across municipalities.

    Args:
        heatmap_data: dict with municipalities, pillars, scores, phases.
    """
    munis = heatmap_data.get("municipalities", [])
    pillars = heatmap_data.get("pillars", [])
    scores = heatmap_data.get("scores", [])
    if not munis or not scores:
        return None

    data = np.array(scores)

    # Custom colormap: 1=green → 3=yellow → 5=dark red
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "severity", ["#FFF9C4", "#FFB74D", "#FF8A65", "#E65100"], N=256)

    fig, ax = plt.subplots(figsize=(max(6, len(pillars) * 1.2),
                                    max(5, len(munis) * 0.35)))
    im = ax.imshow(data, cmap=cmap, aspect="auto", vmin=1, vmax=5)

    ax.set_xticks(range(len(pillars)))
    ax.set_xticklabels(pillars, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(munis)))
    ax.set_yticklabels(munis, fontsize=7)
    ax.set_title("Pillar Severity Scores by Municipality")

    # Annotate cells
    for i in range(len(munis)):
        for j in range(len(pillars)):
            val = data[i, j]
            if val > 0:
                color = "white" if val >= 4 else "black"
                ax.text(j, i, f"{val:.0f}", ha="center", va="center",
                        fontsize=7, fontweight="bold", color=color)

    cbar = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.02)
    cbar.set_label("Severity Score (1–5)", fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "pillar_heatmap.png")


# ── Pillar radar/spider for a geographic group ──

def chart_pillar_comparison(chart_data, group_label, output_dir):
    """Grouped bar chart comparing pillar scores across geographic groups.

    Args:
        chart_data: dict with 'labels' and 'pillar_data' (pillar -> [values]).
    """
    labels = chart_data.get("labels", [])
    pillar_data = chart_data.get("pillar_data", {})
    if not labels or not pillar_data:
        return None

    pillars = list(pillar_data.keys())
    n_groups = len(labels)
    n_pillars = len(pillars)

    fig, ax = plt.subplots(figsize=(max(8, n_groups * 1.5), 5))
    x = np.arange(n_groups)
    width = 0.8 / n_pillars

    pillar_colors = ["#2F5496", "#ED7D31", "#009EDB", "#70AD47", "#C00000", "#7030A0"]

    for i, (pillar, values) in enumerate(pillar_data.items()):
        offset = (i - n_pillars / 2 + 0.5) * width
        bars = ax.bar(x + offset, values, width, label=pillar,
                      color=pillar_colors[i % len(pillar_colors)],
                      edgecolor="white")
        # Data labels on each pillar bar
        for bar in bars:
            val = bar.get_height()
            if val >= 1.0:
                ax.text(bar.get_x() + bar.get_width() / 2, val + 0.08,
                        f"{val:.1f}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Average Pillar Score (1–5)")
    ax.set_title(f"Pillar Comparison by {group_label}")
    ax.set_ylim(0, 5.5)
    ax.legend(loc="upper right", fontsize=7, ncol=2)

    d = _ensure_dir(output_dir)
    slug = group_label.lower().replace(" ", "_").replace("/", "_")
    return _save(fig, d / f"pillar_comparison_{slug}.png")


# ── Triangulation comparison chart ──

def chart_triangulation(tri_data, output_dir):
    """Grouped bar chart comparing IDA vs Copernicus vs WFP damage percentages."""
    if not tri_data:
        return None

    labels = [r["municipality"] for r in tri_data]
    ida_pct = [r["ida_pct"] for r in tri_data]
    cop_pct = [r["cop_pct"] for r in tri_data]
    wfp_pct = [r["wfp_pct"] for r in tri_data]

    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.7), 5))
    x = np.arange(len(labels))
    w = 0.25

    b1 = ax.bar(x - w, ida_pct, w, label="IDA (self-reported)", color="#2F5496")
    b2 = ax.bar(x, cop_pct, w, label="Copernicus EMS", color="#009EDB")
    b3 = ax.bar(x + w, wfp_pct, w, label="WFP/Vantor AI", color="#70AD47")

    # Data labels
    for bars in [b1, b2, b3]:
        for bar in bars:
            val = bar.get_height()
            if val > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, val + 0.5,
                        f"{val:.0f}%", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=7)
    ax.set_ylabel("% Damaged/Destroyed")
    ax.set_title("Data Triangulation: IDA vs Satellite Damage Assessment")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "triangulation.png")


# ── Severity distribution pie ──

def chart_severity_distribution(severity_rows, output_dir):
    """Horizontal bar chart of municipality count + population by severity phase.
    Always shows all 5 phases."""
    from collections import Counter
    phase_counts = Counter(r["severity_phase"] for r in severity_rows)
    if not severity_rows:
        return None

    # Always include all 5 phases
    phases = ALL_PHASES
    muni_counts = [phase_counts.get(p, 0) for p in phases]
    pop_counts = [
        sum(r["population_2024_est"] for r in severity_rows
            if r["severity_phase"] == p)
        for p in phases
    ]
    labels = [f"Phase {p}" for p in phases]
    colors = [_phase_color(p) for p in phases]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))

    # Left: Municipalities
    y = range(len(phases))
    bars1 = ax1.barh(y, muni_counts, color=colors, edgecolor="white", height=0.6)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.set_xlabel("Municipalities")
    ax1.set_title("Municipalities by Severity Phase")
    ax1.invert_yaxis()
    for bar, val in zip(bars1, muni_counts):
        ax1.text(bar.get_width() + 0.2, bar.get_y() + bar.get_height() / 2,
                 str(val), va="center", fontsize=9, fontweight="bold")

    # Right: Population
    bars2 = ax2.barh(y, pop_counts, color=colors, edgecolor="white", height=0.6)
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels)
    ax2.set_xlabel("Population (est. 2024)")
    ax2.set_title("Population by Severity Phase")
    ax2.invert_yaxis()
    for bar, val in zip(bars2, pop_counts):
        lbl = f"{val:,}" if val else "0"
        ax2.text(bar.get_width() + max(pop_counts) * 0.01,
                 bar.get_y() + bar.get_height() / 2,
                 lbl, va="center", fontsize=8, fontweight="bold")

    fig.tight_layout()
    d = _ensure_dir(output_dir)
    return _save(fig, d / "severity_distribution.png")


# ── Food security duration bar ──

def chart_food_duration(food_dist, output_dir):
    """Bar chart of food supply duration distribution."""
    if not food_dist:
        return None

    order = ["Less than a week", "One week", "Two weeks",
             "Three weeks", "Four weeks or longer"]
    labels = [k for k in order if k in food_dist]
    values = [food_dist[k] for k in labels]
    colors_map = {
        "Less than a week": "#E65100",
        "One week": "#FF8A65",
        "Two weeks": "#FFB74D",
        "Three weeks": "#FFE082",
        "Four weeks or longer": "#FFF9C4",
    }
    colors = [colors_map.get(k, "#CCCCCC") for k in labels]

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(range(len(labels)), values, color=colors, edgecolor="white")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
    ax.set_ylabel("Number of IDA Records")
    ax.set_title("Food Supply Duration")

    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                str(val), ha="center", fontsize=9, fontweight="bold")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "food_duration.png")


# ── Health casualties bar ──

def chart_health_casualties(chart_data, output_dir):
    """Stacked bar chart of casualties by municipality."""
    labels = chart_data.get("labels", [])
    if not labels:
        return None

    dead = chart_data["dead"]
    injured = chart_data["injured"]
    missing = chart_data["missing"]

    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.5), 5))
    x = range(len(labels))
    w = 0.6

    d_arr = np.array(dead)
    i_arr = np.array(injured)
    m_arr = np.array(missing)

    ax.bar(x, d_arr, w, label="Dead", color="#E65100", edgecolor="white")
    ax.bar(x, i_arr, w, bottom=d_arr, label="Injured",
           color="#FF8A65", edgecolor="white")
    ax.bar(x, m_arr, w, bottom=d_arr + i_arr, label="Missing",
           color="#FFB74D", edgecolor="white")

    # Data labels — total on top of each stacked bar
    totals = d_arr + i_arr + m_arr
    for i_idx, total in enumerate(totals):
        if total > 0:
            ax.text(x[i_idx], total + 0.1,
                    f"{int(total)}", ha="center", va="bottom",
                    fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=7)
    ax.set_ylabel("People")
    ax.set_title("Casualties by Municipality")
    ax.legend(fontsize=8)

    d_dir = _ensure_dir(output_dir)
    return _save(fig, d_dir / "health_casualties.png")


# ── WASH water safety chart ──

def chart_wash_water_safety(water_safety, output_dir):
    """Pie chart of water safety responses (Yes/No)."""
    if not water_safety or sum(water_safety.values()) == 0:
        return None

    labels = list(water_safety.keys())
    sizes = list(water_safety.values())
    color_map = {"Yes": "#A4C639", "No": "#E65100"}
    colors = [color_map.get(k, "#CCCCCC") for k in labels]

    fig, ax = plt.subplots(figsize=(5, 4))
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct="%1.0f%%",
        startangle=90, pctdistance=0.75,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for t in autotexts:
        t.set_fontsize(10)
        t.set_fontweight("bold")
    ax.set_title("Water Safety — Is Water Safe to Drink?")

    d = _ensure_dir(output_dir)
    return _save(fig, d / "wash_water_safety.png")


def chart_wash_sources(wash_data, output_dir):
    """Grouped bar chart of water source types by region."""
    labels = wash_data.get("labels", [])
    if not labels:
        return None

    source_types = wash_data.get("source_types", {})
    if not source_types:
        return None

    n_groups = len(labels)
    n_sources = len(source_types)
    fig, ax = plt.subplots(figsize=(max(8, n_groups * 1.2), 5))
    x = np.arange(n_groups)
    width = 0.8 / n_sources

    colors = ["#2F5496", "#009EDB", "#70AD47", "#ED7D31", "#7030A0", "#C00000"]
    for i, (stype, values) in enumerate(source_types.items()):
        offset = (i - n_sources / 2 + 0.5) * width
        bars = ax.bar(x + offset, values, width, label=stype,
                      color=colors[i % len(colors)], edgecolor="white")
        for bar in bars:
            val = bar.get_height()
            if val >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, val + 0.2,
                        f"{int(val)}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments Reporting Source")
    ax.set_title("Water Source Types by Region")
    ax.legend(loc="upper right", fontsize=7, ncol=2)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "wash_sources.png")


def chart_wash_damage(wash_data, output_dir):
    """Stacked bar chart of water infrastructure damage by type."""
    types = wash_data.get("types", [])
    if not types:
        return None

    labels = [t["label"] for t in types]
    ok = np.array([t["ok"] for t in types])
    minor = np.array([t["minor"] for t in types])
    major = np.array([t["major"] for t in types])
    destroyed = np.array([t["destroyed"] for t in types])

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.0), 5))
    x = np.arange(len(labels))
    w = 0.6

    ax.bar(x, ok, w, label="OK", color="#A4C639", edgecolor="white")
    ax.bar(x, minor, w, bottom=ok, label="Minor", color="#FFB74D", edgecolor="white")
    ax.bar(x, major, w, bottom=ok + minor, label="Major",
           color="#FF8A65", edgecolor="white")
    ax.bar(x, destroyed, w, bottom=ok + minor + major,
           label="Destroyed", color="#E65100", edgecolor="white")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Number of Sources")
    ax.set_title("Water Infrastructure Damage")
    ax.legend(loc="upper right", fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "wash_damage.png")


# ── Heatmap by region / sub-group ──

def chart_pillar_heatmap_grouped(heatmap_data, group_label, output_dir):
    """Heatmap of pillar scores grouped by region or sub-group.

    Args:
        heatmap_data: dict with 'groups', 'pillars', 'scores'.
        group_label: e.g. "Region", "Sub-group".
        output_dir: Path.
    """
    groups = heatmap_data.get("groups", [])
    pillars = heatmap_data.get("pillars", [])
    scores = heatmap_data.get("scores", [])
    if not groups or not scores:
        return None

    data = np.array(scores)

    cmap = mcolors.LinearSegmentedColormap.from_list(
        "severity", ["#FFF9C4", "#FFB74D", "#FF8A65", "#E65100"], N=256)

    fig, ax = plt.subplots(figsize=(max(6, len(pillars) * 1.2),
                                    max(3, len(groups) * 0.5)))
    im = ax.imshow(data, cmap=cmap, aspect="auto", vmin=1, vmax=5)

    ax.set_xticks(range(len(pillars)))
    ax.set_xticklabels(pillars, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels(groups, fontsize=8)
    ax.set_title(f"Pillar Severity Scores by {group_label}")

    for i in range(len(groups)):
        for j in range(len(pillars)):
            val = data[i, j]
            if val > 0:
                color = "white" if val >= 4 else "black"
                ax.text(j, i, f"{val:.1f}", ha="center", va="center",
                        fontsize=8, fontweight="bold", color=color)

    cbar = fig.colorbar(im, ax=ax, shrink=0.7, pad=0.02)
    cbar.set_label("Avg Severity Score (1–5)", fontsize=8)

    d = _ensure_dir(output_dir)
    slug = group_label.lower().replace(" ", "_").replace("/", "_")
    return _save(fig, d / f"pillar_heatmap_{slug}.png")


# ── Questionnaire section charts ──

def chart_q_access(q_data, output_dir):
    """Stacked bar chart of access modes by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    road = [r.get("access_road", 0) for r in region]
    boat = [r.get("access_boat", 0) for r in region]
    air = [r.get("access_air", 0) for r in region]
    foot = [r.get("access_foot", 0) for r in region]

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.0), 4))
    x = np.arange(len(labels))
    w = 0.18
    for offset, vals, lbl, clr in [
        (-1.5 * w, road, "Road", "#2F5496"),
        (-0.5 * w, boat, "Boat", "#009EDB"),
        (0.5 * w, air, "Air", "#70AD47"),
        (1.5 * w, foot, "Foot", "#ED7D31"),
    ]:
        bars = ax.bar(x + offset, vals, w, label=lbl, color=clr)
        for bar in bars:
            h = bar.get_height()
            if h >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                        f"{int(h)}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Means of Access by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_access.png")


def chart_q_comms(q_data, output_dir):
    """Grouped bar chart of communication modes by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    radio = [r.get("comm_radio", 0) for r in region]
    phone = [r.get("comm_phone", 0) for r in region]
    internet = [r.get("comm_internet", 0) for r in region]
    satellite = [r.get("comm_satellite", 0) for r in region]

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.0), 4))
    x = np.arange(len(labels))
    w = 0.18
    for offset, vals, lbl, clr in [
        (-1.5 * w, radio, "Radio", "#7030A0"),
        (-0.5 * w, phone, "Phone", "#2F5496"),
        (0.5 * w, internet, "Internet", "#009EDB"),
        (1.5 * w, satellite, "Satellite", "#70AD47"),
    ]:
        bars = ax.bar(x + offset, vals, w, label=lbl, color=clr)
        for bar in bars:
            h = bar.get_height()
            if h >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                        f"{int(h)}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Communication Modes by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_comms.png")


def chart_q_demographics(q_data, output_dir):
    """Population breakdown bar chart by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    female = [r.get("female", 0) for r in region]
    male = [r.get("male", 0) for r in region]

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.0), 4))
    x = np.arange(len(labels))
    w = 0.35
    bars_f = ax.bar(x - w / 2, female, w, label="Female", color="#C2185B")
    bars_m = ax.bar(x + w / 2, male, w, label="Male", color="#2F5496")

    for bar in bars_f:
        h = bar.get_height()
        if h >= 1:
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                    f"{int(h):,}", ha="center", va="bottom",
                    fontsize=6, fontweight="bold", color="#C2185B")
    for bar in bars_m:
        h = bar.get_height()
        if h >= 1:
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                    f"{int(h):,}", ha="center", va="bottom",
                    fontsize=6, fontweight="bold", color="#2F5496")

    for i, (f, m) in enumerate(zip(female, male)):
        ax.text(x[i], max(f, m) + max(max(female), max(male)) * 0.02,
                f"Total: {f + m:,}", ha="center", fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Population")
    ax.set_title("Assessed Population by Region (Sex Disaggregated)")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_demographics.png")


def chart_q_infrastructure(q_data, output_dir):
    """Grouped bar showing destroyed infrastructure by type and region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    types = {
        "Schools": [r.get("school_destroyed", 0) for r in region],
        "Health": [r.get("health_destroyed", 0) for r in region],
        "Power": [r.get("power_destroyed", 0) for r in region],
        "Govt": [r.get("govt_destroyed", 0) for r in region],
        "Church": [r.get("church_destroyed", 0) for r in region],
    }

    n = len(types)
    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.2), 4))
    x = np.arange(len(labels))
    width = 0.8 / n
    colors = ["#2F5496", "#C00000", "#ED7D31", "#70AD47", "#7030A0"]

    for i, (name, vals) in enumerate(types.items()):
        offset = (i - n / 2 + 0.5) * width
        bars = ax.bar(x + offset, vals, width, label=name,
                      color=colors[i], edgecolor="white")
        for bar in bars:
            h = bar.get_height()
            if h >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 0.1,
                        f"{int(h)}", ha="center", va="bottom",
                        fontsize=6, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Destroyed Count")
    ax.set_title("Destroyed Infrastructure by Region")
    ax.legend(fontsize=7, ncol=3)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_infrastructure.png")


def chart_q_shelter(q_data, output_dir):
    """Stacked bar of shelter types by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    schools = np.array([r.get("shelter_schools_n", 0) for r in region])
    churches = np.array([r.get("shelter_churches_n", 0) for r in region])
    other = np.array([r.get("shelter_other_n", 0) for r in region])

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 0.9), 4))
    x = np.arange(len(labels))
    w = 0.6
    ax.bar(x, schools, w, label="School Shelters", color="#2F5496", edgecolor="white")
    ax.bar(x, churches, w, bottom=schools, label="Church Shelters",
           color="#7030A0", edgecolor="white")
    ax.bar(x, other, w, bottom=schools + churches, label="Other",
           color="#ED7D31", edgecolor="white")

    # Data labels — total on top of each stacked bar
    totals = schools + churches + other
    for i_idx, total in enumerate(totals):
        if total >= 1:
            ax.text(x[i_idx], total + 0.15, f"{int(total)}",
                    ha="center", va="bottom",
                    fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Shelters")
    ax.set_title("Shelter Facilities by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_shelter.png")


def chart_q_agriculture(q_data, output_dir):
    """Heatmap of crop damage scores by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    crops = ["ag_banana", "ag_breadfruit", "ag_coconut",
             "ag_taro", "ag_cassava", "ag_livestock"]
    crop_labels = ["Banana", "Breadfruit", "Coconut",
                   "Taro/Yam", "Cassava", "Livestock"]

    data = np.array([[r.get(c, 0) for c in crops] for r in region])

    cmap = mcolors.LinearSegmentedColormap.from_list(
        "crop_dmg", ["#FFF9C4", "#FFB74D", "#FF8A65", "#E65100"], N=256)

    fig, ax = plt.subplots(figsize=(max(6, len(crop_labels) * 1.0),
                                    max(3, len(labels) * 0.5)))
    im = ax.imshow(data, cmap=cmap, aspect="auto", vmin=0, vmax=3)
    ax.set_xticks(range(len(crop_labels)))
    ax.set_xticklabels(crop_labels, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_title("Crop Damage Scores by Region (0=None, 3=Destroyed)")

    for i in range(len(labels)):
        for j in range(len(crop_labels)):
            val = data[i, j]
            color = "white" if val >= 2.5 else "black"
            ax.text(j, i, f"{val:.1f}", ha="center", va="center",
                    fontsize=8, fontweight="bold", color=color)

    cbar = fig.colorbar(im, ax=ax, shrink=0.7, pad=0.02)
    cbar.set_label("Damage Score", fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_agriculture.png")


def chart_q_education(q_data, output_dir):
    """Grouped bar of school access / safe to resume by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    no_access = [r.get("access_no", 0) for r in region]
    not_safe = [r.get("safe_no", 0) for r in region]

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 0.9), 4))
    x = np.arange(len(labels))
    w = 0.35
    for offset, vals, lbl, clr in [
        (-w / 2, no_access, "No School Access", "#E65100"),
        (w / 2, not_safe, "Not Safe to Resume", "#C00000"),
    ]:
        bars = ax.bar(x + offset, vals, w, label=lbl, color=clr)
        for bar in bars:
            h = bar.get_height()
            if h >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                        f"{int(h)}", ha="center", va="bottom",
                        fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Education Disruption by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_education.png")


def chart_q_health(q_data, output_dir):
    """Grouped bar of health access / medicines by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    no_health = [r.get("health_no", 0) for r in region]
    no_meds = [r.get("meds_not", 0) for r in region]
    limited_meds = [r.get("meds_limited", 0) for r in region]

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 0.9), 4))
    x = np.arange(len(labels))
    w = 0.25
    for offset, vals, lbl, clr in [
        (-w, no_health, "No Health Access", "#E65100"),
        (0, no_meds, "No Medicines", "#C00000"),
        (w, limited_meds, "Limited Medicines", "#FF8A65"),
    ]:
        bars = ax.bar(x + offset, vals, w, label=lbl, color=clr)
        for bar in bars:
            h = bar.get_height()
            if h >= 1:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 0.15,
                        f"{int(h)}", ha="center", va="bottom",
                        fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Health Access & Medicines by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_health.png")


def chart_q_security(q_data, output_dir):
    """Stacked bar of security concern levels by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    major = np.array([r.get("major_issues", 0) + r.get("not_secure", 0)
                      for r in region])
    few = np.array([r.get("few_issues", 0) for r in region])
    none_val = np.array([r.get("secure", 0) for r in region])

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 0.9), 4))
    x = np.arange(len(labels))
    w = 0.6
    ax.bar(x, none_val, w, label="None", color="#A4C639", edgecolor="white")
    ax.bar(x, few, w, bottom=none_val, label="Few Issues",
           color="#FFB74D", edgecolor="white")
    ax.bar(x, major, w, bottom=none_val + few, label="Major Issues",
           color="#E65100", edgecolor="white")

    # Data labels — total on top of each stacked bar
    totals = none_val + few + major
    for i_idx, total in enumerate(totals):
        if total >= 1:
            ax.text(x[i_idx], total + 0.15, f"{int(total)}",
                    ha="center", va="bottom",
                    fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Security Concerns by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_security.png")


def chart_q_coping(q_data, output_dir):
    """Stacked bar of coping levels by region."""
    region = q_data.get("levels", {}).get("region", [])
    if not region:
        return None

    labels = [r["name"] for r in region]
    strong = np.array([r.get("strong", 0) for r in region])
    moderate = np.array([r.get("moderate", 0) for r in region])
    weak = np.array([r.get("weak", 0) for r in region])

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 0.9), 4))
    x = np.arange(len(labels))
    w = 0.6
    ax.bar(x, strong, w, label="Strong", color="#A4C639", edgecolor="white")
    ax.bar(x, moderate, w, bottom=strong, label="Moderate",
           color="#FFB74D", edgecolor="white")
    ax.bar(x, weak, w, bottom=strong + moderate, label="Weak",
           color="#E65100", edgecolor="white")

    # Data labels — total on top of each stacked bar
    totals = strong + moderate + weak
    for i_idx, total in enumerate(totals):
        if total >= 1:
            ax.text(x[i_idx], total + 0.15, f"{int(total)}",
                    ha="center", va="bottom",
                    fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Assessments")
    ax.set_title("Coping Capacity by Region")
    ax.legend(fontsize=8)

    d = _ensure_dir(output_dir)
    return _save(fig, d / "q_coping.png")
