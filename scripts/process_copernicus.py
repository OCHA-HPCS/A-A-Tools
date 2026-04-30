#!/usr/bin/env python3
"""Process Copernicus Emergency Management Service (EMS) satellite damage data.

Reads shapefiles from data/events/{slug}/sat-imagery/, performs spatial joins
with admin boundaries, and exports formatted CSV, GeoJSON, and summary JSON
for mapping and future IDA module integration.

Usage:
    python scripts/process_copernicus.py
"""

import json
import os
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
SLUG = "sinlaku-fsm"
SAT_DIR = ROOT / "data" / "events" / SLUG / "sat-imagery"
SHP_DIR = SAT_DIR / "chuuk_evnt_dmg_pt_s0_copernicus_pp"
OUT_DIR = SAT_DIR / "processed"
BOUNDARY_DIR = ROOT / "data" / "boundaries" / "fsm"
POP_CSV = BOUNDARY_DIR / "fsm_population_adm2.csv"

# Shapefile basenames
SHP_BUILTUP = SHP_DIR / "chuuk_evnt_dmg_pt_s0_copernicus_pp_builtup.shp"
SHP_TRANSPORT = SHP_DIR / "chuuk_evnt_dmg_ln_s0_copernicus_pp_transport.shp"
SHP_OBSERVED = SHP_DIR / "chuuk_evnt_dmg_py_s0_copernicus_pp_observedarea.shp"


# ---------------------------------------------------------------------------
# Column name mappings (Copernicus EMS → clean names)
# ---------------------------------------------------------------------------
BUILTUP_RENAME = {
    "obj_type": "object_type",
    "simplified": "object_category",
    "damage_gra": "damage_grade",
    "det_method": "detection_method",
    "or_src_id": "origin_source_id",
    "dmg_src_id": "damage_source_id",
    "cd_value": "cd_value",
    "notation": "notation",
    "name": "name",
    "info": "info",
}

OBSERVED_RENAME = {
    "event_type": "event_type",
    "obj_desc": "observation_type",
    "det_method": "detection_method",
    "notation": "notation",
    "dmg_src_id": "damage_source_id",
    "area": "area_hectares",
}

# Damage grade ordering for severity alignment
DAMAGE_ORDER = ["Destroyed", "Damaged", "Possibly damaged"]


def load_builtup():
    """Load and clean builtup damage points."""
    gdf = gpd.read_file(SHP_BUILTUP)
    gdf = gdf.rename(columns=BUILTUP_RENAME)
    gdf["latitude"] = gdf.geometry.y
    gdf["longitude"] = gdf.geometry.x
    return gdf


def load_transport():
    """Load transport (road) damage lines."""
    gdf = gpd.read_file(SHP_TRANSPORT)
    # Compute length in metres (approximate via UTM)
    gdf_utm = gdf.to_crs(epsg=32656)  # UTM 56N covers Chuuk
    gdf["length_m"] = gdf_utm.geometry.length
    return gdf


def load_observed():
    """Load observed-area polygons."""
    gdf = gpd.read_file(SHP_OBSERVED)
    gdf = gdf.rename(columns=OBSERVED_RENAME)
    return gdf


def spatial_join_admin(gdf_points):
    """Join builtup points to ADM1 boundary to confirm state."""
    adm1 = gpd.read_file(BOUNDARY_DIR / "fsm_admbnda_adm1.shp")
    adm1 = adm1[["ADM1_PCODE", "ADM1NAME", "geometry"]]
    joined = gpd.sjoin(gdf_points, adm1, how="left", predicate="within")
    joined = joined.drop(columns=["index_right"], errors="ignore")
    return joined


def build_builtup_summary(gdf):
    """Aggregate builtup damage by category and grade."""
    rows = []
    for cat in gdf["object_category"].unique():
        sub = gdf[gdf["object_category"] == cat]
        row = {"object_category": cat, "total": len(sub)}
        for grade in DAMAGE_ORDER:
            row[grade.lower().replace(" ", "_")] = int(
                (sub["damage_grade"] == grade).sum()
            )
        rows.append(row)
    # Grand total
    total = {"object_category": "ALL", "total": len(gdf)}
    for grade in DAMAGE_ORDER:
        total[grade.lower().replace(" ", "_")] = int(
            (gdf["damage_grade"] == grade).sum()
        )
    rows.append(total)
    return pd.DataFrame(rows)


def build_observed_summary(gdf):
    """Aggregate observed-area polygons by type."""
    rows = []
    for obs_type in gdf["observation_type"].unique():
        sub = gdf[gdf["observation_type"] == obs_type]
        rows.append(
            {
                "observation_type": obs_type,
                "count": len(sub),
                "total_area_ha": round(sub["area_hectares"].sum(), 2),
            }
        )
    return pd.DataFrame(rows)


def build_summary_json(builtup_gdf, transport_gdf, observed_gdf, builtup_summary):
    """Build top-level summary dict for JSON export."""
    bounds = builtup_gdf.total_bounds
    return {
        "source": "Copernicus EMS",
        "product": "Post-event damage assessment",
        "event": "Typhoon Sinlaku - Chuuk State",
        "slug": SLUG,
        "crs": "EPSG:4326",
        "bounding_box": {
            "min_lon": round(float(bounds[0]), 5),
            "min_lat": round(float(bounds[1]), 5),
            "max_lon": round(float(bounds[2]), 5),
            "max_lat": round(float(bounds[3]), 5),
        },
        "layers": {
            "builtup_points": {
                "count": len(builtup_gdf),
                "damage_breakdown": {
                    grade: int((builtup_gdf["damage_grade"] == grade).sum())
                    for grade in DAMAGE_ORDER
                },
                "object_types": builtup_gdf["object_category"]
                .value_counts()
                .to_dict(),
            },
            "transport_lines": {
                "count": len(transport_gdf),
                "total_length_m": round(float(transport_gdf["length_m"].sum()), 1),
            },
            "observed_area": {
                "count": len(observed_gdf),
                "total_area_ha": round(float(observed_gdf["area_hectares"].sum()), 2),
                "types": observed_gdf["observation_type"]
                .value_counts()
                .to_dict(),
            },
        },
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading shapefiles...")
    builtup = load_builtup()
    transport = load_transport()
    observed = load_observed()

    print(f"  Builtup points:   {len(builtup)}")
    print(f"  Transport lines:  {len(transport)}")
    print(f"  Observed areas:   {len(observed)}")

    # Spatial join builtup points → ADM1
    print("Spatial join with admin boundaries...")
    builtup = spatial_join_admin(builtup)

    # --- CSV exports (flat, no geometry — for analysis / IDA integration) ---
    print("Exporting CSVs...")
    builtup_csv = builtup.drop(columns=["geometry"])
    builtup_csv.to_csv(OUT_DIR / "copernicus_builtup_damage.csv", index=False)

    transport_csv = transport.copy()
    transport_csv["geometry_wkt"] = transport_csv.geometry.to_wkt()
    transport_csv = transport_csv.drop(columns=["geometry"])
    transport_csv.to_csv(OUT_DIR / "copernicus_transport_damage.csv", index=False)

    observed_csv = observed.drop(columns=["geometry"])
    observed_csv.to_csv(OUT_DIR / "copernicus_observed_areas.csv", index=False)

    # --- GeoJSON exports (for mapping) ---
    print("Exporting GeoJSON...")
    builtup.to_file(OUT_DIR / "copernicus_builtup_damage.geojson", driver="GeoJSON")
    transport.to_file(
        OUT_DIR / "copernicus_transport_damage.geojson", driver="GeoJSON"
    )
    observed.to_file(OUT_DIR / "copernicus_observed_areas.geojson", driver="GeoJSON")

    # --- Summary tables ---
    print("Building summaries...")
    builtup_summary = build_builtup_summary(builtup)
    builtup_summary.to_csv(OUT_DIR / "summary_builtup_damage.csv", index=False)
    print("\n  Builtup damage summary:")
    print(builtup_summary.to_string(index=False))

    observed_summary = build_observed_summary(observed)
    observed_summary.to_csv(OUT_DIR / "summary_observed_areas.csv", index=False)
    print("\n  Observed area summary:")
    print(observed_summary.to_string(index=False))

    print(f"\n  Transport: {len(transport)} road segments, "
          f"{transport['length_m'].sum():.0f} m total length")

    # --- Summary JSON ---
    summary = build_summary_json(builtup, transport, observed, builtup_summary)
    with open(OUT_DIR / "copernicus_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\nAll outputs written to {OUT_DIR.relative_to(ROOT)}/")
    print("Files:")
    for p in sorted(OUT_DIR.iterdir()):
        size = p.stat().st_size
        print(f"  {p.name:45s} {size:>10,} bytes")


if __name__ == "__main__":
    main()
