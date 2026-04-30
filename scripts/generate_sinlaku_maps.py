"""Generate severity maps for Typhoon Sinlaku (CNMI, Guam, Chuuk/FSM).

Produces:
  - output/maps/sinlaku_regional_overview.png  (all 3 territories in Micronesia)
  - output/maps/sinlaku_fsm_detail.png         (FSM states with Chuuk highlighted)
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

# ── Paths ──
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "boundaries" / "fsm"
if not (DATA_DIR / "fsm_adm0.geojson").exists():
    DATA_DIR = BASE_DIR / "data" / "boundaries" / "sinlaku"
OUTPUT_DIR = BASE_DIR / "output" / "sinlaku-fsm" / "maps" / "fsm"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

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
# Territory-level severity for the regional overview
TERRITORY_SEVERITY = {
    "CNMI": 4,              # 175 mph devastation, all ports closed, major disaster declaration, compared to Yutu 2018
    "Guam": 2,              # 88 mph gusts, power restoration underway, shelter ops, less severe than CNMI
    "Chuuk": 4,             # 34k affected, 1 death, near-total blackout, fuel spill risk, hospitals on backup
}

# FSM states — for the detail map
FSM_STATE_SEVERITY = {
    "Chuuk": 4,    # Extreme — outer islands devastated
    "Pohnpei": 1,  # Minimal
    "Yap": 1,      # Minimal
    "Kosrae": 1,   # Minimal
}


def load_data():
    """Load boundary GeoJSONs and tag with severity."""
    # ADM0 outlines for CNMI and Guam (no ADM1 available)
    cnmi = gpd.read_file(DATA_DIR / "mnp_adm0.geojson")
    guam = gpd.read_file(DATA_DIR / "gum_adm0.geojson")

    # FSM states (ADM1)
    fsm_states = gpd.read_file(DATA_DIR / "fsm_adm1.geojson")

    # FSM country outline (ADM0) — for the regional map, show FSM as one block
    fsm_adm0 = gpd.read_file(DATA_DIR / "fsm_adm0.geojson")

    # Tag severity
    cnmi["severity"] = TERRITORY_SEVERITY["CNMI"]
    cnmi["label"] = "CNMI"

    guam["severity"] = TERRITORY_SEVERITY["Guam"]
    guam["label"] = "Guam"

    fsm_states["severity"] = fsm_states["shapeName"].map(FSM_STATE_SEVERITY).fillna(0).astype(int)
    fsm_states["label"] = fsm_states["shapeName"]

    # For regional map: merge Chuuk severity onto FSM ADM0
    fsm_adm0["severity"] = TERRITORY_SEVERITY["Chuuk"]  # Highlight as worst-case
    fsm_adm0["label"] = "FSM (Chuuk)"

    # Ensure all are in the same CRS
    target_crs = "EPSG:4326"
    cnmi = cnmi.to_crs(target_crs)
    guam = guam.to_crs(target_crs)
    fsm_states = fsm_states.to_crs(target_crs)
    fsm_adm0 = fsm_adm0.to_crs(target_crs)

    return cnmi, guam, fsm_states, fsm_adm0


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


# Per-label text offsets (in points) so labels don't sit on top of markers
# Positive y = upward.  Keyed by label text.
LABEL_OFFSETS = {
    "Yap":     (0, 30),
    "Chuuk":   (0, 35),
    "Pohnpei":  (40, 25),
    "Kosrae":   (40, 25),
    "Guam":    (0, 35),
}


def annotate_territory(ax, gdf, fontsize=12, offset=None):
    """Add labels offset from markers with a thin connecting line."""
    for _, row in gdf.iterrows():
        centroid = row.geometry.representative_point()
        x, y = centroid.x, centroid.y
        if offset:
            x += offset[0]
            y += offset[1]
        label = row.get("label", "")
        if label:
            text_offset = LABEL_OFFSETS.get(label, (0, 30))  # default: above
            ax.annotate(
                label,
                xy=(x, y),
                xytext=text_offset,
                textcoords="offset points",
                fontsize=fontsize,
                ha="center",
                va="bottom",
                fontweight="bold",
                color="#1a1a1a",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.9, linewidth=0.5, edgecolor="#888888"),
                arrowprops=dict(arrowstyle="-", color="#666666", lw=0.8),
            )


def plot_with_markers(ax, gdf, severity_col="severity", marker_size=120):
    """Plot features and add colored circle markers at centroids for small islands."""
    # Plot the actual geometry
    gdf.plot(
        ax=ax,
        color=[get_color(s) for s in gdf[severity_col]],
        edgecolor="black",
        linewidth=0.8,
    )
    # Add circle markers at centroids so tiny islands are visible
    for _, row in gdf.iterrows():
        c = row.geometry.representative_point()
        color = get_color(row[severity_col])
        ax.scatter(
            c.x, c.y,
            s=marker_size,
            c=color,
            edgecolors="black",
            linewidths=0.8,
            zorder=5,
            marker="o",
        )


def plot_regional_overview(cnmi, guam, fsm_states, fsm_adm0):
    """Regional overview of all three territories across Micronesia."""
    fig, axes = plt.subplots(1, 3, figsize=(20, 7), gridspec_kw={"width_ratios": [1, 1, 1.5]})

    # Panel 1: Guam
    ax = axes[0]
    plot_with_markers(ax, guam, marker_size=150)
    annotate_territory(ax, guam, fontsize=13)
    bounds = guam.total_bounds
    pad = 0.4
    ax.set_xlim(bounds[0] - pad, bounds[2] + pad)
    ax.set_ylim(bounds[1] - pad, bounds[3] + 0.6)
    ax.set_title("Guam", fontsize=12, fontweight="bold")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    # Panel 2: CNMI
    ax = axes[1]
    plot_with_markers(ax, cnmi, marker_size=150)
    # Label below the CNMI islands to avoid overlap
    bounds = cnmi.total_bounds
    cx = (bounds[0] + bounds[2]) / 2
    cy_top = bounds[3]  # top of islands
    ax.annotate(
        "CNMI\n(Saipan · Tinian · Rota)",
        xy=(cx, (bounds[1] + bounds[3]) / 2),
        xytext=(0, -50),
        textcoords="offset points",
        fontsize=12,
        ha="center",
        va="top",
        fontweight="bold",
        color="#1a1a1a",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.9, linewidth=0.5, edgecolor="#888888"),
        arrowprops=dict(arrowstyle="-", color="#666666", lw=0.8),
    )
    pad = 0.5
    ax.set_xlim(bounds[0] - pad, bounds[2] + pad)
    ax.set_ylim(bounds[1] - 0.8, bounds[3] + pad)
    ax.set_title("CNMI", fontsize=12, fontweight="bold")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    # Panel 3: FSM states
    ax = axes[2]
    plot_with_markers(ax, fsm_states, marker_size=200)
    annotate_territory(ax, fsm_states, fontsize=13)
    ax.set_title("Federated States of Micronesia", fontsize=12, fontweight="bold")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    ax.tick_params(length=0)
    ax.grid(True, alpha=0.2)

    fig.suptitle(
        "Typhoon Sinlaku — Affected Territories by Intersectoral Severity Phase\n"
        "CNMI, Guam & FSM (Chuuk State)",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )

    used = {0, 1} | set(TERRITORY_SEVERITY.values())
    add_legend(fig, used)

    plt.tight_layout(rect=[0, 0.08, 1, 0.95])
    out = OUTPUT_DIR / "sinlaku_regional_overview.png"
    add_attribution(fig)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_fsm_detail(fsm_states):
    """FSM detail map highlighting Chuuk State."""
    fig, ax = plt.subplots(1, 1, figsize=(14, 8))

    plot_with_markers(ax, fsm_states, marker_size=250)

    annotate_territory(ax, fsm_states, fontsize=13)

    ax.set_title(
        "Typhoon Sinlaku — Federated States of Micronesia\n"
        "State-Level Intersectoral Severity",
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

    used = set(FSM_STATE_SEVERITY.values()) | {0}
    add_legend(fig, used)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = OUTPUT_DIR / "sinlaku_fsm_detail.png"
    add_attribution(fig)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def main():
    print("\n=== Generating Typhoon Sinlaku severity maps ===")
    cnmi, guam, fsm_states, fsm_adm0 = load_data()
    print(f"  CNMI: {len(cnmi)} feature(s), severity={TERRITORY_SEVERITY['CNMI']}")
    print(f"  Guam: {len(guam)} feature(s), severity={TERRITORY_SEVERITY['Guam']}")
    print(f"  FSM:  {len(fsm_states)} states")

    plot_regional_overview(cnmi, guam, fsm_states, fsm_adm0)
    plot_fsm_detail(fsm_states)

    print("\n=== All Typhoon Sinlaku maps generated ===")


if __name__ == "__main__":
    main()
