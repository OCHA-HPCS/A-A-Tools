"""Generate severity maps for Cyclone Maila (PNG + Solomon Islands).

Produces:
  - output/maps/maila_regional_overview.png   (both countries)
  - output/maps/maila_png_detail.png          (PNG provinces)
  - output/maps/maila_si_detail.png           (Solomon Islands provinces)
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

# ── Paths ──
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "boundaries" / "png"
if not DATA_DIR.exists() or not any(DATA_DIR.glob("*.shp")):
    DATA_DIR = BASE_DIR / "data" / "boundaries" / "maila"
OUTPUT_DIR_PNG = BASE_DIR / "output" / "maila-slb" / "maps" / "png"
OUTPUT_DIR_SI = BASE_DIR / "output" / "maila-slb" / "maps" / "slb"
OUTPUT_DIR_PNG.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR_SI.mkdir(parents=True, exist_ok=True)

# ── Intersectoral Severity Colour Scale (OCHA JIAF-based) ──
SEVERITY_COLORS = {
    0: "#E0E0E0",  # Not affected (grey)
    1: "#FFF9C4",  # Phase 1 – Minimal impact (pale yellow)
    2: "#FFE082",  # Phase 2 – Low impact (amber)
    3: "#FFB74D",  # Phase 3 – Moderate impact (light orange)
    4: "#FF8A65",  # Phase 4 – High impact (medium orange)
    5: "#E65100",  # Phase 5 – Extreme impact (deep orange)
}

SEVERITY_LABELS = {
    0: "Not affected",
    1: "Phase 1 – Minimal impact / adequate conditions",
    2: "Phase 2 – Low impact",
    3: "Phase 3 – Moderate impact",
    4: "Phase 4 – High impact",
    5: "Phase 5 – Extreme impact / critical conditions",
}

# ── Sample severity assignments (analyst would update these) ──
# PNG provinces — matched to exact shapefile names (adm1_name column)
PNG_SEVERITY = {
    "East New Britain Province": 3,          # 12 deaths (Lamarain landslide), severe localized stress but not province-wide collapse per final report
    "Autonomous Region of Bougainville": 4,  # 11 deaths, SOE declared, 15-20k needing urgent aid, bridges destroyed
    "Milne Bay Province": 4,                 # 300k+ affected, Budi Budi "epicentre" 8 days Cat 5, 50+ homes Gawa, all comms down
    "West New Britain Province": 2,          # Flood/bridge damage, homes & schools affected
    "Morobe Province": 2,                    # Included in PMNEC broader 300k figure
    "Northern (Oro) Province": 2,            # Included in PMNEC broader 300k figure
    "New Ireland Province": 2,               # Tanga Islands affected, Amfar classrooms destroyed
}

# Solomon Islands provinces — matched to exact shapefile names (ADM1_NAME column)
SLB_SEVERITY = {
    "Western": 3,      # State of disaster declared, clinics damaged, Simbo in makeshift shelters
    "Choiseul": 3,     # State of disaster declared, coastal/marine damage
    "Isabel": 2,       # PEOC activated, non-declared, received missing persons from Choiseul
    "Guadalcanal": 2,  # PEOC activated, non-declared, impacts reported not quantified
}


def load_data():
    """Load and tag boundary data with severity scores."""
    png = gpd.read_file(DATA_DIR / "png_shp" / "png_admin1.shp")
    slb = gpd.read_file(DATA_DIR / "slb_adm1" / "slb_admbnda_adm1.shp")

    # Ensure both are in WGS84 geographic coordinates
    png = png.to_crs("EPSG:4326")
    slb = slb.to_crs("EPSG:4326")

    png["severity"] = png["adm1_name"].map(PNG_SEVERITY).fillna(0).astype(int)
    slb["severity"] = slb["ADM1_NAME"].map(SLB_SEVERITY).fillna(0).astype(int)

    # Short labels for map annotations
    png["label"] = png["adm1_name"].str.replace(" Province", "").str.replace(
        "Autonomous Region of ", ""
    )
    slb["label"] = slb["ADM1_NAME"]

    return png, slb


def get_color(severity: int) -> str:
    return SEVERITY_COLORS.get(severity, SEVERITY_COLORS[0])


def add_legend(fig, used_phases=None):
    """Add intersectoral severity legend to figure — always shows full scale."""
    all_phases = sorted(SEVERITY_COLORS.keys())
    patches = [
        mpatches.Patch(color=SEVERITY_COLORS[p], label=SEVERITY_LABELS[p])
        for p in all_phases
    ]
    fig.legend(
        handles=patches,
        loc="lower center",
        ncol=min(len(patches), 6),
        fontsize=9,
        frameon=True,
        edgecolor="grey",
        fancybox=True,
    )


def add_attribution(fig):
    """Add small OCHA attribution at bottom-left."""
    fig.text(
        0.99, 0.99, "OCHA RAG / OCHA HPCS Geneva",
        fontsize=8, color="#888888", ha="right", va="top",
    )


def annotate_provinces(ax, gdf, min_severity=1, fontsize=9):
    """Add province labels for affected areas."""
    for _, row in gdf.iterrows():
        if row["severity"] >= min_severity:
            centroid = row.geometry.representative_point()
            ax.annotate(
                row["label"],
                xy=(centroid.x, centroid.y),
                fontsize=fontsize,
                ha="center",
                va="center",
                fontweight="bold",
                color="#1a1a1a",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.85, linewidth=0.5, edgecolor="#888888"),
            )


def plot_regional_overview(png, slb):
    """Map 1: Regional overview — both countries side by side."""
    fig, ax = plt.subplots(1, 1, figsize=(18, 10))

    # Plot all PNG provinces
    png.plot(
        ax=ax,
        color=[get_color(s) for s in png["severity"]],
        edgecolor="black",
        linewidth=0.5,
    )
    # Plot all SLB provinces
    slb.plot(
        ax=ax,
        color=[get_color(s) for s in slb["severity"]],
        edgecolor="black",
        linewidth=0.5,
    )

    annotate_provinces(ax, png, fontsize=9)
    annotate_provinces(ax, slb, fontsize=9)

    # Zoom to the affected region (eastern PNG + western SI)
    ax.set_xlim(145, 165)
    ax.set_ylim(-12, -2)
    ax.set_title(
        "Cyclone Maila — Affected Areas by Intersectoral Severity Phase\n"
        "Papua New Guinea & Solomon Islands",
        fontsize=14,
        fontweight="bold",
        pad=15,
    )
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    used = {0} | set(PNG_SEVERITY.values()) | set(SLB_SEVERITY.values())
    add_legend(fig, used)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = OUTPUT_DIR_PNG / "maila_regional_overview.png"
    add_attribution(fig)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_png_detail(png):
    """Map 2: PNG provinces detail."""
    fig, ax = plt.subplots(1, 1, figsize=(14, 10))

    png.plot(
        ax=ax,
        color=[get_color(s) for s in png["severity"]],
        edgecolor="black",
        linewidth=0.5,
    )

    annotate_provinces(ax, png, fontsize=10)

    # Zoom to eastern PNG (affected area)
    ax.set_xlim(145, 158)
    ax.set_ylim(-12, -2)
    ax.set_title(
        "Cyclone Maila — Papua New Guinea\nProvince-Level Intersectoral Severity",
        fontsize=13,
        fontweight="bold",
        pad=15,
    )
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    used = {0} | set(PNG_SEVERITY.values())
    add_legend(fig, used)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = OUTPUT_DIR_PNG / "maila_png_detail.png"
    add_attribution(fig)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_slb_detail(slb):
    """Map 3: Solomon Islands provinces detail."""
    fig, ax = plt.subplots(1, 1, figsize=(14, 8))

    slb.plot(
        ax=ax,
        color=[get_color(s) for s in slb["severity"]],
        edgecolor="black",
        linewidth=0.5,
    )

    annotate_provinces(ax, slb, fontsize=11)

    ax.set_title(
        "Cyclone Maila — Solomon Islands\nProvince-Level Intersectoral Severity",
        fontsize=13,
        fontweight="bold",
        pad=15,
    )
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    used = {0} | set(SLB_SEVERITY.values())
    add_legend(fig, used)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = OUTPUT_DIR_SI / "maila_si_detail.png"
    add_attribution(fig)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def main():
    print("\n=== Generating Cyclone Maila severity maps ===")
    png, slb = load_data()
    print(f"  PNG: {len(png)} provinces, {sum(png['severity'] > 0)} affected")
    print(f"  SLB: {len(slb)} provinces, {sum(slb['severity'] > 0)} affected")

    plot_regional_overview(png, slb)
    plot_png_detail(png)
    plot_slb_detail(slb)

    print("\n=== All Cyclone Maila maps generated ===")


if __name__ == "__main__":
    main()
