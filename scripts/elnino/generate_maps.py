"""Generate maps for El Niño OCHA ROAP analysis.

Produces:
- Regional risk choropleth (all ROAP-21 countries colored by composite score)
- Country-level risk maps (per-country with admin1 boundaries)

Usage:
    python scripts/elnino/generate_maps.py                 # All maps
    python scripts/elnino/generate_maps.py --regional      # Regional overview only
    python scripts/elnino/generate_maps.py --country PHL   # Single country

Outputs:
    output/elnino/asia-pacific/maps/regional_risk_overview.png
    output/elnino/asia-pacific/maps/country/{ISO3}_risk.png
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
from elnino.core import (
    DATA_DIR,
    OUTPUT_DIR,
    ROAP_COUNTRIES,
    PACIFIC_COUNTRIES,
)

COD_DIR = DATA_DIR / "asia-pacific" / "cod_ab"
SCORES_PATH = OUTPUT_DIR / "asia-pacific" / "data" / "country_scores.json"
MAPS_DIR = OUTPUT_DIR / "asia-pacific" / "maps"
COUNTRY_MAPS_DIR = MAPS_DIR / "country"

# OCHA brand colors
OCHA_BLUE = "#009EDB"
RISK_CMAP_COLORS = ["#2ecc71", "#f1c40f", "#e67e22", "#e74c3c", "#8e44ad"]
RISK_LABELS = ["Low", "Moderate", "High", "Very High", "Critical"]
RISK_BOUNDS = [0, 2.0, 4.0, 6.0, 8.0, 10.0]

# Map extent for Asia-Pacific region
ASIA_PACIFIC_BOUNDS = {
    "minx": 60,
    "maxx": 180,
    "miny": -15,
    "maxy": 55,
}


def _lazy_imports():
    """Lazy import heavy geospatial libraries."""
    import geopandas as gpd
    import matplotlib.pyplot as plt
    import matplotlib.colors as mcolors
    import numpy as np

    return gpd, plt, mcolors, np


def load_scores() -> dict:
    """Load country risk scores."""
    if not SCORES_PATH.exists():
        raise FileNotFoundError(
            f"Country scores not found at {SCORES_PATH}.\n"
            "Run: python scripts/elnino/score_countries.py"
        )
    with open(SCORES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def find_adm0_shapefile(iso3: str) -> Path | None:
    """Find the admin-0 boundary file for a country in COD directory.

    Supports .shp and .geojson formats.
    """
    country_dir = COD_DIR / iso3
    if not country_dir.exists():
        return None
    # Try common naming patterns for admin-0 boundaries (shp first, then geojson)
    for ext in ["shp", "geojson"]:
        for pattern in [f"*adm0*.{ext}", f"*admin0*.{ext}", f"*adm_0*.{ext}"]:
            matches = sorted(country_dir.glob(pattern))
            if matches:
                # Prefer non-singlepart versions (fewer features)
                for m in matches:
                    if "singlepart" not in m.stem.lower():
                        return m
                return matches[0]
    # Fallback: any boundary-like shapefile
    for shp in country_dir.glob("*.shp"):
        stem = shp.stem.lower()
        if ("admbnda" in stem or "polbnda" in stem) and "adm0" in stem:
            return shp
    return None


def find_adm1_shapefile(iso3: str) -> Path | None:
    """Find the admin-1 boundary file for a country in COD directory.

    Supports .shp and .geojson formats.
    """
    country_dir = COD_DIR / iso3
    if not country_dir.exists():
        return None
    for ext in ["shp", "geojson"]:
        for pattern in [f"*adm1*.{ext}", f"*admin1*.{ext}", f"*adm_1*.{ext}"]:
            matches = sorted(country_dir.glob(pattern))
            if matches:
                return matches[0]
    return None


def load_regional_boundaries():
    """Load and merge admin-0 boundaries for all countries with scores."""
    gpd, _, _, _ = _lazy_imports()
    from shapely.ops import unary_union

    all_countries = {**ROAP_COUNTRIES, **PACIFIC_COUNTRIES}
    gdfs = []

    for iso3 in all_countries:
        shp = find_adm0_shapefile(iso3)
        if shp is None:
            continue
        try:
            gdf = gpd.read_file(shp, columns=[])  # Only geometry, no attributes
            # Normalize CRS to WGS 84 (EPSG:4326)
            if gdf.crs and not gdf.crs.equals("EPSG:4326"):
                gdf = gdf.to_crs("EPSG:4326")
            # Fast union: simplify first (0.01° ≈ 1km at equator — fine for regional)
            geom = unary_union(gdf.geometry.simplify(0.01))
            row = gpd.GeoDataFrame(
                [{"iso3": iso3, "name": all_countries[iso3], "geometry": geom}],
                crs="EPSG:4326",
            )
            gdfs.append(row)
        except Exception:
            continue

    if not gdfs:
        raise RuntimeError("No boundary shapefiles could be loaded.")

    import pandas as pd

    merged = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), crs="EPSG:4326")
    return merged


def generate_regional_risk_map(scores_data: dict, output_path: Path | None = None) -> Path:
    """Generate regional choropleth map colored by composite risk score.

    Returns path to the generated PNG.
    """
    gpd, plt, mcolors, np = _lazy_imports()
    from matplotlib.patches import Patch

    scores = scores_data["scores"]
    boundaries = load_regional_boundaries()

    # Merge scores into geodataframe
    boundaries["score"] = boundaries["iso3"].map(
        lambda x: scores.get(x, {}).get("composite_score", 0)
    )
    boundaries["priority"] = boundaries["iso3"].map(
        lambda x: scores.get(x, {}).get("priority", "none")
    )

    # Create figure
    fig, ax = plt.subplots(1, 1, figsize=(16, 10))

    # Custom colormap from risk bounds
    cmap = mcolors.ListedColormap(RISK_CMAP_COLORS)
    norm = mcolors.BoundaryNorm(RISK_BOUNDS, cmap.N)

    # Plot choropleth
    boundaries.plot(
        column="score",
        ax=ax,
        cmap=cmap,
        norm=norm,
        edgecolor="white",
        linewidth=0.5,
        legend=False,
        missing_kwds={"color": "lightgrey", "edgecolor": "white", "linewidth": 0.5},
    )

    # Set map extent
    ax.set_xlim(ASIA_PACIFIC_BOUNDS["minx"], ASIA_PACIFIC_BOUNDS["maxx"])
    ax.set_ylim(ASIA_PACIFIC_BOUNDS["miny"], ASIA_PACIFIC_BOUNDS["maxy"])

    # Add country labels for scored countries
    for _, row in boundaries.iterrows():
        if row["score"] > 0:
            centroid = row.geometry.centroid
            ax.annotate(
                row["iso3"],
                xy=(centroid.x, centroid.y),
                fontsize=6,
                ha="center",
                va="center",
                color="black",
                fontweight="bold",
            )

    # Legend
    legend_patches = [
        Patch(facecolor=c, edgecolor="white", label=f"{RISK_LABELS[i]} ({RISK_BOUNDS[i]:.0f}-{RISK_BOUNDS[i+1]:.0f})")
        for i, c in enumerate(RISK_CMAP_COLORS)
    ]
    ax.legend(
        handles=legend_patches,
        loc="lower left",
        title="El Niño Risk Level",
        fontsize=8,
        title_fontsize=9,
        framealpha=0.9,
    )

    # Title and styling
    ax.set_title(
        "El Niño Composite Risk — OCHA ROAP Asia-Pacific",
        fontsize=14,
        fontweight="bold",
        color=OCHA_BLUE,
        pad=15,
    )
    ax.set_xlabel("Longitude", fontsize=8)
    ax.set_ylabel("Latitude", fontsize=8)
    ax.tick_params(labelsize=7)

    # Grid
    ax.grid(True, alpha=0.2, linestyle="--")

    # Source note
    fig.text(
        0.5, 0.02,
        "Source: INFORM Risk Index, NOAA ENSO data, World Bank | Generated by A-A-Tools",
        ha="center", fontsize=7, style="italic", color="grey",
    )

    plt.tight_layout(rect=[0, 0.03, 1, 1])

    if output_path is None:
        output_path = MAPS_DIR / "regional_risk_overview.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_country_risk_map(
    iso3: str, scores_data: dict, output_path: Path | None = None
) -> Path | None:
    """Generate a single country risk map with admin-1 boundaries.

    Returns path to the generated PNG, or None if no shapefile found.
    """
    gpd, plt, mcolors, np = _lazy_imports()

    adm0_shp = find_adm0_shapefile(iso3)
    if adm0_shp is None:
        return None

    score_info = scores_data["scores"].get(iso3)
    if score_info is None:
        return None

    # Load boundaries
    adm0 = gpd.read_file(adm0_shp)
    if adm0.crs and not adm0.crs.equals("EPSG:4326"):
        adm0 = adm0.to_crs("EPSG:4326")
    adm1_shp = find_adm1_shapefile(iso3)
    adm1 = gpd.read_file(adm1_shp) if adm1_shp else None
    if adm1 is not None and adm1.crs and not adm1.crs.equals("EPSG:4326"):
        adm1 = adm1.to_crs("EPSG:4326")

    # Determine risk color
    score = score_info["composite_score"]
    for i, (lo, hi) in enumerate(zip(RISK_BOUNDS[:-1], RISK_BOUNDS[1:])):
        if lo <= score < hi:
            fill_color = RISK_CMAP_COLORS[i]
            risk_label = RISK_LABELS[i]
            break
    else:
        fill_color = RISK_CMAP_COLORS[-1]
        risk_label = RISK_LABELS[-1]

    # Create figure
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))

    # Plot admin-0 filled
    adm0.plot(ax=ax, color=fill_color, edgecolor="black", linewidth=1.0, alpha=0.5)

    # Overlay admin-1 boundaries if available
    if adm1 is not None:
        adm1.plot(ax=ax, facecolor="none", edgecolor="grey", linewidth=0.3)

    # Title
    country_name = score_info["name"]
    ax.set_title(
        f"{country_name} ({iso3}) — El Niño Risk: {risk_label} ({score:.1f}/10)",
        fontsize=12,
        fontweight="bold",
        color=OCHA_BLUE,
        pad=10,
    )

    # Component breakdown annotation
    comps = score_info["components"]
    info_text = (
        f"INFORM: {comps['inform_risk']:.1f}  |  "
        f"Exposure: {comps['elnino_exposure']:.1f}  |  "
        f"Ag Dep: {comps['agricultural_dependence']:.1f}  |  "
        f"Historical: {comps['historical_impact']:.1f}"
    )
    ax.set_xlabel(info_text, fontsize=8, color="grey")
    ax.tick_params(labelsize=7)
    ax.grid(True, alpha=0.15, linestyle="--")

    plt.tight_layout()

    if output_path is None:
        output_path = COUNTRY_MAPS_DIR / f"{iso3}_risk.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=120, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return output_path


def generate_all_maps() -> dict:
    """Generate all maps. Returns summary dict."""
    scores_data = load_scores()
    results = {"regional": None, "countries": {}}

    # Regional map
    print("Generating regional risk overview map...")
    try:
        path = generate_regional_risk_map(scores_data)
        results["regional"] = str(path)
        print(f"  [OK] {path.name}")
    except Exception as e:
        print(f"  [FAIL] Regional map: {e}")

    # Country maps
    print(f"Generating country risk maps...")
    all_countries = {**ROAP_COUNTRIES, **PACIFIC_COUNTRIES}
    for iso3 in sorted(all_countries):
        if iso3 not in scores_data["scores"]:
            continue
        try:
            path = generate_country_risk_map(iso3, scores_data)
            if path:
                results["countries"][iso3] = str(path)
                print(f"  [OK] {iso3}")
            else:
                print(f"  - {iso3} (no shapefile)")
        except Exception as e:
            print(f"  [FAIL] {iso3}: {e}")

    total = len(results["countries"]) + (1 if results["regional"] else 0)
    print(f"\nDone: {total} maps generated in {MAPS_DIR}")
    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate El Niño risk maps")
    parser.add_argument("--regional", action="store_true", help="Regional overview only")
    parser.add_argument("--country", type=str, help="Single country ISO3 code")
    args = parser.parse_args()

    scores_data = load_scores()

    if args.regional:
        path = generate_regional_risk_map(scores_data)
        print(f"Generated: {path}")
    elif args.country:
        iso3 = args.country.upper()
        path = generate_country_risk_map(iso3, scores_data)
        if path:
            print(f"Generated: {path}")
        else:
            print(f"No shapefile found for {iso3}")
            sys.exit(1)
    else:
        generate_all_maps()


if __name__ == "__main__":
    main()
