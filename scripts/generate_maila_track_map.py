"""Generate TC Maila storm track map with affected-area overlay.

Outputs:
  - output/maila-slb/maps/slb/track/maila_storm_track.png   (regional track view)
  - output/maila-slb/maps/slb/track/maila_track_affected.png (SLB zoom with severity)

Track data source:
  - GDACS Event 1001268 / Episode 19 (JTWC best-track via all_inpData.txt)
  - https://www.gdacs.org/report.aspx?eventid=1001268&episodeid=19&eventtype=TC
"""

from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from shapely.geometry import Point, LineString

# ── Paths ──
BASE_DIR = Path(__file__).resolve().parent.parent
BOUNDARY_DIR = BASE_DIR / "data" / "boundaries"
SLB_ADM0 = BOUNDARY_DIR / "slb" / "adm0" / "slb_admbnda_adm0.shp"
SLB_ADM1 = BOUNDARY_DIR / "slb" / "adm1" / "slb_admbnda_adm1.shp"
SLB_ADM3 = BOUNDARY_DIR / "slb" / "adm3" / "slb_admbnda_adm3.shp"
PNG_ADM0 = BOUNDARY_DIR / "png" / "png_admin0.shp"
PNG_ADM1 = BOUNDARY_DIR / "png" / "png_admin1.shp"
OUTPUT_DIR = BASE_DIR / "output" / "maila-slb" / "maps" / "slb" / "track"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TRACK_CSV = BASE_DIR / "data" / "events" / "maila-slb" / "track" / "maila_track.csv"

# ── Saffir-Simpson colors ──
SS_COLORS = {
    "TD": "#5B9BD5",
    "TS": "#00B050",
    "C1": "#FFFF00",
    "C2": "#FFC000",
    "C3": "#FF6600",
    "C4": "#FF0000",
    "C5": "#CC00CC",
    "EX": "#808080",
}

SS_LABELS = {
    "TD": "Tropical Depression",
    "TS": "Tropical Storm",
    "C1": "Category 1",
    "C2": "Category 2",
    "C3": "Category 3",
    "C4": "Category 4",
    "C5": "Category 5",
    "EX": "Extratropical",
}


def build_track_gdf():
    """Build a GeoDataFrame from the authoritative track CSV."""
    df = pd.read_csv(TRACK_CSV)
    points = [Point(lo, la) for la, lo in zip(df["lat"], df["lon"])]
    gdf = gpd.GeoDataFrame(df, geometry=points, crs="EPSG:4326")
    return gdf


def plot_regional_track(track_gdf):
    """Map 1: Regional view showing full track with intensity."""
    fig, ax = plt.subplots(1, 1, figsize=(16, 10))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")

    # Load and plot boundaries — both PNG and Solomon Islands
    if PNG_ADM0.exists():
        png = gpd.read_file(PNG_ADM0)
        png.plot(ax=ax, color="#D7CCC8", edgecolor="#666666", linewidth=0.6, zorder=2)
    if SLB_ADM1.exists():
        slb = gpd.read_file(SLB_ADM1)
        slb.plot(ax=ax, color="#E8DCC8", edgecolor="#666666", linewidth=0.6, zorder=2)

    # Country labels
    ax.annotate("PAPUA NEW\nGUINEA", (152.8, -7.0), fontsize=10, fontweight="bold",
                ha="center", color="#5D4037", alpha=0.7,
                path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                zorder=3)
    ax.annotate("SOLOMON\nISLANDS", (158.0, -8.5), fontsize=10, fontweight="bold",
                ha="center", color="#5D4037", alpha=0.7,
                path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                zorder=3)

    # Plot track line segments colored by category
    lats = track_gdf["lat"].values
    lons = track_gdf["lon"].values
    cats = track_gdf["category"].values

    for i in range(len(lats) - 1):
        color = SS_COLORS.get(cats[i], "#808080")
        ax.plot([lons[i], lons[i + 1]], [lats[i], lats[i + 1]],
                color=color, linewidth=3.5, solid_capstyle="round", zorder=5)

    # Plot track points — larger dots every 24h (00Z)
    for idx, row in track_gdf.iterrows():
        cat_color = SS_COLORS.get(row["category"], "#808080")
        is_00z = "00:00Z" in row["datetime"]
        size = 60 if is_00z else 18
        ax.scatter(row["lon"], row["lat"], color=cat_color, s=size,
                   edgecolors="black", linewidths=0.5, zorder=6)

    # Date labels at 00Z positions
    for idx, row in track_gdf.iterrows():
        if "00:00Z" in row["datetime"]:
            date_str = row["datetime"][5:10]  # "04-04"
            ax.annotate(date_str, (row["lon"], row["lat"]),
                        xytext=(8, 6), textcoords="offset points",
                        fontsize=7, fontweight="bold", color="#333333",
                        path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                        zorder=7)

    # Mark peak intensity
    peak_idx = track_gdf["wind_kt"].idxmax()
    peak = track_gdf.iloc[peak_idx]
    ax.scatter(peak["lon"], peak["lat"], color=SS_COLORS["C4"], s=180,
               edgecolors="black", linewidths=1.5, zorder=8, marker="*")
    ax.annotate(f"PEAK\n{int(peak['wind_kt'])} kt / {int(peak['wind_kmh'])} km/h",
                (peak["lon"], peak["lat"]),
                xytext=(12, -20), textcoords="offset points",
                fontsize=8, fontweight="bold", color="#FF0000",
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                arrowprops=dict(arrowstyle="->", color="#FF0000", lw=1.2),
                zorder=9)

    # Label key locations
    locations = [
        (157.0, -9.43, "Honiara", "left"),
        (155.5, -7.5, "Choiseul", "center"),
        (157.5, -8.0, "Western\nProvince", "left"),
    ]
    for lon, lat, name, ha in locations:
        ax.annotate(name, (lon, lat), fontsize=9, fontweight="bold",
                    ha=ha, va="center", color="#333333",
                    path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                    zorder=7)

    # Draw gale-force wind radius at peak
    circle_gale = plt.Circle((peak["lon"], peak["lat"]),
                             1.5, fill=False, edgecolor="#FF0000",
                             linewidth=1.5, linestyle="--", alpha=0.6, zorder=4)
    ax.add_patch(circle_gale)
    ax.annotate("Hurricane-force\nwind radius",
                (peak["lon"] + 1.2, peak["lat"] + 0.8),
                fontsize=6.5, fontstyle="italic", color="#FF0000",
                path_effects=[pe.withStroke(linewidth=1.5, foreground="white")],
                zorder=7)

    # Extent — show Solomon Sea region including PNG eastern tip
    ax.set_xlim(150, 160)
    ax.set_ylim(-11.5, -5.5)

    # Grid
    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.5)
    ax.set_xlabel("Longitude (E)", fontsize=9)
    ax.set_ylabel("Latitude (S)", fontsize=9)
    ax.tick_params(labelsize=8)

    # Title
    ax.set_title(
        "Tropical Cyclone Maila -- Storm Track & Intensity\n"
        f"4-12 April 2026 | Peak: Category 4 ({int(peak['wind_kt'])} kt / "
        f"{int(peak['wind_kmh'])} km/h)",
        fontsize=13, fontweight="bold", pad=12,
    )

    # Legend
    used_cats = sorted(set(track_gdf["category"]),
                       key=lambda c: list(SS_COLORS.keys()).index(c))
    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=SS_COLORS[c],
               markeredgecolor="black", markersize=8, label=f"{c} - {SS_LABELS[c]}")
        for c in used_cats
    ]
    legend_handles.append(
        Line2D([0], [0], marker="*", color="w", markerfacecolor=SS_COLORS["C4"],
               markeredgecolor="black", markersize=12, label="Peak intensity")
    )
    ax.legend(handles=legend_handles, loc="upper right", fontsize=8,
              framealpha=0.9, title="Saffir-Simpson Scale", title_fontsize=8)

    # Attribution
    fig.text(0.5, 0.005,
             "GLIDE: TC-2026-000051-SLB | GDACS Event 1001268 | "
             "Prepared: 01 May 2026\n"
             "Track: GDACS/JTWC best-track (episode 19). "
             "Wind: 1-min sustained (JTWC).\n"
             "Boundaries: OCHA COD-AB (HDX). CRS: WGS84. "
             "For humanitarian situational awareness only.",
             ha="center", fontsize=6, color="#666666")

    out = OUTPUT_DIR / "maila_storm_track.png"
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  Saved: {out}")
    return out


def plot_affected_area_track(track_gdf):
    """Map 2: Affected provinces zoom with track overlay and wind radii."""
    fig, ax = plt.subplots(1, 1, figsize=(16, 10))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")

    # Plot PNG as context
    if PNG_ADM0.exists():
        png = gpd.read_file(PNG_ADM0)
        png.plot(ax=ax, color="#D7CCC8", edgecolor="#666666", linewidth=0.5, zorder=2)
        # Label PNG
        ax.annotate("PAPUA NEW GUINEA", (152, -7.0), fontsize=9,
                    fontweight="bold", ha="center", color="#5D4037", alpha=0.7,
                    path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                    zorder=3)

    # Province boundaries with affected highlighting
    AFFECTED_PROVINCES = {"Choiseul", "Western", "Rennell-Bell"}
    if SLB_ADM1.exists():
        adm1 = gpd.read_file(SLB_ADM1)
        # Non-affected in light grey
        non_affected = adm1[~adm1["ADM1_NAME"].isin(AFFECTED_PROVINCES)]
        affected = adm1[adm1["ADM1_NAME"].isin(AFFECTED_PROVINCES)]
        non_affected.plot(ax=ax, color="#F5F5F5", edgecolor="#999999",
                          linewidth=0.4, zorder=2)
        affected.plot(ax=ax, color="#FFCDD2", edgecolor="#333333",
                      linewidth=0.8, zorder=3)

    # Track line
    lats = track_gdf["lat"].values
    lons = track_gdf["lon"].values
    cats = track_gdf["category"].values

    for i in range(len(lats) - 1):
        color = SS_COLORS.get(cats[i], "#808080")
        ax.plot([lons[i], lons[i + 1]], [lats[i], lats[i + 1]],
                color=color, linewidth=4, solid_capstyle="round", zorder=5)

    for idx, row in track_gdf.iterrows():
        cat_color = SS_COLORS.get(row["category"], "#808080")
        ax.scatter(row["lon"], row["lat"], color=cat_color, s=30,
                   edgecolors="black", linewidths=0.4, zorder=6)

    # TS-force wind radius (34kt) at a few key points
    # Using avg of r34 quadrants as approximate radius in nm, convert to degrees
    for idx, row in track_gdf.iterrows():
        r34_avg = np.mean([row.get("r34_ne", 0), row.get("r34_se", 0),
                           row.get("r34_sw", 0), row.get("r34_nw", 0)])
        if r34_avg > 0 and "00:00Z" in row["datetime"]:
            # nm to degrees (approx at equator: 1 deg ~ 60 nm)
            radius_deg = r34_avg / 60.0
            circle = plt.Circle((row["lon"], row["lat"]),
                                radius_deg, fill=True, facecolor="#00B050",
                                edgecolor="#00B050", linewidth=0.8,
                                linestyle="--", alpha=0.08, zorder=2)
            ax.add_patch(circle)

    # Peak intensity star
    peak_idx = track_gdf["wind_kt"].idxmax()
    peak = track_gdf.iloc[peak_idx]
    ax.scatter(peak["lon"], peak["lat"], color=SS_COLORS["C4"], s=200,
               edgecolors="black", linewidths=1.5, zorder=8, marker="*")

    # Province labels
    if SLB_ADM1.exists():
        for _, row in affected.iterrows():
            centroid = row.geometry.centroid
            ax.annotate(row["ADM1_NAME"], (centroid.x, centroid.y),
                        fontsize=9, fontweight="bold", ha="center",
                        color="#B71C1C",
                        path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                        zorder=7)

    # Extent — focus on affected area including PNG eastern tip
    ax.set_xlim(150, 159)
    ax.set_ylim(-11.5, -5.5)

    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.4)
    ax.set_xlabel("Longitude (E)", fontsize=9)
    ax.set_ylabel("Latitude (S)", fontsize=9)
    ax.tick_params(labelsize=8)

    ax.set_title(
        "TC Maila -- Affected Provinces & Storm Track\n"
        "Solomon Islands | 4-12 April 2026 | Cat 4 at Peak",
        fontsize=12, fontweight="bold", pad=12,
    )

    # Legend
    legend_handles = [
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#FFCDD2",
               markeredgecolor="#333333", markersize=10, label="Affected provinces"),
        Line2D([0], [0], marker="*", color="w", markerfacecolor=SS_COLORS["C4"],
               markeredgecolor="black", markersize=12, label="Peak intensity (C4)"),
        Line2D([0], [0], linestyle="--", color="#00B050", linewidth=1.5,
               label="TS-force wind extent (34 kt)"),
    ]
    ax.legend(handles=legend_handles, loc="upper right", fontsize=8,
              framealpha=0.9)

    fig.text(0.5, 0.005,
             "GLIDE: TC-2026-000051-SLB | GDACS Event 1001268 | "
             "Track: JTWC best-track. Shaded: TS wind radius (34kt).\n"
             "Boundaries: OCHA COD-AB (HDX). "
             "For humanitarian situational awareness only.",
             ha="center", fontsize=6, color="#666666")

    out = OUTPUT_DIR / "maila_track_affected.png"
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  Saved: {out}")
    return out


def main():
    print("Generating TC Maila track maps...")
    print(f"  Source: GDACS Event 1001268 / Episode 19 (JTWC)")

    if not TRACK_CSV.exists():
        print(f"  ERROR: Track CSV not found: {TRACK_CSV}")
        print("  Run scripts/_build_maila_track.py first.")
        return

    track_gdf = build_track_gdf()
    print(f"  Loaded {len(track_gdf)} track points")
    print(f"  Peak: {track_gdf['wind_kmh'].max()} km/h "
          f"({track_gdf['wind_kt'].max()} kt) = "
          f"{track_gdf['category'][track_gdf['wind_kt'].idxmax()]}")

    plot_regional_track(track_gdf)
    plot_affected_area_track(track_gdf)
    print("Done.")


if __name__ == "__main__":
    main()
