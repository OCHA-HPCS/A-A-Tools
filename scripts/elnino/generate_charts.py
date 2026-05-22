"""Generate charts for El Niño OCHA ROAP analysis.

Produces:
- ENSO ONI timeline (historical with El Niño/La Niña shading)
- Risk matrix scatter (composite score vs population)
- Sector impact bar chart (fact count by sector across countries)
- Component breakdown (stacked bar of scoring components)

Usage:
    python scripts/elnino/generate_charts.py                  # All charts
    python scripts/elnino/generate_charts.py --enso           # ENSO timeline only
    python scripts/elnino/generate_charts.py --risk-matrix    # Risk matrix only
    python scripts/elnino/generate_charts.py --sectors        # Sector chart only
    python scripts/elnino/generate_charts.py --components     # Component breakdown

Outputs:
    output/elnino/asia-pacific/charts/enso_timeline.png
    output/elnino/asia-pacific/charts/risk_matrix.png
    output/elnino/asia-pacific/charts/sector_impacts.png
    output/elnino/asia-pacific/charts/score_components.png
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import OUTPUT_DIR

ENSO_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "enso_analysis.json"
SCORES_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "country_scores.json"
FACTS_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "fact_store.json"
CHARTS_DIR = OUTPUT_DIR / "asia-pacific" / "charts"

# OCHA brand colors
OCHA_BLUE = "#009EDB"
ELNINO_RED = "#e74c3c"
LANINA_BLUE = "#3498db"
NEUTRAL_GREY = "#95a5a6"

# Sector colors for charts
SECTOR_COLORS = {
    "food_security": "#e74c3c",
    "agriculture": "#27ae60",
    "wash": "#3498db",
    "health": "#9b59b6",
    "displacement": "#f39c12",
    "shelter": "#e67e22",
    "economy": "#1abc9c",
    "general": "#95a5a6",
}


def _lazy_imports():
    """Lazy import matplotlib."""
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    import numpy as np

    return plt, mpatches, np


def load_enso_data() -> dict:
    """Load ENSO analysis data."""
    if not ENSO_PATH.exists():
        raise FileNotFoundError(
            f"ENSO analysis not found at {ENSO_PATH}.\n"
            "Run: python scripts/elnino/analyze_enso.py"
        )
    with open(ENSO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_scores() -> dict:
    """Load country scores."""
    if not SCORES_PATH.exists():
        raise FileNotFoundError(
            f"Country scores not found at {SCORES_PATH}.\n"
            "Run: python scripts/elnino/score_countries.py"
        )
    with open(SCORES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_fact_store() -> dict:
    """Load fact store."""
    if not FACTS_PATH.exists():
        raise FileNotFoundError(
            f"Fact store not found at {FACTS_PATH}.\n"
            "Run: python scripts/elnino/extract_content.py"
        )
    with open(FACTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_enso_timeline(enso_data: dict | None = None, output_path: Path | None = None) -> Path:
    """Generate ENSO ONI timeline chart with El Niño/La Niña shading.

    Returns path to the generated PNG.
    """
    plt, mpatches, np = _lazy_imports()

    if enso_data is None:
        enso_data = load_enso_data()

    timeline = enso_data["timeline"]
    current = enso_data["current_state"]

    # Extract data
    labels = [entry["label"] for entry in timeline]
    anomalies = [entry["anomaly"] for entry in timeline]
    x = np.arange(len(anomalies))

    # Create figure
    fig, ax = plt.subplots(figsize=(14, 5))

    # Fill El Niño (red) and La Niña (blue) regions
    ax.fill_between(
        x, anomalies, 0.5,
        where=[a >= 0.5 for a in anomalies],
        alpha=0.3, color=ELNINO_RED, label="El Niño (≥ +0.5°C)",
    )
    ax.fill_between(
        x, anomalies, -0.5,
        where=[a <= -0.5 for a in anomalies],
        alpha=0.3, color=LANINA_BLUE, label="La Niña (≤ -0.5°C)",
    )

    # Plot ONI line
    ax.plot(x, anomalies, color="black", linewidth=1.2, zorder=3)
    ax.scatter(x[-1], anomalies[-1], color=OCHA_BLUE, s=60, zorder=4)

    # Threshold lines
    ax.axhline(y=0.5, color=ELNINO_RED, linestyle="--", linewidth=0.7, alpha=0.7)
    ax.axhline(y=-0.5, color=LANINA_BLUE, linestyle="--", linewidth=0.7, alpha=0.7)
    ax.axhline(y=0, color="grey", linestyle="-", linewidth=0.5, alpha=0.5)

    # Labels — show every 6th for readability
    tick_positions = x[::6]
    tick_labels = [labels[i] for i in tick_positions]
    ax.set_xticks(tick_positions)
    ax.set_xticklabels(tick_labels, rotation=45, ha="right", fontsize=7)

    # Current state annotation
    state_text = f"Current: {current['state'].title()} (ONI = {current['current_oni']:+.2f}°C)"
    ax.annotate(
        state_text,
        xy=(x[-1], anomalies[-1]),
        xytext=(x[-1] - 8, anomalies[-1] + 0.5),
        fontsize=8,
        fontweight="bold",
        color=OCHA_BLUE,
        arrowprops=dict(arrowstyle="->", color=OCHA_BLUE, lw=1.2),
    )

    # Styling
    ax.set_title(
        "ENSO ONI Timeline — Niño 3.4 SST Anomaly",
        fontsize=13, fontweight="bold", color=OCHA_BLUE, pad=12,
    )
    ax.set_ylabel("ONI Anomaly (°C)", fontsize=9)
    ax.set_xlabel("Season", fontsize=9)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)
    ax.grid(True, alpha=0.2, axis="y")
    ax.set_ylim(min(anomalies) - 0.5, max(anomalies) + 0.8)

    fig.text(
        0.5, 0.01,
        "Source: NOAA/CPC ONI dataset | Generated by A-A-Tools",
        ha="center", fontsize=7, style="italic", color="grey",
    )

    plt.tight_layout(rect=[0, 0.03, 1, 1])

    if output_path is None:
        output_path = CHARTS_DIR / "enso_timeline.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_risk_matrix(scores_data: dict | None = None, output_path: Path | None = None) -> Path:
    """Generate risk matrix scatter: composite score vs log(population).

    Returns path to the generated PNG.
    """
    plt, mpatches, np = _lazy_imports()

    if scores_data is None:
        scores_data = load_scores()

    scores = scores_data["scores"]

    # Extract data
    iso3s = []
    populations = []
    composite_scores = []
    priorities = []

    for iso3, info in scores.items():
        pop = info.get("population", 0)
        if pop <= 0:
            continue
        iso3s.append(iso3)
        populations.append(pop)
        composite_scores.append(info["composite_score"])
        priorities.append(info.get("priority", "low"))

    populations = np.array(populations)
    composite_scores = np.array(composite_scores)

    # Color by priority
    priority_colors = {
        "very_high": "#e74c3c",
        "high": "#e67e22",
        "moderate": "#f1c40f",
        "low": "#2ecc71",
        "very_low": "#95a5a6",
    }
    colors = [priority_colors.get(p, "#95a5a6") for p in priorities]

    # Bubble size proportional to population
    sizes = np.sqrt(populations / 1e6) * 10  # Scale for visibility
    sizes = np.clip(sizes, 30, 500)

    # Create figure
    fig, ax = plt.subplots(figsize=(12, 8))

    ax.scatter(
        populations / 1e6, composite_scores,
        s=sizes, c=colors, alpha=0.7, edgecolors="white", linewidth=0.5,
    )

    # Label points
    for i, iso3 in enumerate(iso3s):
        ax.annotate(
            iso3, (populations[i] / 1e6, composite_scores[i]),
            fontsize=6, ha="center", va="bottom",
            xytext=(0, 4), textcoords="offset points",
        )

    # Risk threshold lines
    ax.axhline(y=6.0, color=ELNINO_RED, linestyle="--", linewidth=0.7, alpha=0.5, label="Very High threshold")
    ax.axhline(y=4.0, color="#e67e22", linestyle="--", linewidth=0.7, alpha=0.5, label="High threshold")

    ax.set_xscale("log")
    ax.set_title(
        "El Niño Risk Matrix — Score vs Population",
        fontsize=13, fontweight="bold", color=OCHA_BLUE, pad=12,
    )
    ax.set_xlabel("Population (millions, log scale)", fontsize=9)
    ax.set_ylabel("Composite Risk Score (0-10)", fontsize=9)
    ax.set_ylim(0, 10)
    ax.grid(True, alpha=0.2)

    # Legend
    legend_patches = [
        mpatches.Patch(color=c, label=k.replace("_", " ").title())
        for k, c in priority_colors.items()
    ]
    ax.legend(handles=legend_patches, loc="lower right", fontsize=8, title="Priority Level")

    fig.text(
        0.5, 0.01,
        "Bubble size ∝ population | Source: INFORM, NOAA, World Bank | Generated by A-A-Tools",
        ha="center", fontsize=7, style="italic", color="grey",
    )

    plt.tight_layout(rect=[0, 0.03, 1, 1])

    if output_path is None:
        output_path = CHARTS_DIR / "risk_matrix.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_sector_chart(fact_store: dict | None = None, output_path: Path | None = None) -> Path:
    """Generate sector impact bar chart — fact count by sector across top countries.

    Returns path to the generated PNG.
    """
    plt, mpatches, np = _lazy_imports()

    if fact_store is None:
        fact_store = load_fact_store()

    # Count facts by sector × country
    sector_counts = {}
    facts = fact_store.get("facts", [])
    for fact in facts:
        sector = fact.get("sector", "general")
        country = fact.get("country", "unknown")
        if sector not in sector_counts:
            sector_counts[sector] = {}
        sector_counts[sector][country] = sector_counts[sector].get(country, 0) + 1

    if not sector_counts:
        # No facts — create empty chart
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.text(0.5, 0.5, "No facts available", ha="center", va="center", fontsize=14)
        if output_path is None:
            output_path = CHARTS_DIR / "sector_impacts.png"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=120, facecolor="white")
        plt.close(fig)
        return output_path

    # Sort sectors by total count
    sector_totals = {s: sum(c.values()) for s, c in sector_counts.items()}
    sorted_sectors = sorted(sector_totals, key=sector_totals.get, reverse=True)[:8]

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(sorted_sectors))
    totals = [sector_totals[s] for s in sorted_sectors]
    colors = [SECTOR_COLORS.get(s, "#95a5a6") for s in sorted_sectors]

    bars = ax.bar(x, totals, color=colors, edgecolor="white", linewidth=0.5)

    # Value labels on bars
    for bar, val in zip(bars, totals):
        ax.text(
            bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
            str(val), ha="center", va="bottom", fontsize=9, fontweight="bold",
        )

    # X labels
    display_labels = [s.replace("_", " ").title() for s in sorted_sectors]
    ax.set_xticks(x)
    ax.set_xticklabels(display_labels, rotation=30, ha="right", fontsize=9)

    ax.set_title(
        "El Niño Impact by Sector — Extracted Facts",
        fontsize=13, fontweight="bold", color=OCHA_BLUE, pad=12,
    )
    ax.set_ylabel("Number of Facts", fontsize=9)
    ax.grid(True, alpha=0.2, axis="y")
    ax.set_axisbelow(True)

    # Number of countries coverage
    n_countries = len(set(c for counts in sector_counts.values() for c in counts))
    ax.set_xlabel(f"Covering {n_countries} countries | {len(facts)} total facts", fontsize=8, color="grey")

    plt.tight_layout()

    if output_path is None:
        output_path = CHARTS_DIR / "sector_impacts.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_score_components(scores_data: dict | None = None, output_path: Path | None = None) -> Path:
    """Generate stacked horizontal bar chart of score components for top countries.

    Returns path to the generated PNG.
    """
    plt, mpatches, np = _lazy_imports()

    if scores_data is None:
        scores_data = load_scores()

    ranked = scores_data.get("ranked", [])
    if not ranked:
        ranked = sorted(
            scores_data["scores"].values(),
            key=lambda x: x["composite_score"],
            reverse=True,
        )

    # Top 15 countries
    top = ranked[:15]
    top.reverse()  # Bottom to top for horizontal bar

    names = [f"{c['iso3']} - {c['name']}" for c in top]
    inform = [c["components"]["inform_risk"] * 0.30 for c in top]
    exposure = [c["components"]["elnino_exposure"] * 0.35 for c in top]
    ag_dep = [c["components"]["agricultural_dependence"] * 0.20 for c in top]
    historical = [c["components"]["historical_impact"] * 0.15 for c in top]

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 8))
    y = np.arange(len(names))

    ax.barh(y, inform, color="#3498db", label="INFORM Risk (×0.30)")
    ax.barh(y, exposure, left=inform, color="#e74c3c", label="El Niño Exposure (×0.35)")
    left2 = np.array(inform) + np.array(exposure)
    ax.barh(y, ag_dep, left=left2, color="#27ae60", label="Ag Dependence (×0.20)")
    left3 = left2 + np.array(ag_dep)
    ax.barh(y, historical, left=left3, color="#f39c12", label="Historical Impact (×0.15)")

    # Score labels
    for i, c in enumerate(top):
        total = c["composite_score"]
        ax.text(total + 0.1, i, f"{total:.1f}", va="center", fontsize=8, fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=8)
    ax.set_xlabel("Weighted Score Contribution", fontsize=9)
    ax.set_title(
        "El Niño Risk — Score Component Breakdown (Top 15)",
        fontsize=13, fontweight="bold", color=OCHA_BLUE, pad=12,
    )
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    ax.set_xlim(0, 10)
    ax.grid(True, alpha=0.2, axis="x")
    ax.set_axisbelow(True)

    plt.tight_layout()

    if output_path is None:
        output_path = CHARTS_DIR / "score_components.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_all_charts() -> dict:
    """Generate all charts. Returns summary dict."""
    results = {}

    print("Generating charts...")

    print("  ENSO timeline...")
    try:
        path = generate_enso_timeline()
        results["enso_timeline"] = str(path)
        print(f"    [OK] {path.name}")
    except Exception as e:
        print(f"    [FAIL] {e}")

    print("  Risk matrix...")
    try:
        path = generate_risk_matrix()
        results["risk_matrix"] = str(path)
        print(f"    [OK] {path.name}")
    except Exception as e:
        print(f"    [FAIL] {e}")

    print("  Sector impacts...")
    try:
        path = generate_sector_chart()
        results["sector_impacts"] = str(path)
        print(f"    [OK] {path.name}")
    except Exception as e:
        print(f"    [FAIL] {e}")

    print("  Score components...")
    try:
        path = generate_score_components()
        results["score_components"] = str(path)
        print(f"    [OK] {path.name}")
    except Exception as e:
        print(f"    [FAIL] {e}")

    print(f"\nDone: {len(results)} charts generated in {CHARTS_DIR}")
    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate El Niño analysis charts")
    parser.add_argument("--enso", action="store_true", help="ENSO timeline only")
    parser.add_argument("--risk-matrix", action="store_true", help="Risk matrix only")
    parser.add_argument("--sectors", action="store_true", help="Sector chart only")
    parser.add_argument("--components", action="store_true", help="Component breakdown only")
    args = parser.parse_args()

    if args.enso:
        path = generate_enso_timeline()
        print(f"Generated: {path}")
    elif args.risk_matrix:
        path = generate_risk_matrix()
        print(f"Generated: {path}")
    elif args.sectors:
        path = generate_sector_chart()
        print(f"Generated: {path}")
    elif args.components:
        path = generate_score_components()
        print(f"Generated: {path}")
    else:
        generate_all_charts()


if __name__ == "__main__":
    main()
