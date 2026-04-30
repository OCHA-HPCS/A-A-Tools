"""Generate sub-national severity map for Chuuk State (Typhoon Sinlaku).

Produces:
  - output/sinlaku-fsm/maps/chuuk/*.png  (municipality-level severity maps)

Uses HDX COD-AB FSM boundaries (ADM2) filtered to Chuuk State,
with severity assignments from chuuk_severity.csv (all sources: IDA, Sat, SDR).
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from adjustText import adjust_text

# ── Paths ──
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "boundaries" / "fsm" / "adm2"
if not DATA_DIR.exists():
    DATA_DIR = BASE_DIR / "data" / "boundaries" / "sinlaku-chuuk"
SEVERITY_CSV = (BASE_DIR / "data" / "events" / "sinlaku-fsm"
                / "severity" / "chuuk_severity.csv")
OUTPUT_DIR = BASE_DIR / "output" / "sinlaku-fsm" / "maps" / "chuuk"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Intersectoral Severity Colour Scale (OCHA JIAF-based) ──
SEVERITY_COLORS = {
    0: "#E0E0E0",  # Not affected / no data (grey)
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

# ── Municipality-level severity assignments ──
# Based on the final Sinlaku SA report (VF, 21 Apr 2026).
# Municipalities with documented damage from CDEOC SitReps get Phase 5.
# Lagoon municipalities without specific damage reports get Phase 4 (proximity/shared infrastructure).
# Outer island municipalities without specific reports get Phase 3 (access constraints, likely underreported).
# ── Name normalisation (severity CSV → shapefile) ──
_NAME_ALIASES = {
    "Piis-Penau": "PiisPenau",
    "Piis-Emwar": "PiisEmwar",
}


def _load_severity_from_csv():
    """Load severity assignments from chuuk_severity.csv.

    Returns dict mapping shapefile ADM2_NAME → severity_phase (int).
    """
    df = pd.read_csv(SEVERITY_CSV)
    mapping = {}
    for _, row in df.iterrows():
        name = row["adm2_name"]
        shp_name = _NAME_ALIASES.get(name, name)
        mapping[shp_name] = int(row["severity_phase"])
    return mapping


MUNICIPALITY_SEVERITY = _load_severity_from_csv()


def load_chuuk():
    """Load Chuuk municipalities from FSM ADM2 shapefile and tag with severity."""
    shp = gpd.read_file(DATA_DIR / "fsm_admbnda_adm2.shp")
    chuuk = shp[shp["ADM1NAME"].str.contains("Chuuk", case=False, na=False)].copy()
    chuuk = chuuk.to_crs("EPSG:4326")
    chuuk["severity"] = chuuk["ADM2_NAME"].map(MUNICIPALITY_SEVERITY).fillna(0).astype(int)
    chuuk["label"] = chuuk.apply(lambda r: f"{r['ADM2_NAME']} ({int(r['severity'])})" if r['severity'] > 0 else r['ADM2_NAME'], axis=1)
    # Pre-compute centroids
    chuuk["cx"] = chuuk.geometry.representative_point().x
    chuuk["cy"] = chuuk.geometry.representative_point().y
    return chuuk


def get_color(severity: int) -> str:
    return SEVERITY_COLORS.get(severity, SEVERITY_COLORS[0])


def add_legend(fig, fontsize=9, ncol=4):
    """Add intersectoral severity legend — all phases present in data plus 0."""
    show_phases = sorted(set(MUNICIPALITY_SEVERITY.values()) | {0})
    patches = [
        mpatches.Patch(color=SEVERITY_COLORS[p], label=SEVERITY_LABELS[p])
        for p in show_phases
    ]
    fig.legend(
        handles=patches,
        loc="lower center",
        ncol=ncol,
        fontsize=fontsize,
        frameon=True,
        edgecolor="grey",
        fancybox=True,
    )


def add_attribution(fig):
    fig.text(
        0.5, 0.005,
        "Severity: IDA (IOM/DECEM) / Copernicus EMS / CDEOC SitReps · "
        "Boundaries: OCHA COD-AB (HDX)",
        fontsize=7, color="#888888", ha="center", va="bottom",
    )


# Severity → text colour mapping (dark enough to read on light background)
TEXT_COLORS = {
    0: "#777777",  # grey
    1: "#2E7D32",  # dark green
    2: "#558B2F",  # olive green
    3: "#B8860B",  # dark goldenrod
    4: "#D84315",  # deep orange
    5: "#B71C1C",  # dark red
}


def plot_region(gdf, title, out_name, figsize=(16, 12), fontsize=9, pad_frac=0.20):
    """Plot one region — filled polygons with offset labels that avoid overlaps."""
    fig, ax = plt.subplots(1, 1, figsize=figsize)
    ax.set_facecolor("#D6EAF8")  # ocean

    # ── Filled polygons ──
    gdf.plot(
        ax=ax,
        color=[get_color(s) for s in gdf["severity"]],
        edgecolor="black",
        linewidth=1.0,
        zorder=2,
    )

    # ── Offset labels (adjustText moves them to avoid polygon + text overlaps) ──
    texts = []
    xs, ys = [], []
    for _, row in gdf.iterrows():
        x, y = row["cx"], row["cy"]
        xs.append(x)
        ys.append(y)
        t = ax.text(
            x, y, row["label"],
            fontsize=fontsize,
            fontweight="bold",
            color="#3a3a3a",
            ha="center",
            va="center",
            zorder=5,
        )
        texts.append(t)

    # adjustText pushes labels away from each other and from the centroid points
    adjust_text(
        texts,
        x=xs,
        y=ys,
        ax=ax,
        expand=(2.0, 2.0),
        force_text=(1.5, 1.5),
        force_static=(1.0, 1.0),
        force_pull=(0.005, 0.005),
        arrowprops=dict(arrowstyle="-", color="#555555", lw=0.7),
        ensure_inside_axes=True,
        time_lim=5,
    )

    ax.set_title(title, fontsize=14, fontweight="bold", pad=15)
    ax.grid(True, alpha=0.25, linestyle="--")
    ax.set_xlabel("Longitude", fontsize=10)
    ax.set_ylabel("Latitude", fontsize=10)
    ax.tick_params(labelsize=8)

    # Auto-pad extent
    xmin, xmax = gdf["cx"].min(), gdf["cx"].max()
    ymin, ymax = gdf["cy"].min(), gdf["cy"].max()
    dx = max(xmax - xmin, 0.15) * pad_frac
    dy = max(ymax - ymin, 0.15) * pad_frac
    ax.set_xlim(xmin - dx - 0.05, xmax + dx + 0.05)
    ax.set_ylim(ymin - dy - 0.05, ymax + dy + 0.10)

    add_legend(fig, fontsize=10, ncol=4)
    add_attribution(fig)
    fig.subplots_adjust(bottom=0.14)

    out_path = OUTPUT_DIR / out_name
    fig.savefig(out_path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path}")


def main():
    chuuk = load_chuuk()
    print(f"Loaded {len(chuuk)} Chuuk municipalities")

    # Verify all municipalities mapped
    unmapped = chuuk[chuuk["severity"] == 0]
    if not unmapped.empty:
        print(f"WARNING: {len(unmapped)} municipalities have no severity assignment:")
        for _, r in unmapped.iterrows():
            print(f"  {r['ADM2_NAME']}")

    lagoon = chuuk[chuuk["MAIN_OUTER"] == "Main"].copy()
    northwest = chuuk[chuuk["GROUP"] == "Northwest"].copy()
    mortlocks = chuuk[chuuk["GROUP"] == "Mortlocks"].copy()

    # 1. Full Chuuk State overview
    plot_region(
        chuuk,
        "Typhoon Sinlaku — Chuuk State (FSM)\nMunicipality-Level Intersectoral Severity (40 municipalities)",
        "chuuk_severity_overview.png",
        figsize=(20, 14),
        fontsize=7,
        pad_frac=0.08,
    )

    # 2. Chuuk Lagoon — Namoneas & Faichuk
    plot_region(
        lagoon,
        "Typhoon Sinlaku — Chuuk Lagoon\nNamoneas & Faichuk (16 municipalities)",
        "chuuk_severity_lagoon.png",
        figsize=(16, 12),
        fontsize=10,
        pad_frac=0.30,
    )

    # 3. Northwest Islands — split into 3 sub-group maps for readability
    nw_pattiw = northwest[northwest["SUB_GROUP"] == "Pattiw"].copy()
    nw_namonuito = northwest[northwest["SUB_GROUP"] == "Namonuito"].copy()
    nw_hall = northwest[northwest["SUB_GROUP"] == "Hall"].copy()

    plot_region(
        nw_pattiw,
        "Typhoon Sinlaku — Northwest: Pattiw Cluster\n(4 municipalities: Polowat, Houk, Pollap, Tamatam)",
        "chuuk_severity_nw_pattiw.png",
        figsize=(14, 10),
        fontsize=11,
        pad_frac=0.35,
    )

    plot_region(
        nw_namonuito,
        "Typhoon Sinlaku — Northwest: Namonuito Cluster\n(5 municipalities: Makur, Onou, Unanu, Onoun, Piherech)",
        "chuuk_severity_nw_namonuito.png",
        figsize=(14, 10),
        fontsize=11,
        pad_frac=0.35,
    )

    plot_region(
        nw_hall,
        "Typhoon Sinlaku — Northwest: Hall Islands Cluster\n(4 municipalities: Nomwin, Fananu, Ruo, Murillo)",
        "chuuk_severity_nw_hall.png",
        figsize=(14, 10),
        fontsize=11,
        pad_frac=0.35,
    )

    # 4. Mortlock Islands
    plot_region(
        mortlocks,
        "Typhoon Sinlaku — Mortlock Islands\n(11 municipalities)",
        "chuuk_severity_mortlocks.png",
        figsize=(16, 12),
        fontsize=9,
        pad_frac=0.20,
    )

    print("Done — 6 Chuuk maps generated.")


if __name__ == "__main__":
    main()
