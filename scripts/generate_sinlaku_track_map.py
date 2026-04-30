"""Generate Typhoon Sinlaku storm track map with affected-area overlay.

Outputs:
  - output/maps/typhoon-sinlaku/sinlaku_storm_track.png   (regional track view)
  - output/maps/typhoon-sinlaku/sinlaku_track_chuuk.png   (Chuuk zoom with severity)

Track data source:
  - GDACS Event 1001270 / Episode 16 (JTWC best-track via all_inpData.txt)
  - https://www.gdacs.org/report.aspx?eventid=1001270&episodeid=16&eventtype=TC
"""

from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Circle
from shapely.geometry import Point, LineString

# ── Paths (new structure, with fallback to legacy) ──
BASE_DIR = Path(__file__).resolve().parent.parent
BOUNDARY_DIR = BASE_DIR / "data" / "boundaries"
CHUUK_SHP = BOUNDARY_DIR / "fsm" / "adm2" / "fsm_admbnda_adm2.shp"
if not CHUUK_SHP.exists():
    CHUUK_SHP = BOUNDARY_DIR / "sinlaku-chuuk" / "fsm_admbnda_adm2.shp"
FSM_ADM0 = BOUNDARY_DIR / "fsm" / "fsm_adm0.geojson"
if not FSM_ADM0.exists():
    FSM_ADM0 = BOUNDARY_DIR / "sinlaku" / "fsm_adm0.geojson"
FSM_ADM1 = BOUNDARY_DIR / "fsm" / "fsm_adm1.geojson"
if not FSM_ADM1.exists():
    FSM_ADM1 = BOUNDARY_DIR / "sinlaku" / "fsm_adm1.geojson"
GUM_ADM0 = BOUNDARY_DIR / "fsm" / "gum_adm0.geojson"
if not GUM_ADM0.exists():
    GUM_ADM0 = BOUNDARY_DIR / "sinlaku" / "gum_adm0.geojson"
MNP_ADM0 = BOUNDARY_DIR / "fsm" / "mnp_adm0.geojson"
if not MNP_ADM0.exists():
    MNP_ADM0 = BOUNDARY_DIR / "sinlaku" / "mnp_adm0.geojson"
OUTPUT_DIR = BASE_DIR / "output" / "sinlaku-fsm" / "maps" / "track"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TRACK_CSV = BASE_DIR / "data" / "events" / "sinlaku-fsm" / "track" / "sinlaku_track.csv"
if not TRACK_CSV.exists():
    TRACK_CSV = BASE_DIR / "data" / "severity" / "sinlaku_track.csv"

# ── Saffir-Simpson colors ──
SS_COLORS = {
    "TD": "#5B9BD5",   # Tropical Depression — blue
    "TS": "#00B050",   # Tropical Storm — green
    "C1": "#FFFF00",   # Category 1 — yellow
    "C2": "#FFC000",   # Category 2 — orange-yellow
    "C3": "#FF6600",   # Category 3 — orange
    "C4": "#FF0000",   # Category 4 — red
    "C5": "#CC00CC",   # Category 5 — magenta
    "EX": "#808080",   # Extratropical — grey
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

# ── Severity colours for Chuuk overlay ──
SEVERITY_COLORS = {
    0: "#D5D5D5",
    3: "#FFB74D",
    4: "#FF8A65",
    5: "#E65100",
}
SEVERITY_LABELS = {
    0: "Phase 0 – Not classified",
    3: "Phase 3 – Moderate impact",
    4: "Phase 4 – High impact",
    5: "Phase 5 – Extreme impact / critical conditions",
}

# ── Municipality severity assignments (from final SA) ──
MUNICIPALITY_SEVERITY = {
    "Weno": 5, "PiisPenau": 4, "Fono": 4, "Tonoas": 5,
    "Fefen": 4, "Siis": 4, "Uman": 5, "Parem": 5,
    "Eot": 4, "Udot": 4, "Romanum": 4, "Fanapanges": 5,
    "Wonei": 4, "Paata": 4, "Tol": 4, "Polle": 4,
    "Nema": 3, "Losap": 3, "PiisEmwar": 3, "Namoluk": 3,
    "Ettal": 3, "Lekinoch": 3, "Oneop": 3, "Satowan": 3,
    "Kuttu": 3, "Moch": 3, "Ta": 3,
    "Houk": 3, "Polowat": 4, "Pollap": 3, "Tamatam": 5,
    "Makur": 3, "Onoun": 5, "Onou": 3, "Unanu": 3,
    "Piherech": 5, "Nomwin": 3, "Fananu": 5, "Ruo": 3, "Murillo": 3,
}


def wind_kt_to_category(kt):
    """Convert 1-minute max sustained wind (knots) to Saffir-Simpson category key."""
    if kt >= 137:
        return "C5"
    elif kt >= 113:
        return "C4"
    elif kt >= 96:
        return "C3"
    elif kt >= 83:
        return "C2"
    elif kt >= 64:
        return "C1"
    elif kt >= 34:
        return "TS"
    else:
        return "TD"


def build_track_gdf():
    """Build a GeoDataFrame from the authoritative track CSV (GDACS/JTWC)."""
    df = pd.read_csv(TRACK_CSV)
    points = [Point(lo, la) for la, lo in zip(df["lat"], df["lon"])]
    gdf = gpd.GeoDataFrame(df, geometry=points, crs="EPSG:4326")
    return gdf


def plot_regional_track(track_gdf):
    """Map 1: Regional view showing full track from formation to extratropical."""
    fig, ax = plt.subplots(1, 1, figsize=(18, 12))
    fig.patch.set_facecolor("white")

    # Ocean background
    ax.set_facecolor("#D6EAF8")

    # Load and plot boundaries
    for geoj, color, lw, label in [
        (GUM_ADM0, "#C8C8C8", 0.8, "Guam"),
        (MNP_ADM0, "#C8C8C8", 0.8, "CNMI"),
        (FSM_ADM0, "#C8C8C8", 0.8, "FSM"),
    ]:
        if geoj.exists():
            gdf = gpd.read_file(geoj)
            gdf.plot(ax=ax, color="#E8DCC8", edgecolor="#666666", linewidth=lw)

    # Also plot Chuuk ADM2 in light fill
    if CHUUK_SHP.exists():
        chuuk = gpd.read_file(CHUUK_SHP)
        chuuk = chuuk[chuuk["ADM1NAME"] == "Chuuk"]
        chuuk.plot(ax=ax, color="#E8DCC8", edgecolor="#888888", linewidth=0.3)

    # Plot track line segments colored by category
    lats = track_gdf["lat"].values
    lons = track_gdf["lon"].values
    cats = track_gdf["category"].values
    winds = track_gdf["wind_kt"].values

    for i in range(len(lats) - 1):
        color = SS_COLORS.get(cats[i], "#808080")
        ax.plot([lons[i], lons[i+1]], [lats[i], lats[i+1]],
                color=color, linewidth=3, solid_capstyle="round", zorder=5)

    # Plot track points — larger dots every 00Z
    for i, row in track_gdf.iterrows():
        cat_color = SS_COLORS.get(row["category"], "#808080")
        is_00z = "00Z" in row["datetime"]
        size = 50 if is_00z else 15
        marker = "o"
        ax.scatter(row["lon"], row["lat"], color=cat_color, s=size,
                   edgecolors="black", linewidths=0.5, zorder=6, marker=marker)

    # Date labels at 00Z positions
    txt_style = dict(fontsize=7, fontweight="bold", color="#333333",
                     path_effects=[pe.withStroke(linewidth=2, foreground="white")])
    date_positions = []
    for i, row in track_gdf.iterrows():
        if "00Z" in row["datetime"]:
            date_str = row["datetime"][:10].replace("2026-", "")  # "04-08"
            # Avoid overlap
            ax.annotate(date_str, (row["lon"], row["lat"]),
                        xytext=(8, 5), textcoords="offset points",
                        fontsize=6.5, fontweight="bold", color="#333333",
                        path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                        zorder=7)

    # Mark peak intensity
    peak_idx = track_gdf["wind_kt"].idxmax()
    peak = track_gdf.iloc[peak_idx]
    ax.scatter(peak["lon"], peak["lat"], color=SS_COLORS["C5"], s=150,
               edgecolors="black", linewidths=1.5, zorder=8, marker="*")
    ax.annotate(f"PEAK\n{int(peak['wind_kt'])} kt / {int(peak['wind_kmh'])} km/h",
                (peak["lon"], peak["lat"]),
                xytext=(-55, -25), textcoords="offset points",
                fontsize=7.5, fontweight="bold", color="#CC00CC",
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                arrowprops=dict(arrowstyle="->", color="#CC00CC", lw=1.2),
                zorder=9)

    # Mark Saipan landfall
    landfall = track_gdf[track_gdf["datetime"].str.contains("04-14 18Z")].iloc[0]
    ax.annotate(f"Landfall Tinian/Saipan\n{landfall['category']} ({int(landfall['wind_kt'])} kt)",
                (landfall["lon"], landfall["lat"]),
                xytext=(25, 25), textcoords="offset points",
                fontsize=7.5, fontweight="bold", color="#FF0000",
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                arrowprops=dict(arrowstyle="->", color="#FF0000", lw=1.2),
                zorder=9)

    # Label key locations
    locations = [
        (151.85, 7.45, "Chuuk\nLagoon", "left"),
        (144.79, 13.44, "Guam", "right"),
        (145.75, 15.19, "Saipan", "left"),
        (145.63, 14.95, "Tinian", "left"),
        (145.22, 14.15, "Rota", "right"),
    ]
    for lon, lat, name, ha in locations:
        ax.annotate(name, (lon, lat), fontsize=8, fontweight="bold",
                    ha=ha, va="center", color="#333333",
                    path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                    zorder=7)

    # Draw approximate tropical storm wind radius circle at Chuuk closest approach
    # On ~Apr 10 the storm was at ~7°N 148°E as a TS (55 kt)
    # TS-force wind radius ~150 nm ≈ ~2.5° for an expanding system
    closest_chuuk = track_gdf[track_gdf["datetime"] == "2026-04-10 12Z"].iloc[0]
    circle_ts = plt.Circle((closest_chuuk["lon"], closest_chuuk["lat"]),
                           2.5, fill=False, edgecolor="#00B050",
                           linewidth=1.5, linestyle="--", alpha=0.7, zorder=4)
    ax.add_patch(circle_ts)
    ax.annotate("TS-force\nwind radius\n~150 nm",
                (closest_chuuk["lon"] + 1.8, closest_chuuk["lat"] + 1.8),
                fontsize=6.5, fontstyle="italic", color="#00B050",
                path_effects=[pe.withStroke(linewidth=1.5, foreground="white")],
                zorder=7)

    # Extent
    ax.set_xlim(142, 165)
    ax.set_ylim(3, 32)

    # Grid
    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.5)
    ax.set_xlabel("Longitude (°E)", fontsize=9)
    ax.set_ylabel("Latitude (°N)", fontsize=9)
    ax.tick_params(labelsize=8)

    # Title
    ax.set_title("Typhoon Sinlaku (04W) — Storm Track & Intensity\n"
                 "9–17 April 2026 | Peak: Cat 5 Super Typhoon (155 kt / 287 km/h)",
                 fontsize=13, fontweight="bold", pad=12)

    # Legend — Saffir-Simpson categories
    used_cats = sorted(set(track_gdf["category"]),
                       key=lambda c: list(SS_COLORS.keys()).index(c))
    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=SS_COLORS[c],
               markeredgecolor="black", markersize=8, label=f"{c} — {SS_LABELS[c]}")
        for c in used_cats
    ]
    legend_handles.append(
        Line2D([0], [0], marker="*", color="w", markerfacecolor=SS_COLORS["C5"],
               markeredgecolor="black", markersize=12, label="Peak intensity")
    )
    legend_handles.append(
        Line2D([0], [0], linestyle="--", color="#00B050", linewidth=1.5,
               label="TS-force wind radius (~150 nm)")
    )
    ax.legend(handles=legend_handles, loc="upper left", fontsize=7.5,
              framealpha=0.9, title="Saffir-Simpson Scale", title_fontsize=8)

    # Attribution
    fig.text(0.5, 0.005,
             "GLIDE: TC-2026-000050-FSM | GDACS Event 1001270 | Prepared: 22 Apr 2026\n"
             "Track: GDACS/JTWC best-track (all_inpData.txt, episode 16). Wind: 1-min sustained (JTWC).\n"
             "Boundaries: OCHA COD-AB (HDX). CRS: WGS84. For humanitarian situational awareness only.",
             ha="center", fontsize=6, color="#666666")

    out = OUTPUT_DIR / "sinlaku_storm_track.png"
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out}")


def plot_chuuk_track_overlay(track_gdf):
    """Map 2: Chuuk zoom showing track passing through with severity markers."""
    fig, ax = plt.subplots(1, 1, figsize=(18, 11))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")

    # Load Chuuk municipalities
    chuuk = gpd.read_file(CHUUK_SHP)
    chuuk = chuuk[chuuk["ADM1NAME"] == "Chuuk"].copy()
    chuuk["severity"] = chuuk["ADM2_NAME"].map(MUNICIPALITY_SEVERITY).fillna(0).astype(int)

    # Plot municipality polygons (tiny but visible as dots)
    for sev, color in SEVERITY_COLORS.items():
        subset = chuuk[chuuk["severity"] == sev]
        if not subset.empty:
            subset.plot(ax=ax, color=color, edgecolor="#444444", linewidth=0.5, zorder=3)

    # Plot larger severity-colored circles at centroids so islands are visible
    for _, row in chuuk.iterrows():
        centroid = row.geometry.centroid
        sev = row["severity"]
        color = SEVERITY_COLORS.get(sev, "#D5D5D5")
        size = 80 if sev == 5 else 50 if sev == 4 else 35
        ax.scatter(centroid.x, centroid.y, color=color, s=size,
                   edgecolors="#333333", linewidths=0.7, zorder=6, marker="o")

    # TS-force wind radius at closest approach to Chuuk (Apr 10, 12Z)
    closest = track_gdf[track_gdf["datetime"] == "2026-04-10 12Z"].iloc[0]
    circle_ts = plt.Circle((closest["lon"], closest["lat"]),
                           2.5, fill=True, facecolor="#00B050",
                           edgecolor="#00B050", linewidth=1.5,
                           linestyle="--", alpha=0.06, zorder=2)
    ax.add_patch(circle_ts)
    circle_ts_line = plt.Circle((closest["lon"], closest["lat"]),
                                2.5, fill=False, edgecolor="#00B050",
                                linewidth=1.8, linestyle="--", alpha=0.6, zorder=4)
    ax.add_patch(circle_ts_line)

    # Gale-force wind radius (~250 nm for a large system approaching typhoon)
    circle_gale = plt.Circle((closest["lon"], closest["lat"]),
                              4.2, fill=False, edgecolor="#00B050",
                              linewidth=1.0, linestyle=":", alpha=0.4, zorder=4)
    ax.add_patch(circle_gale)

    # Plot track segments through the Chuuk area
    # Filter to just positions within the map extent
    track_visible = track_gdf[
        (track_gdf["lon"] >= 145.5) & (track_gdf["lon"] <= 156) &
        (track_gdf["lat"] >= 4) & (track_gdf["lat"] <= 11)
    ]
    lats = track_gdf["lat"].values
    lons = track_gdf["lon"].values
    cats = track_gdf["category"].values

    for i in range(len(lats) - 1):
        # Only draw segments within or entering the view
        if (min(lons[i], lons[i+1]) <= 156 and max(lats[i], lats[i+1]) >= 4 and
                min(lats[i], lats[i+1]) <= 11):
            color = SS_COLORS.get(cats[i], "#808080")
            ax.plot([lons[i], lons[i+1]], [lats[i], lats[i+1]],
                    color=color, linewidth=4, solid_capstyle="round", zorder=5,
                    path_effects=[pe.withStroke(linewidth=6, foreground="white")])

    # Track points within view
    for i, row in track_visible.iterrows():
        cat_color = SS_COLORS.get(row["category"], "#808080")
        is_00z = "00Z" in row["datetime"]
        size = 80 if is_00z else 25
        ax.scatter(row["lon"], row["lat"], color=cat_color, s=size,
                   edgecolors="black", linewidths=0.6, zorder=7)

    # Date labels at 00Z within view
    for i, row in track_visible.iterrows():
        if "00Z" in row["datetime"]:
            short = row["datetime"][5:10]
            kt = int(row["wind_kt"])
            cat = row["category"]
            ax.annotate(f"{short}\n{kt}kt ({cat})",
                        (row["lon"], row["lat"]),
                        xytext=(-50, -10), textcoords="offset points",
                        fontsize=7.5, fontweight="bold", color="#333333",
                        path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
                        zorder=8)

    # Label key municipality clusters
    region_labels = [
        (151.85, 7.45, "CHUUK\nLAGOON", 10),
        (149.8, 7.3, "Pattiw\n(NW)", 8),
        (150.3, 8.7, "Namonuito\n(NW)", 8),
        (152.3, 8.5, "Hall\n(NW)", 8),
        (153.5, 5.8, "Mortlocks", 8),
    ]
    for lon, lat, label, fs in region_labels:
        ax.annotate(label, (lon, lat), fontsize=fs, fontweight="bold",
                    ha="center", va="center", color="#333333",
                    path_effects=[pe.withStroke(linewidth=3, foreground="white")],
                    zorder=9)

    # Label Phase 5 hotspot municipalities
    phase5_names = {"Weno", "Tonoas", "Uman", "Parem", "Fanapanges",
                    "Fananu", "Piherech", "Tamatam", "Onoun"}
    phase5 = chuuk[chuuk["ADM2_NAME"].isin(phase5_names)]
    for _, row in phase5.iterrows():
        centroid = row.geometry.centroid
        name = row["ADM2_NAME"]
        ax.annotate(name, (centroid.x, centroid.y),
                    fontsize=6.5, fontweight="bold", color="white",
                    ha="center", va="bottom",
                    xytext=(0, 5), textcoords="offset points",
                    path_effects=[pe.withStroke(linewidth=2.5, foreground="#8B0000")],
                    zorder=10)

    # Extent — widen to show full wind-radius circles + all municipalities
    ax.set_xlim(143.0, 156.0)
    ax.set_ylim(2.0, 11.5)

    # Grid
    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.5)
    ax.set_xlabel("Longitude (°E)", fontsize=9)
    ax.set_ylabel("Latitude (°N)", fontsize=9)
    ax.tick_params(labelsize=8)

    # Title
    ax.set_title("Typhoon Sinlaku Track & Chuuk State Severity Overlay\n"
                 "Storm formed NE of Chuuk (9 Apr) — TS-force winds affected state (10–11 Apr)",
                 fontsize=13, fontweight="bold", pad=12)

    # Legend — combined severity + track
    sev_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=SEVERITY_COLORS[s],
               markeredgecolor="#333333", markersize=9,
               label=SEVERITY_LABELS[s])
        for s in [5, 4, 3]
    ]
    sev_handles.append(Line2D([0], [0], color="none", label=""))  # spacer
    sev_handles.append(
        Line2D([0], [0], linestyle="--", color="#00B050", linewidth=1.5,
               label="TS-force wind radius (~150 nm)")
    )
    sev_handles.append(
        Line2D([0], [0], linestyle=":", color="#00B050", linewidth=1.0,
               label="Gale-force wind radius (~250 nm)")
    )
    for c in ["TD", "TS", "C1", "C2", "C3", "C4"]:
        if c in set(track_visible["category"]):
            sev_handles.append(
                Line2D([0], [0], marker="o", color=SS_COLORS[c],
                       markerfacecolor=SS_COLORS[c], markeredgecolor="black",
                       markersize=7, linewidth=2.5,
                       label=f"Track: {SS_LABELS[c]}")
            )
    ax.legend(handles=sev_handles, loc="lower left", fontsize=7,
              framealpha=0.9, title="Severity / Track", title_fontsize=8)

    # Attribution
    fig.text(0.5, 0.005,
             "GLIDE: TC-2026-000050-FSM | GDACS Event 1001270 | Prepared: 22 Apr 2026 | ~34,000 affected | 4 fatalities | ~100 displaced\n"
             "Track: GDACS/JTWC best-track (episode 16). Severity: CDEOC SitRep No. 4 (15 Apr), IFRC Field Reports #1 (16 Apr) & #2 (19 Apr), SA VF (21 Apr).\n"
             "Boundaries: OCHA COD-AB FSM ADM2 (HDX). Population: COD-PS FSM (HDX). CRS: WGS84. For humanitarian situational awareness only.",
             ha="center", fontsize=5.5, color="#666666")

    out = OUTPUT_DIR / "sinlaku_track_chuuk.png"
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out}")


def main():
    track_gdf = build_track_gdf()
    print(f"Track: {len(track_gdf)} positions, "
          f"{track_gdf['datetime'].iloc[0]} → {track_gdf['datetime'].iloc[-1]}")

    plot_regional_track(track_gdf)
    plot_chuuk_track_overlay(track_gdf)


if __name__ == "__main__":
    main()
