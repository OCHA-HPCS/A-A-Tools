"""Generate analysis maps for TC Maila — Solomon Islands IDA data.

Produces:
  - Severity overview (province-level choropleth with ESRI basemap)
  - IDA point locations (GPS coordinates on satellite basemap)
  - Housing damage choropleth
  - Population assessed choropleth
  - Province detail maps (Choiseul, Western)

Uses same ESRI basemap styles as the Chuuk mapping module.

Usage:
    python generate_maila_analysis_maps.py
    python generate_maila_analysis_maps.py --suite severity
    python generate_maila_analysis_maps.py --suite all
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
from shapely.geometry import Point

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

from mapping_slb.core import (
    SEVERITY_COLORS, SEVERITY_LABELS, DPI, OUTPUT_ROOT,
    FIGSIZE_WIDE, OCEAN_COLOR, BORDER_COLOR, TITLE_FONT_SIZE,
    TILES_LIGHT, TILES_OCEAN, TILES_SAT,
)
from mapping_slb.boundaries import (
    load_adm1, load_adm0, load_severity, merge_severity_to_provinces,
)

# Try importing basemap utilities from the shared mapping module
try:
    from mapping.basemap import add_basemap, add_scalebar, add_north_arrow
    _HAS_BASEMAP = True
except ImportError:
    _HAS_BASEMAP = False

# Set to False to skip tile fetching (faster); True for production maps
_USE_BASEMAP = _HAS_BASEMAP

# Use lower DPI for faster generation; set to 300 for production
_MAP_DPI = 150


def _ensure_dir(suite: str = "") -> Path:
    d = OUTPUT_ROOT / suite if suite else OUTPUT_ROOT
    d.mkdir(parents=True, exist_ok=True)
    return d


def _get_color(severity: int) -> str:
    return SEVERITY_COLORS.get(severity, SEVERITY_COLORS[0])


def _add_severity_legend(fig, used_phases=None):
    """Add intersectoral severity legend to figure."""
    all_phases = sorted(SEVERITY_COLORS.keys())
    patches = [
        mpatches.Patch(color=SEVERITY_COLORS[p], label=SEVERITY_LABELS[p])
        for p in all_phases if used_phases is None or p in used_phases
    ]
    fig.legend(
        handles=patches,
        loc="lower center",
        ncol=min(len(patches), 6),
        fontsize=8,
        frameon=True,
        edgecolor="grey",
        fancybox=True,
    )


def _add_attribution(fig):
    """OCHA attribution text."""
    fig.text(0.99, 0.99, "OCHA HPCS/A&A Cell",
             fontsize=8, color="#888888", ha="right", va="top")


def _load_ida_points():
    """Load IDA records with GPS coordinates as GeoDataFrame."""
    from ida_maila.core import load_ida
    recs = load_ida()

    # Solomon Islands bounding box (generous)
    SLB_LON_MIN, SLB_LON_MAX = 150.0, 172.0
    SLB_LAT_MIN, SLB_LAT_MAX = -13.0, -4.0

    points = []
    for r in recs:
        lat = r.get("lat")
        lon = r.get("lon")
        if lat and lon:
            try:
                lat_f = float(lat)
                lon_f = float(lon)
                # Filter to SLB bounding box (catches swapped lat/lon)
                if (SLB_LAT_MIN <= lat_f <= SLB_LAT_MAX
                        and SLB_LON_MIN <= lon_f <= SLB_LON_MAX):
                    points.append({
                        "geometry": Point(lon_f, lat_f),
                        "ward": r.get("ward_clean", ""),
                        "province": r.get("province_clean", ""),
                        "h_damage_level": r.get("h_damage_level", 0),
                        "severity": r.get("severity_phase", 0),
                    })
            except (ValueError, TypeError):
                pass

    if not points:
        return None
    return gpd.GeoDataFrame(points, crs="EPSG:4326")


# ════════════════════════════════════════════════════════════════
# MAP 1: Province-level severity overview
# ════════════════════════════════════════════════════════════════

def map_severity_overview():
    """Choropleth of severity phase by province with ESRI basemap."""
    print("  Generating severity overview map...")
    out_dir = _ensure_dir("severity")

    adm1 = load_adm1()
    sev = load_severity()
    adm1 = merge_severity_to_provinces(adm1, sev)

    fig, ax = plt.subplots(1, 1, figsize=FIGSIZE_WIDE)

    # Plot provinces coloured by severity
    colors = [_get_color(s) for s in adm1["severity_phase"]]
    adm1.plot(ax=ax, color=colors, edgecolor=BORDER_COLOR, linewidth=0.8,
              alpha=0.8)

    # Add basemap
    if _USE_BASEMAP:
        try:
            add_basemap(ax, source=TILES_LIGHT, alpha=0.3)
            add_scalebar(ax)
            add_north_arrow(ax)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    # Province labels
    for _, row in adm1.iterrows():
        if row["severity_phase"] > 0:
            centroid = row.geometry.representative_point()
            ax.annotate(
                f"{row['ADM1_NAME']}\n(Phase {row['severity_phase']})",
                xy=(centroid.x, centroid.y),
                fontsize=9, ha="center", va="center", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                          alpha=0.85, linewidth=0.5, edgecolor="#888"),
            )

    # Zoom to affected area
    ax.set_xlim(155, 162)
    ax.set_ylim(-10, -5.5)
    ax.set_title(
        "TC Maila -- Solomon Islands\n"
        "Intersectoral Severity Phase by Province",
        fontsize=TITLE_FONT_SIZE, fontweight="bold", pad=15,
    )
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])

    used = {0} | set(adm1["severity_phase"])
    _add_severity_legend(fig, used)
    _add_attribution(fig)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = out_dir / "severity_overview.png"
    fig.savefig(out, dpi=_MAP_DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════
# MAP 2: Ward-level severity (dot map from IDA with ward labels)
# ════════════════════════════════════════════════════════════════

def map_severity_ward():
    """Ward-level severity using IDA point data, coloured by derived phase."""
    print("  Generating ward-level severity map...")
    out_dir = _ensure_dir("severity")

    sev = load_severity()
    if sev.empty:
        print("    No severity data available, skipping.")
        return None

    adm1 = load_adm1()

    # Create ward centroids from IDA records
    from ida_maila.core import load_ida
    recs = load_ida()

    ward_data = defaultdict(lambda: {"lats": [], "lons": [], "phase": 0, "pop": 0})
    for r in recs:
        w = r.get("ward_clean", "")
        lat = r.get("lat")
        lon = r.get("lon")
        if w and lat and lon:
            try:
                ward_data[w]["lats"].append(float(lat))
                ward_data[w]["lons"].append(float(lon))
            except (ValueError, TypeError):
                pass

    # Merge severity phases
    for _, row in sev.iterrows():
        w = row.get("ward", "")
        if w in ward_data:
            ward_data[w]["phase"] = row.get("severity_phase", 0)
            ward_data[w]["pop"] = row.get("population_assessed", 0)

    if not ward_data:
        print("    No ward location data, skipping.")
        return None

    fig, ax = plt.subplots(1, 1, figsize=FIGSIZE_WIDE)

    # Plot province boundaries
    adm1.plot(ax=ax, color=OCEAN_COLOR, edgecolor=BORDER_COLOR,
              linewidth=0.6, alpha=0.5)

    if _USE_BASEMAP:
        try:
            add_basemap(ax, source=TILES_OCEAN, alpha=0.25)
            add_scalebar(ax)
            add_north_arrow(ax)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    # Plot ward centroids
    for ward, data in ward_data.items():
        if data["lats"]:
            cx = np.mean(data["lons"])
            cy = np.mean(data["lats"])
            phase = data["phase"]
            pop = data["pop"]
            color = _get_color(phase)
            size = max(30, min(300, pop / 50))

            ax.scatter(cx, cy, s=size, c=color, edgecolors=BORDER_COLOR,
                       linewidth=0.5, zorder=5, alpha=0.85)

            # Label
            short_name = ward.split(" ", 1)[-1] if " " in ward else ward
            ax.annotate(
                f"{short_name}\nPh{phase}",
                xy=(cx, cy), xytext=(5, 5),
                textcoords="offset points",
                fontsize=7, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                          alpha=0.7, linewidth=0.3),
            )

    ax.set_xlim(155.5, 161)
    ax.set_ylim(-9.5, -6)
    ax.set_title(
        "TC Maila -- Solomon Islands\n"
        "Ward-Level Severity (IDA Assessment Centroids)",
        fontsize=TITLE_FONT_SIZE, fontweight="bold", pad=15,
    )
    ax.tick_params(length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])

    used = {0} | set(d["phase"] for d in ward_data.values())
    _add_severity_legend(fig, used)
    _add_attribution(fig)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = out_dir / "severity_ward.png"
    fig.savefig(out, dpi=_MAP_DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════
# MAP 3: IDA assessment point locations
# ════════════════════════════════════════════════════════════════

def map_ida_points():
    """Plot individual IDA GPS points on satellite basemap."""
    print("  Generating IDA point locations map...")
    out_dir = _ensure_dir("ida")

    pts = _load_ida_points()
    if pts is None or pts.empty:
        print("    No GPS points available, skipping.")
        return None

    adm1 = load_adm1()

    fig, ax = plt.subplots(1, 1, figsize=FIGSIZE_WIDE)

    # Set extent FIRST based on points (before basemap fetch)
    bounds = pts.total_bounds
    pad = 0.3
    ax.set_xlim(bounds[0] - pad, bounds[2] + pad)
    ax.set_ylim(bounds[1] - pad, bounds[3] + pad)

    # Province boundaries (clipped to view)
    adm1.plot(ax=ax, color="none", edgecolor=BORDER_COLOR, linewidth=0.8)

    if _USE_BASEMAP:
        try:
            add_basemap(ax, source=TILES_LIGHT, alpha=0.4)
            add_scalebar(ax)
            add_north_arrow(ax)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    # Plot points coloured by province
    prov_colors = {"Choiseul": "#1E88E5", "Western": "#E53935",
                   "Rennell-Bell": "#43A047"}
    for prov, color in prov_colors.items():
        subset = pts[pts["province"] == prov]
        if not subset.empty:
            subset.plot(ax=ax, color=color, markersize=28, alpha=0.85,
                        edgecolor="black", linewidth=0.5, label=prov, zorder=5)

    ax.legend(loc="upper right", fontsize=9, framealpha=0.9)

    ax.set_title(
        "TC Maila -- Solomon Islands\n"
        f"IDA Assessment Locations ({len(pts)} records with GPS)",
        fontsize=TITLE_FONT_SIZE, fontweight="bold", pad=15,
    )
    ax.tick_params(length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    _add_attribution(fig)

    plt.tight_layout()
    out = out_dir / "ida_points.png"
    fig.savefig(out, dpi=_MAP_DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════
# MAP 4: Housing damage by ward
# ════════════════════════════════════════════════════════════════

def map_housing_damage():
    """Ward centroid bubble map sized by housing damage, coloured by damage %."""
    print("  Generating housing damage map...")
    out_dir = _ensure_dir("housing")

    from ida_maila.core import load_ida, aggregate_by_ward
    recs = load_ida()
    ward_agg = aggregate_by_ward(recs)

    adm1 = load_adm1()

    # Build ward locations from IDA GPS
    ward_geo = defaultdict(lambda: {"lats": [], "lons": []})
    for r in recs:
        w = r.get("ward_clean", "")
        lat, lon = r.get("lat"), r.get("lon")
        if w and lat and lon:
            try:
                ward_geo[w]["lats"].append(float(lat))
                ward_geo[w]["lons"].append(float(lon))
            except (ValueError, TypeError):
                pass

    fig, ax = plt.subplots(1, 1, figsize=FIGSIZE_WIDE)
    adm1.plot(ax=ax, color=OCEAN_COLOR, edgecolor=BORDER_COLOR,
              linewidth=0.6, alpha=0.5)

    if _USE_BASEMAP:
        try:
            add_basemap(ax, source=TILES_LIGHT, alpha=0.3)
            add_scalebar(ax)
            add_north_arrow(ax)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    # Damage color scale
    dmg_colors = {0: "#C6E0B4", 1: "#FFE082", 2: "#FFB74D",
                  3: "#FF8A65", 4: "#E65100"}

    for ward, agg in ward_agg.items():
        if ward not in ward_geo or not ward_geo[ward]["lats"]:
            continue
        cx = np.mean(ward_geo[ward]["lons"])
        cy = np.mean(ward_geo[ward]["lats"])

        total_damaged = (agg.get("h_minor", 0) + agg.get("h_moderate", 0)
                         + agg.get("h_significant", 0) + agg.get("h_destroyed", 0))
        total_houses = agg.get("houses", 0) or 1
        pct = total_damaged / total_houses if total_houses else 0

        # Color by damage percentage
        if pct >= 0.8:
            color = dmg_colors[4]
        elif pct >= 0.5:
            color = dmg_colors[3]
        elif pct >= 0.25:
            color = dmg_colors[2]
        elif pct >= 0.05:
            color = dmg_colors[1]
        else:
            color = dmg_colors[0]

        size = max(40, min(400, total_damaged * 2))
        ax.scatter(cx, cy, s=size, c=color, edgecolors=BORDER_COLOR,
                   linewidth=0.5, zorder=5, alpha=0.8)

        short = ward.split(" ", 1)[-1] if " " in ward else ward
        ax.annotate(
            f"{short}\n{total_damaged}",
            xy=(cx, cy), xytext=(5, 5),
            textcoords="offset points", fontsize=7,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                      alpha=0.7, linewidth=0.3),
        )

    ax.set_xlim(155.5, 161)
    ax.set_ylim(-9.5, -6)
    ax.set_title(
        "TC Maila -- Solomon Islands\n"
        "Housing Damage by Ward (bubble = total damaged houses)",
        fontsize=TITLE_FONT_SIZE, fontweight="bold", pad=15,
    )
    ax.tick_params(length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])

    # Legend
    legend_patches = [
        mpatches.Patch(color=dmg_colors[0], label="< 5% damaged"),
        mpatches.Patch(color=dmg_colors[1], label="5-25% damaged"),
        mpatches.Patch(color=dmg_colors[2], label="25-50% damaged"),
        mpatches.Patch(color=dmg_colors[3], label="50-80% damaged"),
        mpatches.Patch(color=dmg_colors[4], label="> 80% damaged"),
    ]
    ax.legend(handles=legend_patches, loc="lower right", fontsize=8)
    _add_attribution(fig)

    plt.tight_layout()
    out = out_dir / "housing_damage.png"
    fig.savefig(out, dpi=_MAP_DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════
# MAP 5: Population assessed by ward
# ════════════════════════════════════════════════════════════════

def map_population_assessed():
    """Ward centroid bubble map sized by population assessed."""
    print("  Generating population assessed map...")
    out_dir = _ensure_dir("population")

    sev = load_severity()
    if sev.empty:
        print("    No severity data, skipping.")
        return None

    from ida_maila.core import load_ida
    recs = load_ida()
    adm1 = load_adm1()

    ward_geo = defaultdict(lambda: {"lats": [], "lons": []})
    for r in recs:
        w = r.get("ward_clean", "")
        lat, lon = r.get("lat"), r.get("lon")
        if w and lat and lon:
            try:
                ward_geo[w]["lats"].append(float(lat))
                ward_geo[w]["lons"].append(float(lon))
            except (ValueError, TypeError):
                pass

    fig, ax = plt.subplots(1, 1, figsize=FIGSIZE_WIDE)
    adm1.plot(ax=ax, color=OCEAN_COLOR, edgecolor=BORDER_COLOR,
              linewidth=0.6, alpha=0.5)

    if _USE_BASEMAP:
        try:
            add_basemap(ax, source=TILES_LIGHT, alpha=0.3)
            add_scalebar(ax)
            add_north_arrow(ax)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    for _, row in sev.iterrows():
        ward = row["ward"]
        pop = row.get("population_assessed", 0)
        phase = row.get("severity_phase", 0)

        if ward not in ward_geo or not ward_geo[ward]["lats"]:
            continue

        cx = np.mean(ward_geo[ward]["lons"])
        cy = np.mean(ward_geo[ward]["lats"])
        color = _get_color(phase)
        size = max(40, min(500, pop / 30))

        ax.scatter(cx, cy, s=size, c=color, edgecolors=BORDER_COLOR,
                   linewidth=0.5, zorder=5, alpha=0.8)

        short = ward.split(" ", 1)[-1] if " " in ward else ward
        ax.annotate(
            f"{short}\n{pop:,}",
            xy=(cx, cy), xytext=(5, 5),
            textcoords="offset points", fontsize=7,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                      alpha=0.7, linewidth=0.3),
        )

    ax.set_xlim(155.5, 161)
    ax.set_ylim(-9.5, -6)
    ax.set_title(
        "TC Maila -- Solomon Islands\n"
        "Population Assessed by Ward (coloured by severity phase)",
        fontsize=TITLE_FONT_SIZE, fontweight="bold", pad=15,
    )
    ax.tick_params(length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])

    _add_severity_legend(fig, {0} | set(sev["severity_phase"]))
    _add_attribution(fig)

    plt.tight_layout(rect=[0, 0.08, 1, 1])
    out = out_dir / "population_assessed.png"
    fig.savefig(out, dpi=_MAP_DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"    Saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════
# ORCHESTRATOR
# ════════════════════════════════════════════════════════════════

def generate_all_maps() -> dict:
    """Generate all Solomon Islands maps. Returns dict of map_name -> path."""
    print("\nGenerating Solomon Islands analysis maps...")
    maps = {}

    maps["severity_overview"] = map_severity_overview()
    maps["severity_ward"] = map_severity_ward()
    maps["ida_points"] = map_ida_points()
    maps["housing_damage"] = map_housing_damage()
    maps["population_assessed"] = map_population_assessed()

    generated = sum(1 for v in maps.values() if v)
    print(f"\n  Generated {generated} maps")
    return maps


def main():
    parser = argparse.ArgumentParser(
        description="Generate analysis maps for TC Maila (Solomon Islands)")
    parser.add_argument("--suite", default="all",
                        choices=["all", "severity", "ida", "housing", "population"],
                        help="Which map suite to generate")
    args = parser.parse_args()

    if args.suite == "all":
        generate_all_maps()
    elif args.suite == "severity":
        map_severity_overview()
        map_severity_ward()
    elif args.suite == "ida":
        map_ida_points()
    elif args.suite == "housing":
        map_housing_damage()
    elif args.suite == "population":
        map_population_assessed()


if __name__ == "__main__":
    main()
