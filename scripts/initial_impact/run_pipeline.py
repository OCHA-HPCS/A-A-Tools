"""Full offline pipeline runner for Initial Impact analysis.

Seeds event workspaces from existing track/boundary data, then runs
the complete pipeline: overlay → exposure → map → report.

Usage:
    python -m scripts.initial_impact.run_pipeline --event sinlaku-fsm
    python -m scripts.initial_impact.run_pipeline --event maila-slb
    python -m scripts.initial_impact.run_pipeline --all
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Project root
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from scripts.initial_impact import paths
from scripts.initial_impact.schemas import _write_json, _read_json

logger = logging.getLogger(__name__)

# ============================================================================
# Event configurations
# ============================================================================

EVENTS = {
    "sinlaku-fsm": {
        "event_name": "Typhoon Sinlaku (04W)",
        "hazard_type": "TC",
        "iso3_list": ["FSM", "GUM", "MNP"],
        "event_date": "2026-04-09",
        "gdacs_event_id": 1001270,
        "glide": "TC-2026-000048-FSM",
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "sinlaku-fsm" / "track" / "sinlaku_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "fsm" / "adm2" / "fsm_admbnda_adm2.shp",
        "admin_geojson": None,  # Use shapefile for ADM2
        "admin_level": 2,
        "admin_level_summary": 1,  # Also produce ADM1 summary
        "peak_wind_kt": 140,
        "storm_name": "Sinlaku",
        "basin": "WP",
        "buildings_shp": ROOT / "data" / "baseline" / "buildings" / "fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp",
        "roads_shp": ROOT / "data" / "baseline" / "transport" / "fsm_tran_rds_ln_s0_openstreetmap_pp_roads.shp",
        "ports_shp": ROOT / "data" / "baseline" / "transport" / "chuuk_tran_por_pt_s0_fsmatlas_pp_ports.shp",
        "settlements_shp": ROOT / "data" / "baseline" / "settlements" / "fsm_stle_stl_pt_s0_openstreetmap_pp_settlements.shp",
        "population_csv": ROOT / "data" / "boundaries" / "fsm" / "fsm_population_adm2.csv",
        "inclusion_buffer_deg": 0.1,  # ~11 km buffer for near-miss admin units
        # Boundary layers for map products
        "adm0_shp": ROOT / "data" / "boundaries" / "fsm" / "fsm_admbnda_adm0.shp",
        "adm1_shp": ROOT / "data" / "boundaries" / "fsm" / "fsm_admbnda_adm1.shp",
        "neighbor_shps": [
            ROOT / "data" / "boundaries" / "fsm" / "gum_adm0.geojson",
            ROOT / "data" / "boundaries" / "fsm" / "mnp_adm0.geojson",
        ],
    },
    "maila-slb": {
        "event_name": "Tropical Cyclone Maila (26P)",
        "hazard_type": "TC",
        "iso3_list": ["SLB", "PNG"],
        "event_date": "2026-04-04",
        "gdacs_event_id": 1001268,
        "glide": "TC-2026-000045-SLB",
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "maila-slb" / "track" / "maila_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "slb" / "adm2" / "slb_admbnda_adm2.shp",
        "admin_geojson": None,
        "admin_level": 2,
        "admin_level_summary": 1,  # Also produce ADM1 summary
        "peak_wind_kt": 125,
        "storm_name": "Maila",
        "basin": "SP",
        "buildings_shp": None,
        "roads_shp": None,
        "ports_shp": None,
        "settlements_shp": None,
        "population_csv": ROOT / "data" / "boundaries" / "slb" / "slb_population_adm2.csv",
        "inclusion_buffer_deg": 0.25,  # ~28 km buffer for near-miss admin units
        # Boundary layers for map products
        "adm0_shp": ROOT / "data" / "boundaries" / "slb" / "adm0" / "slb_admbnda_adm0.shp",
        "adm1_shp": ROOT / "data" / "boundaries" / "slb" / "adm1" / "slb_admbnda_adm1.shp",
        "neighbor_shps": [
            ROOT / "data" / "boundaries" / "png" / "png_admin0.shp",
        ],
    },
    "gezani-mdg": {
        "event_name": "Tropical Cyclone Gezani (RSMC)",
        "hazard_type": "TC",
        "iso3_list": ["MDG", "MOZ"],
        "event_date": "2026-02-06",
        "gdacs_event_id": 1001256,
        "glide": "TC-2026-000039-MDG",
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "gezani-mdg" / "track" / "gezani_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "mdg" / "mdg_admbnda_adm2_BNGRC_OCHA_20181031.shp",
        "admin_geojson": None,
        "admin_level": 2,
        "admin_level_summary": 1,
        "peak_wind_kt": 114,
        "storm_name": "Gezani",
        "basin": "SI",
        "buildings_shp": None,
        "roads_shp": None,
        "ports_shp": None,
        "settlements_shp": None,
        "population_csv": None,
        "inclusion_buffer_deg": 0.25,
        "adm0_shp": ROOT / "data" / "boundaries" / "mdg" / "mdg_admbnda_adm0_BNGRC_OCHA_20181031.shp",
        "adm1_shp": ROOT / "data" / "boundaries" / "mdg" / "mdg_admbnda_adm1_BNGRC_OCHA_20181031.shp",
        "neighbor_shps": [],
    },
    "melissa-jam": {
        "event_name": "Hurricane Melissa (NA/NOAA)",
        "hazard_type": "TC",
        "iso3_list": ["JAM", "HTI", "CUB", "BHS"],
        "event_date": "2025-10-21",
        "gdacs_event_id": 1001230,
        "glide": "TC-2025-000196-HTI",
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "melissa-jam" / "track" / "melissa_jam_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "jam" / "jam_admin2.shp",
        "admin_geojson": None,
        "admin_level": 2,
        "admin_level_summary": 1,
        "peak_wind_kt": 160,
        "storm_name": "Melissa",
        "basin": "NA",
        "buildings_shp": None,
        "roads_shp": None,
        "ports_shp": None,
        "settlements_shp": None,
        "population_csv": None,
        "inclusion_buffer_deg": 0.25,
        "adm0_shp": None,
        "adm1_shp": None,
        "neighbor_shps": [],
    },
    "fungwong-phl": {
        "event_name": "Typhoon Fung-Wong (WP/JTWC)",
        "hazard_type": "TC",
        "iso3_list": ["PHL", "TWN", "CHN", "JPN"],
        "event_date": "2025-11-04",
        "gdacs_event_id": 1001234,
        "glide": None,
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "fungwong-phl" / "track" / "fungwong_phl_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "phl" / "phl_admbnda_adm1_psa_namria_20231106.shp",
        "admin_geojson": None,
        "admin_level": 1,
        "admin_level_summary": 1,
        "peak_wind_kt": 115,
        "storm_name": "Fung-Wong",
        "basin": "WP",
        "buildings_shp": None,
        "roads_shp": None,
        "ports_shp": None,
        "settlements_shp": None,
        "population_csv": None,
        "inclusion_buffer_deg": 1.0,
        "adm0_shp": None,
        "adm1_shp": None,
        "neighbor_shps": [],
    },
    "kalmaegi-vnm": {
        "event_name": "Typhoon Kalmaegi (WP/JTWC)",
        "hazard_type": "TC",
        "iso3_list": ["VNM", "KHM", "PHL", "LAO", "THA"],
        "event_date": "2025-11-01",
        "gdacs_event_id": 1001233,
        "glide": "TC-2025-000203-PHL",
        "activation_level": "A2",
        "track_csv": ROOT / "data" / "events" / "kalmaegi-vnm" / "track" / "kalmaegi_vnm_track.csv",
        "admin_shapefile": ROOT / "data" / "boundaries" / "vnm" / "vnm_admin1.shp",
        "admin_geojson": None,
        "admin_level": 1,
        "admin_level_summary": 1,
        "peak_wind_kt": 115,
        "storm_name": "Kalmaegi",
        "basin": "WP",
        "buildings_shp": None,
        "roads_shp": None,
        "ports_shp": None,
        "settlements_shp": None,
        "population_csv": None,
        "inclusion_buffer_deg": 0.25,
        "adm0_shp": None,
        "adm1_shp": None,
        "neighbor_shps": [],
    },
}


# ============================================================================
# Step 1: Seed event workspace
# ============================================================================


def seed_event_workspace(slug: str, config: dict) -> None:
    """Create the identity/, impact/, and sources/ directories with seed files."""
    print(f"\n{'='*60}")
    print(f"  SEEDING EVENT WORKSPACE: {slug}")
    print(f"{'='*60}")

    # Create workspace directories
    workspace = paths.ensure_event_workspace(slug)
    print(f"  Workspace: {workspace['event']}")

    # Write event_details.json
    details = {
        "schema_version": "1.0",
        "slug": slug,
        "candidate_id": f"gdacs-tc-{config['gdacs_event_id']}",
        "event_name": config["event_name"],
        "hazard_type": config["hazard_type"],
        "iso3_list": config["iso3_list"],
        "event_date": config["event_date"],
        "gdacs_event_id": config["gdacs_event_id"],
        "glide": config["glide"],
        "selected_at": datetime.now(timezone.utc).isoformat(),
        "provider_records": [
            {
                "provider_name": "gdacs",
                "provider_event_id": str(config["gdacs_event_id"]),
                "event_name": config["event_name"],
                "hazard_type": "TC",
                "iso3_list": config["iso3_list"],
                "event_date": config["event_date"],
            }
        ],
    }
    details_path = paths.event_details_file(slug)
    details_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(details, details_path)
    print(f"  ✓ event_details.json")

    # Write activation.json
    activation = {
        "schema_version": "1.0",
        "event_slug": slug,
        "activation_level": config["activation_level"],
        "status": "active",
        "activated_at": datetime.now(timezone.utc).isoformat(),
        "enabled_stages": [
            "00-discover", "01-select-event", "02-activate-cell",
            "03-download-sdr", "04-fetch-geometry", "05-select-countries",
            "06-prepare-baseline", "07-run-exposure", "08-make-map",
            "10-export-report",
        ],
        "notes": f"Offline pipeline run for {config['event_name']}",
    }
    _write_json(activation, paths.activation_file(slug))
    print(f"  ✓ activation.json (level {config['activation_level']})")

    # Write country_selection.json
    country_sel = {
        "schema_version": "1.0",
        "event_slug": slug,
        "selected_countries": config["iso3_list"],
        "admin_level": f"ADM{config['admin_level']}",
        "countries": [
            {"iso3": iso3, "admin_level": config["admin_level"]}
            for iso3 in config["iso3_list"]
        ],
        "selected_at": datetime.now(timezone.utc).isoformat(),
    }
    cs_path = paths.country_selection_file(slug)
    cs_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(country_sel, cs_path)
    print(f"  ✓ country_selection.json ({', '.join(config['iso3_list'])})")

    # Initialize source index
    source_idx_path = paths.source_index_file(slug)
    source_idx_path.parent.mkdir(parents=True, exist_ok=True)
    if not source_idx_path.exists():
        _write_json({"schema_version": "1.0", "event_slug": slug, "sources": []}, source_idx_path)
    print(f"  ✓ source_index.json")


# ============================================================================
# Step 2: Build hazard geometry from track CSV
# ============================================================================


def _wind_radii_circle(lat: float, lon: float, radius_nm: float) -> list[list[float]]:
    """Approximate a circle of radius_nm (nautical miles) centred at lat/lon.

    Returns a list of [lon, lat] coordinate pairs forming a polygon ring.
    """
    if radius_nm <= 0:
        return []

    radius_km = radius_nm * 1.852
    n_points = 36
    coords = []
    for i in range(n_points + 1):
        angle = 2 * math.pi * i / n_points
        # Approximate offset in degrees
        dlat = (radius_km / 111.32) * math.cos(angle)
        dlon = (radius_km / (111.32 * math.cos(math.radians(lat)))) * math.sin(angle)
        coords.append([round(lon + dlon, 6), round(lat + dlat, 6)])
    return coords


def _wind_radii_quadrants(lat: float, lon: float,
                          r_ne: float, r_se: float,
                          r_sw: float, r_nw: float) -> list[list[float]]:
    """Build a wind-radii polygon from 4 quadrant radii (nautical miles).

    Creates a smooth polygon transitioning between quadrant radii.
    """
    if max(r_ne, r_se, r_sw, r_nw) <= 0:
        return []

    n_per_quad = 9  # points per quadrant
    coords = []

    # Quadrant order: NE (0-90°), SE (90-180°), SW (180-270°), NW (270-360°)
    quadrant_radii = [r_ne, r_se, r_sw, r_nw]
    for q_idx in range(4):
        start_angle = q_idx * 90
        end_angle = (q_idx + 1) * 90
        r = quadrant_radii[q_idx]
        radius_km = r * 1.852

        for i in range(n_per_quad):
            angle_deg = start_angle + (end_angle - start_angle) * i / n_per_quad
            angle_rad = math.radians(angle_deg)
            # North=0°, East=90° convention → math convention
            dlat = (radius_km / 111.32) * math.cos(angle_rad)
            dlon = (radius_km / (111.32 * max(math.cos(math.radians(lat)), 0.01))) * math.sin(angle_rad)
            coords.append([round(lon + dlon, 6), round(lat + dlat, 6)])

    # Close the polygon
    if coords:
        coords.append(coords[0])
    return coords


def build_hazard_geometry(slug: str, config: dict) -> None:
    """Build hazard_geometry.json from track CSV."""
    print(f"\n  Building hazard geometry from track CSV...")

    track_path = config["track_csv"]
    if not track_path.exists():
        print(f"  ERROR: Track CSV not found: {track_path}")
        return

    track_points = []
    wind_radii_34 = []
    wind_radii_50 = []
    wind_radii_64 = []

    has_radii_columns = False

    with open(track_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        has_radii_columns = "r34_ne" in headers

        for row in reader:
            lat = float(row.get("lat", 0))
            lon = float(row.get("lon", row.get("long", 0)))
            wind_kt = float(row.get("wind_kt", 0))
            dt = row.get("datetime", "")

            track_points.append({
                "datetime": dt,
                "lat": lat,
                "lon": lon,
                "wind_kt": wind_kt,
                "category": row.get("category", ""),
            })

            if has_radii_columns:
                # Use actual wind radii from track data
                r34 = [float(row.get(f"r34_{q}", 0)) for q in ["ne", "se", "sw", "nw"]]
                r50 = [float(row.get(f"r50_{q}", 0)) for q in ["ne", "se", "sw", "nw"]]
                r64 = [float(row.get(f"r64_{q}", 0)) for q in ["ne", "se", "sw", "nw"]]

                if max(r34) > 0:
                    poly = _wind_radii_quadrants(lat, lon, *r34)
                    if poly:
                        wind_radii_34.append(poly)

                if max(r50) > 0:
                    poly = _wind_radii_quadrants(lat, lon, *r50)
                    if poly:
                        wind_radii_50.append(poly)

                if max(r64) > 0:
                    poly = _wind_radii_quadrants(lat, lon, *r64)
                    if poly:
                        wind_radii_64.append(poly)
            else:
                # Synthesize radii from wind speed using Knaff-Zehr empirical relationships
                # For intense typhoons (>100kt), use larger R34 to match
                # typical JTWC observations in Western Pacific (200-300nm R34)
                if wind_kt >= 64:
                    r64_nm = max(15, int(wind_kt * 0.4))
                    poly = _wind_radii_circle(lat, lon, r64_nm)
                    if poly:
                        wind_radii_64.append(poly)

                if wind_kt >= 50:
                    r50_nm = max(30, int(wind_kt * 0.6))
                    poly = _wind_radii_circle(lat, lon, r50_nm)
                    if poly:
                        wind_radii_50.append(poly)

                if wind_kt >= 34:
                    # R34 for intense systems (>100kt) extends 200-300nm in W Pacific
                    r34_factor = 1.5 if wind_kt >= 100 else 1.0
                    r34_nm = max(60, int(wind_kt * r34_factor))
                    poly = _wind_radii_circle(lat, lon, r34_nm)
                    if poly:
                        wind_radii_34.append(poly)

    # Build unified polygons (union all timestep polygons per band)
    wind_radii = []

    if wind_radii_64:
        # Each entry in wind_radii_64 is a ring (list of [lon,lat]).
        # For GeoJSON Polygon: coordinates = [ring]
        # For GeoJSON MultiPolygon: coordinates = [[ring1], [ring2], ...]
        if len(wind_radii_64) > 1:
            wind_radii.append({
                "band_id": "wind_64kt",
                "type": "MultiPolygon",
                "coordinates": [[ring] for ring in wind_radii_64],
                "description": "Hurricane-force winds (>=64 kt)",
            })
        else:
            wind_radii.append({
                "band_id": "wind_64kt",
                "type": "Polygon",
                "coordinates": [wind_radii_64[0]],
                "description": "Hurricane-force winds (>=64 kt)",
            })

    if wind_radii_50:
        if len(wind_radii_50) > 1:
            wind_radii.append({
                "band_id": "wind_50kt",
                "type": "MultiPolygon",
                "coordinates": [[ring] for ring in wind_radii_50],
                "description": "Storm-force winds (>=50 kt)",
            })
        else:
            wind_radii.append({
                "band_id": "wind_50kt",
                "type": "Polygon",
                "coordinates": [wind_radii_50[0]],
                "description": "Storm-force winds (>=50 kt)",
            })

    if wind_radii_34:
        if len(wind_radii_34) > 1:
            wind_radii.append({
                "band_id": "wind_34kt",
                "type": "MultiPolygon",
                "coordinates": [[ring] for ring in wind_radii_34],
                "description": "Gale-force winds (>=34 kt)",
            })
        else:
            wind_radii.append({
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [wind_radii_34[0]],
                "description": "Gale-force winds (>=34 kt)",
            })

    # Compute bbox from track
    lats = [tp["lat"] for tp in track_points]
    lons = [tp["lon"] for tp in track_points]
    bbox = [min(lons) - 2, min(lats) - 2, max(lons) + 2, max(lats) + 2]

    hazard_geom = {
        "event_slug": slug,
        "source_provider": "jtwc",
        "geometry_type": "tc_wind_radii",
        "track_points": track_points,
        "wind_radii": wind_radii,
        "cones": [],
        "alert_polygons": [],
        "bbox": bbox,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_url": f"local:{track_path.name}",
    }

    geom_path = paths.hazard_geometry_file(slug)
    geom_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(hazard_geom, geom_path)

    print(f"  ✓ hazard_geometry.json")
    print(f"    Track points: {len(track_points)}")
    print(f"    Wind bands: 64kt={len(wind_radii_64)}, 50kt={len(wind_radii_50)}, 34kt={len(wind_radii_34)}")
    print(f"    Radii source: {'actual quadrants' if has_radii_columns else 'synthesized from Vmax'}")


# ============================================================================
# Step 3: Setup baseline (link admin boundaries)
# ============================================================================


def setup_baseline(slug: str, config: dict) -> None:
    """Set up COD-AB baseline from existing boundary files."""
    print(f"\n  Setting up baseline boundaries...")

    for iso3 in config["iso3_list"]:
        cod_ab_dir = paths.baseline_dir(iso3) / "cod-ab"
        cod_ab_dir.mkdir(parents=True, exist_ok=True)

        # Convert shapefile to GeoJSON if needed
        admin_shp = config["admin_shapefile"]
        admin_geojson = config.get("admin_geojson")

        target_geojson = cod_ab_dir / f"{iso3.lower()}_adm{config['admin_level']}.geojson"

        if target_geojson.exists():
            print(f"  ✓ Baseline already exists: {target_geojson.name}")
            continue

        if admin_geojson and Path(admin_geojson).exists():
            # Copy GeoJSON directly
            import shutil
            shutil.copy2(admin_geojson, target_geojson)
            print(f"  ✓ Copied GeoJSON: {target_geojson.name}")
        elif admin_shp and admin_shp.exists():
            # Convert shapefile to GeoJSON using geopandas (reproject to WGS84)
            try:
                import geopandas as gpd
                gdf = gpd.read_file(str(admin_shp))
                if gdf.crs and not gdf.crs.is_geographic:
                    gdf = gdf.to_crs("EPSG:4326")
                gdf.to_file(str(target_geojson), driver="GeoJSON")
                print(f"  ✓ Converted shapefile to GeoJSON (WGS84): {target_geojson.name}")
            except ImportError:
                print(f"  ERROR: geopandas not available for shapefile conversion")
                return
        else:
            # Auto-download from geoBoundaries for additional countries
            print(f"  Downloading boundaries for {iso3} from geoBoundaries...")
            try:
                from scripts.validation.boundaries import load_admin_boundaries
                admin_level = config["admin_level"]
                units = load_admin_boundaries(iso3, admin_level, cod_ab_dir)
                if units:
                    print(f"  ✓ Downloaded geoBoundaries ADM{admin_level} for {iso3}: {len(units)} units")
                else:
                    # Try ADM1 fallback if higher level failed
                    if admin_level > 1:
                        units = load_admin_boundaries(iso3, 1, cod_ab_dir)
                        if units:
                            print(f"  ✓ Downloaded geoBoundaries ADM1 fallback for {iso3}: {len(units)} units")
                        else:
                            print(f"  ⚠ No boundaries available for {iso3} — skipping")
                            continue
                    else:
                        print(f"  ⚠ No boundaries available for {iso3} — skipping")
                        continue
            except Exception as e:
                print(f"  ⚠ geoBoundaries download failed for {iso3}: {e} — skipping")
                continue

        # Write baseline index
        idx = {
            "iso3": iso3,
            "datasets": [
                {
                    "dataset_id": f"cod-ab-adm{config['admin_level']}",
                    "dataset_type": "cod-ab",
                    "iso3": iso3,
                    "status": "available",
                    "local_path": str(target_geojson),
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                }
            ],
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }
        _write_json(idx, paths.baseline_index_file(iso3))
        print(f"  ✓ baseline_index.json for {iso3}")

    # Auto-download WorldPop rasters for countries that don't have them
    for iso3 in config["iso3_list"]:
        raw_dir = paths.worldpop_raw_dir(iso3)
        tif_files = list(raw_dir.glob("*.tif")) if raw_dir.exists() else []
        if tif_files:
            print(f"  ✓ WorldPop raster cached: {tif_files[0].name}")
            continue

        print(f"  Downloading WorldPop raster for {iso3}...")
        try:
            from scripts.validation.worldpop import download_raster as wp_download
            raster_path = wp_download(iso3, raw_dir, year=2025)
            if raster_path:
                print(f"  ✓ WorldPop downloaded: {raster_path.name}")
            else:
                print(f"  ⚠ WorldPop download failed for {iso3} — will use census fallback")
        except Exception as e:
            print(f"  ⚠ WorldPop download error for {iso3}: {e} — will use census fallback")


# ============================================================================
# Step 4: Run overlay
# ============================================================================


def run_overlay(slug: str, config: dict) -> bool:
    """Run the hazard/admin overlay stage."""
    print(f"\n  Running overlay analysis...")

    from scripts.initial_impact.overlay import (
        build_disjoint_bands,
        overlay_admin_with_bands,
        write_exposure_csv,
        write_exposure_geojson,
        ExposureRecord,
    )
    from scripts.initial_impact.schemas import HazardGeometry

    geom_path = paths.hazard_geometry_file(slug)
    geom_data = _read_json(geom_path)
    hazard_geometry = HazardGeometry.from_dict(geom_data)

    disjoint_bands = build_disjoint_bands(hazard_geometry)
    if not disjoint_bands:
        print("  ERROR: No valid wind-radii bands found.")
        return False

    print(f"    Bands: {', '.join(disjoint_bands.keys())}")

    # Load admin units
    from scripts.initial_impact.overlay import AdminUnit
    admin_units = _load_admin_from_baseline(slug, config)

    if not admin_units:
        print("  ERROR: No admin units loaded.")
        return False

    print(f"    Admin units: {len(admin_units)}")

    records = overlay_admin_with_bands(admin_units, disjoint_bands, slug)
    print(f"    Exposure records: {len(records)}")

    # Proximity inclusion: capture near-miss admin units within buffer distance
    inclusion_buffer = config.get("inclusion_buffer_deg", 0)
    if inclusion_buffer > 0 and disjoint_bands:
        from shapely.ops import unary_union as _unary_union
        from shapely.validation import make_valid as _make_valid

        included_pcodes = {r.admin_pcode for r in records}
        # Build buffered union of all wind bands
        all_band_geoms = [g for g in disjoint_bands.values() if g is not None]
        if all_band_geoms:
            band_union = _unary_union(all_band_geoms)
            if not band_union.is_valid:
                band_union = _make_valid(band_union)
            buffered = band_union.buffer(inclusion_buffer)
            proximity_count = 0
            for au in admin_units:
                if au.admin_pcode in included_pcodes:
                    continue
                au_geom = au.geometry
                if au_geom is None or au_geom.is_empty:
                    continue
                if not au_geom.is_valid:
                    au_geom = _make_valid(au_geom)
                if au_geom.intersects(buffered):
                    # Near-miss unit — include with wind_34kt band
                    inter = au_geom.intersection(buffered)
                    if inter.is_empty:
                        continue
                    from scripts.initial_impact.overlay import _approx_area_km2
                    area = _approx_area_km2(inter)
                    if area > 0:
                        records.append(ExposureRecord(
                            event_slug=slug,
                            iso3=au.iso3,
                            admin_level=au.admin_level,
                            admin_name=au.admin_name,
                            admin_pcode=au.admin_pcode,
                            parent_pcode=au.parent_pcode,
                            max_band="wind_34kt",
                            area_km2_by_band={"wind_34kt": round(area, 2)},
                            intersection_geometries={"wind_34kt": inter},
                            source_flags="proximity",
                            confidence="low",
                        ))
                        proximity_count += 1
            if proximity_count:
                print(f"    + {proximity_count} proximity-exposed units (within {inclusion_buffer:.1f}° buffer)")

    if records:
        csv_path = write_exposure_csv(records, slug)
        geojson_path = write_exposure_geojson(records, slug)
        print(f"    ✓ {csv_path.name}")
        print(f"    ✓ {geojson_path.name}")
        return True
    else:
        print("  WARNING: No admin units intersect hazard bands.")
        return False


def _load_admin_from_baseline(slug: str, config: dict) -> list:
    """Load admin units from the baseline COD-AB GeoJSON."""
    from scripts.initial_impact.overlay import AdminUnit
    from shapely.geometry import shape

    admin_units = []
    admin_level = config["admin_level"]

    for iso3 in config["iso3_list"]:
        cod_ab_dir = paths.baseline_dir(iso3) / "cod-ab"
        geojson_files = list(cod_ab_dir.glob(f"*adm{admin_level}*.geojson"))
        if not geojson_files:
            # Fallback: any geojson
            geojson_files = list(cod_ab_dir.glob("*.geojson"))
        if not geojson_files:
            print(f"    WARNING: No GeoJSON in baseline for {iso3}")
            continue

        data = _read_json(geojson_files[0])
        features = data.get("features", [])

        for feat in features:
            props = feat.get("properties", {})
            geom = shape(feat.get("geometry", {}))

            # Try common field naming patterns (COD-AB, geoBoundaries, OCHA)
            admin_name = (
                props.get(f"ADM{admin_level}_EN")
                or props.get(f"ADM{admin_level}_NAME")
                or props.get(f"admin{admin_level}Name_en")
                or props.get(f"adm{admin_level}_name")
                or props.get("shapeName")  # geoBoundaries format
                or props.get("admin_name")
                or props.get("NAME_1")
                or props.get("name")
                or ""
            )
            admin_pcode = (
                props.get(f"ADM{admin_level}_PCODE")
                or props.get(f"admin{admin_level}Pcode")
                or props.get(f"adm{admin_level}_pcode")
                or props.get("shapeISO")  # geoBoundaries format
                or props.get("admin_pcode")
                or props.get("HASC_1")
                or ""
            )
            parent_pcode = (
                props.get(f"ADM{admin_level - 1}_PCODE")
                or props.get("parent_pcode")
                or props.get("ADM0_PCODE")
                or props.get("shapeGroup")  # geoBoundaries format
                or ""
            )

            admin_units.append(AdminUnit(
                iso3=iso3,
                admin_level=admin_level,
                admin_name=admin_name,
                admin_pcode=admin_pcode,
                parent_pcode=parent_pcode,
                geometry=geom,
            ))

    return admin_units


# ============================================================================
# Step 5: Run exposure (population estimate from area proportions)
# ============================================================================


def run_exposure(slug: str, config: dict) -> bool:
    """Run exposure analysis — population from WorldPop or proportional estimate."""
    print(f"\n  Running exposure analysis...")

    from scripts.initial_impact.overlay import (
        ExposureRecord,
        BAND_PRIORITY,
        build_disjoint_bands,
        overlay_admin_with_bands,
    )
    from scripts.initial_impact.impact_writer import write_initial_impact, write_full_exposure_csv
    from scripts.initial_impact.schemas import HazardGeometry

    # Re-run overlay to get records with intersection geometries
    geom_path = paths.hazard_geometry_file(slug)
    geom_data = _read_json(geom_path)
    hazard_geometry = HazardGeometry.from_dict(geom_data)
    disjoint_bands = build_disjoint_bands(hazard_geometry)

    admin_units = _load_admin_from_baseline(slug, config)
    records = overlay_admin_with_bands(admin_units, disjoint_bands, slug)

    # Proximity inclusion (same as run_overlay)
    inclusion_buffer = config.get("inclusion_buffer_deg", 0)
    if inclusion_buffer > 0 and disjoint_bands:
        from shapely.ops import unary_union as _unary_union
        from shapely.validation import make_valid as _make_valid

        included_pcodes = {r.admin_pcode for r in records}
        all_band_geoms = [g for g in disjoint_bands.values() if g is not None]
        if all_band_geoms:
            band_union = _unary_union(all_band_geoms)
            if not band_union.is_valid:
                band_union = _make_valid(band_union)
            buffered = band_union.buffer(inclusion_buffer)
            for au in admin_units:
                if au.admin_pcode in included_pcodes:
                    continue
                au_geom = au.geometry
                if au_geom is None or au_geom.is_empty:
                    continue
                if not au_geom.is_valid:
                    au_geom = _make_valid(au_geom)
                if au_geom.intersects(buffered):
                    inter = au_geom.intersection(buffered)
                    if inter.is_empty:
                        continue
                    from scripts.initial_impact.overlay import _approx_area_km2
                    area = _approx_area_km2(inter)
                    if area > 0:
                        records.append(ExposureRecord(
                            event_slug=slug,
                            iso3=au.iso3,
                            admin_level=au.admin_level,
                            admin_name=au.admin_name,
                            admin_pcode=au.admin_pcode,
                            parent_pcode=au.parent_pcode,
                            max_band="wind_34kt",
                            area_km2_by_band={"wind_34kt": round(area, 2)},
                            intersection_geometries={"wind_34kt": inter},
                            source_flags="proximity",
                            confidence="low",
                        ))

    if not records:
        print("  ERROR: No exposure records from overlay.")
        return False

    # Population exposure — try WorldPop, then census-supplement for small islands
    pop_results = None
    try:
        from scripts.initial_impact.population import compute_population_exposure
        pop_results = compute_population_exposure(records, apply_codps=False)
        pop_total = sum(sum(p.population_by_band.values()) for p in pop_results)
        if pop_total == 0:
            raise ValueError("WorldPop returned zero population")
        print(f"    Population exposed (WorldPop 100m): {pop_total:,}")

        # Census supplement: for admin units where WorldPop returns 0 but
        # census has population (common for small Pacific atolls where
        # constrained raster pixels miss tiny land areas), substitute
        # census population distributed across wind bands by area fraction.
        pop_results = _census_supplement_worldpop(pop_results, records, config)
        pop_total_after = sum(sum(p.population_by_band.values()) for p in pop_results)
        if pop_total_after > pop_total:
            print(f"    Population after census supplement: {pop_total_after:,} "
                  f"(+{pop_total_after - pop_total:,} from census for missed islands)")
    except Exception as e:
        print(f"    WorldPop unavailable ({e}), using proportional estimate...")
        pop_results = _estimate_population_proportional(records, config)
        if pop_results:
            pop_total = sum(sum(p.population_by_band.values()) for p in pop_results)
            print(f"    Population exposed (proportional): {pop_total:,}")

    # Also compute "population at risk" = total census pop of all affected admin units
    pop_at_risk, pop_state_total = _compute_population_at_risk(records, config)
    if pop_at_risk > 0:
        print(f"    Population at risk (total in affected admin units): {pop_at_risk:,}")
    if pop_state_total > pop_at_risk:
        print(f"    Population in affected state(s): {pop_state_total:,}")

    # Infrastructure — load from local baseline shapefiles or OSM Overpass
    infra_results = None
    try:
        from scripts.initial_impact.infrastructure import compute_infra_exposure, InfraFeature
        features = _load_infra_from_baseline(config)
        if not features:
            # Fallback: fetch from OSM Overpass API for affected area
            features = _fetch_osm_infra(records, config)
        if features:
            infra_results = compute_infra_exposure(records, features)
            # Summarize
            health_count = sum(1 for f in features if f.layer == "health")
            edu_count = sum(1 for f in features if f.layer == "education")
            road_count = sum(1 for f in features if f.layer == "roads")
            port_count = sum(1 for f in features if f.layer == "ports")
            source = "OSM Overpass" if not config.get("buildings_shp") else "baseline shapefiles"
            print(f"    Infrastructure loaded from {source}:")
            print(f"      Health facilities: {health_count}")
            print(f"      Education facilities: {edu_count}")
            print(f"      Road segments: {road_count}")
            print(f"      Ports: {port_count}")
        else:
            print(f"    No infrastructure data available (local or OSM)")
    except Exception as e:
        print(f"    Infrastructure skipped: {e}")

    # Building exposure — use local buildings shapefile
    building_results = None
    try:
        from scripts.initial_impact.buildings import compute_building_exposure, BuildingExposure
        building_results = _compute_buildings_from_baseline(records, config)
        if building_results:
            bldg_total = sum(b.buildings_total for b in building_results)
            print(f"    Buildings exposed: {bldg_total:,}")
        else:
            print(f"    No local building data available")
    except Exception as e:
        print(f"    Building analysis skipped: {e}")

    # Confidence
    confidence_dict = None
    try:
        from scripts.initial_impact.confidence import compute_confidence
        from scripts.initial_impact.schemas import EvidenceMetadata
        evidence = EvidenceMetadata(
            geometry_source="jtwc",
            geometry_type="tc_wind_radii",
        )
        confidence = compute_confidence(records, pop_results=pop_results, infra_results=infra_results, evidence=evidence)
        confidence_dict = confidence.to_dict()
        print(f"    Confidence: {confidence.overall} ({confidence.score:.2f})")
    except Exception as e:
        print(f"    Confidence scoring skipped: {e}")

    # Write outputs
    event_details = _read_json(paths.event_details_file(slug)) if paths.event_details_file(slug).exists() else None

    impact_path = write_initial_impact(
        slug, records,
        pop_results=pop_results,
        infra_results=infra_results,
        building_results=building_results,
        event_details=event_details,
        confidence_result=confidence_dict,
        pop_at_risk=pop_at_risk,
        pop_state_total=pop_state_total,
    )
    csv_path = write_full_exposure_csv(
        slug, records,
        pop_results=pop_results,
        infra_results=infra_results,
        building_results=building_results,
    )
    print(f"    ✓ initial_impact.json: {impact_path}")
    print(f"    ✓ exposure_full.csv: {csv_path}")

    # Fetch GDACS and CHD exposure estimates for cross-reference
    _fetch_external_exposure_estimates(slug, config, pop_results, pop_at_risk)

    return True


# ============================================================================
# Infrastructure & buildings from baseline shapefiles
# ============================================================================


def _load_infra_from_baseline(config: dict) -> list:
    """Load infrastructure features from local baseline shapefiles.

    Reads buildings (classified as health/education), roads, and ports.
    Returns InfraFeature list compatible with compute_infra_exposure().
    """
    from scripts.initial_impact.infrastructure import InfraFeature
    import geopandas as gpd

    features = []

    # Buildings shapefile — extract health + education from 'type' column
    bldg_shp = config.get("buildings_shp")
    if bldg_shp and Path(bldg_shp).exists():
        gdf = gpd.read_file(str(bldg_shp))
        if gdf.crs and not gdf.crs.is_geographic:
            gdf = gdf.to_crs("EPSG:4326")

        # Health: hospital, clinic, doctors
        health_mask = gdf["type"].isin(["hospital", "clinic", "doctors"]) if "type" in gdf.columns else None
        if health_mask is not None:
            for _, row in gdf[health_mask].iterrows():
                centroid = row.geometry.centroid
                features.append(InfraFeature(
                    layer="health",
                    name=row.get("name", "") or "Health facility",
                    lat=centroid.y,
                    lon=centroid.x,
                    source="osm_baseline",
                ))

        # Education: school, kindergarten, college, university
        edu_mask = gdf["type"].isin(["school", "kindergarten", "college", "university"]) if "type" in gdf.columns else None
        if edu_mask is not None:
            for _, row in gdf[edu_mask].iterrows():
                centroid = row.geometry.centroid
                features.append(InfraFeature(
                    layer="education",
                    name=row.get("name", "") or "Education facility",
                    lat=centroid.y,
                    lon=centroid.x,
                    source="osm_baseline",
                ))

    # Roads shapefile
    roads_shp = config.get("roads_shp")
    if roads_shp and Path(roads_shp).exists():
        gdf_roads = gpd.read_file(str(roads_shp))
        if gdf_roads.crs and not gdf_roads.crs.is_geographic:
            gdf_roads = gdf_roads.to_crs("EPSG:4326")
        for _, row in gdf_roads.iterrows():
            features.append(InfraFeature(
                layer="roads",
                name=row.get("name", "") or "",
                geometry=row.geometry,
                source="osm_baseline",
            ))

    # Ports shapefile
    ports_shp = config.get("ports_shp")
    if ports_shp and Path(ports_shp).exists():
        gdf_ports = gpd.read_file(str(ports_shp))
        if gdf_ports.crs and not gdf_ports.crs.is_geographic:
            gdf_ports = gdf_ports.to_crs("EPSG:4326")
        for _, row in gdf_ports.iterrows():
            centroid = row.geometry.centroid if row.geometry.geom_type != "Point" else row.geometry
            features.append(InfraFeature(
                layer="ports",
                name=row.get("name", row.get("NAME", "")) or "Port",
                lat=centroid.y,
                lon=centroid.x,
                source="fsmatlas",
            ))

    return features


def _fetch_osm_infra(records, config: dict) -> list:
    """Fetch infrastructure from OSM Overpass API for the affected area.

    Downloads health facilities, education, roads, and ports
    within the bounding box of all affected admin units.
    """
    import requests
    from shapely.ops import unary_union
    from scripts.initial_impact.infrastructure import InfraFeature

    # Compute bounding box of all affected areas
    geoms = []
    for rec in records:
        for band_id, geom in rec.intersection_geometries.items():
            if geom and not geom.is_empty:
                geoms.append(geom)

    if not geoms:
        return []

    union_geom = unary_union(geoms)
    minx, miny, maxx, maxy = union_geom.bounds
    # Add small buffer for context
    buf = 0.1
    bbox = f"{miny - buf},{minx - buf},{maxy + buf},{maxx + buf}"

    # Overpass QL query for health, education, ports
    s, w, n, e = miny - buf, minx - buf, maxy + buf, maxx + buf
    bb = f"({s:.4f},{w:.4f},{n:.4f},{e:.4f})"
    query = (
        "[out:json][timeout:60];\n"
        "(\n"
        f"  node[\"amenity\"~\"hospital|clinic|doctors|health_centre\"]{bb};\n"
        f"  way[\"amenity\"~\"hospital|clinic|doctors|health_centre\"]{bb};\n"
        f"  node[\"amenity\"~\"school|kindergarten|college|university\"]{bb};\n"
        f"  way[\"amenity\"~\"school|kindergarten|college|university\"]{bb};\n"
        f"  node[\"amenity\"=\"ferry_terminal\"]{bb};\n"
        f"  node[\"harbour\"=\"yes\"]{bb};\n"
        f"  node[\"landuse\"=\"port\"]{bb};\n"
        ");\n"
        "out center;\n"
    )

    overpass_url = "https://overpass-api.de/api/interpreter"
    features = []

    try:
        print(f"    Fetching OSM data from Overpass API (bbox: {miny:.1f},{minx:.1f} to {maxy:.1f},{maxx:.1f})...")
        resp = requests.post(
            overpass_url, data={"data": query},
            headers={"Accept": "*/*", "User-Agent": "OCHA-Tools/1.0"},
            timeout=90,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"    Overpass query failed: {e}")
        return []

    elements = data.get("elements", [])
    print(f"    OSM elements returned: {len(elements)}")

    for elem in elements:
        lat = elem.get("lat") or elem.get("center", {}).get("lat")
        lon = elem.get("lon") or elem.get("center", {}).get("lon")
        tags = elem.get("tags", {})

        if not lat or not lon:
            continue

        amenity = tags.get("amenity", "")
        highway = tags.get("highway", "")
        name = tags.get("name", "")

        if amenity in ("hospital", "clinic", "doctors", "health_centre"):
            features.append(InfraFeature(
                layer="health", name=name or "Health facility",
                lat=lat, lon=lon, source="osm_overpass",
            ))
        elif amenity in ("school", "kindergarten", "college", "university"):
            features.append(InfraFeature(
                layer="education", name=name or "Education facility",
                lat=lat, lon=lon, source="osm_overpass",
            ))
        elif amenity == "ferry_terminal" or tags.get("harbour") == "yes" or tags.get("landuse") == "port":
            features.append(InfraFeature(
                layer="ports", name=name or "Port",
                lat=lat, lon=lon, source="osm_overpass",
            ))

    return features


def _compute_buildings_from_baseline(records, config: dict):
    """Compute building exposure from local buildings shapefile.

    Counts buildings per admin/band by intersecting building centroids
    with exposure intersection geometries.
    """
    from scripts.initial_impact.buildings import BuildingExposure
    from scripts.initial_impact.overlay import BAND_PRIORITY
    import geopandas as gpd
    from shapely.geometry import Point

    bldg_shp = config.get("buildings_shp")
    if not bldg_shp or not Path(bldg_shp).exists():
        return None

    gdf = gpd.read_file(str(bldg_shp))
    if gdf.crs and not gdf.crs.is_geographic:
        gdf = gdf.to_crs("EPSG:4326")

    # Pre-compute centroids
    centroids = gdf.geometry.centroid

    results = []
    for rec in records:
        buildings_by_band = {}
        total = 0

        for band_id in BAND_PRIORITY:
            band_geom = rec.intersection_geometries.get(band_id)
            if band_geom is None or band_geom.is_empty:
                continue

            # Count buildings whose centroid falls within this band geometry
            count = 0
            for centroid in centroids:
                if band_geom.contains(centroid):
                    count += 1

            buildings_by_band[band_id] = count
            total += count

        results.append(BuildingExposure(
            admin_pcode=rec.admin_pcode,
            admin_name=rec.admin_name,
            iso3=rec.iso3,
            buildings_by_band=buildings_by_band,
            buildings_total=total,
        ))

    return results if any(r.buildings_total > 0 for r in results) else None


def _census_supplement_worldpop(pop_results, records, config: dict):
    """Supplement WorldPop results with census data for missed admin units.

    For small Pacific atolls, WorldPop constrained 100m raster often returns 0
    because no raster pixel center falls on the tiny land area. When census
    data is available, substitute census population for any admin unit where
    WorldPop returned 0, distributing it across wind bands by area fraction.
    """
    import csv as _csv
    from scripts.initial_impact.population import PopulationExposure
    from scripts.initial_impact.overlay import BAND_PRIORITY

    pop_csv = config.get("population_csv")
    if not pop_csv or not Path(pop_csv).exists():
        return pop_results

    # Load census lookup
    census_by_pcode = {}
    with open(pop_csv, "r", encoding="utf-8-sig") as f:
        for row in _csv.DictReader(f):
            pcode = (
                row.get("ADM2_PCODE", "").strip()
                or row.get("adm2_Pcode", "").strip()
                or row.get("adm2_pcode", "").strip()
            )
            pop_val = row.get("T_TL") or row.get("T_TL_2023") or row.get("TOTAL") or "0"
            try:
                census_by_pcode[pcode] = int(float(str(pop_val).replace(",", "")))
            except (ValueError, TypeError):
                pass

    if not census_by_pcode:
        return pop_results

    # Index records by pcode for area info
    rec_by_pcode = {r.admin_pcode: r for r in records}

    supplemented = []
    for pop in pop_results:
        wp_total = sum(pop.population_by_band.values())
        census_pop = census_by_pcode.get(pop.admin_pcode, 0)

        if census_pop <= 0:
            # No census data — keep WorldPop as-is
            supplemented.append(pop)
            continue

        # Use census when WorldPop returns 0 or captures less than 50%
        # of census population (common for small Pacific atolls where
        # constrained raster pixels miss tiny land areas).
        if wp_total > 0 and wp_total >= census_pop * 0.5:
            supplemented.append(pop)
            continue

        # WorldPop returned 0 or significantly underestimated — use census
        rec = rec_by_pcode.get(pop.admin_pcode)
        if rec is None:
            supplemented.append(pop)
            continue

        # Distribute census pop across bands by area fraction
        total_area = sum(rec.area_km2_by_band.values())
        if total_area <= 0:
            supplemented.append(pop)
            continue

        new_by_band = {}
        for band_id in BAND_PRIORITY:
            band_area = rec.area_km2_by_band.get(band_id, 0)
            if band_area > 0:
                new_by_band[band_id] = int(round(census_pop * band_area / total_area))

        # Compute cumulative
        cumulative = {}
        running = 0
        for band_id in BAND_PRIORITY:
            running += new_by_band.get(band_id, 0)
            if running > 0:
                cumulative[band_id] = running

        supplemented.append(PopulationExposure(
            admin_pcode=pop.admin_pcode,
            admin_name=pop.admin_name,
            iso3=pop.iso3,
            population_by_band=new_by_band,
            population_cumulative=cumulative,
            raster_source="census_supplement",
            raster_year=pop.raster_year or 2023,
        ))

    return supplemented


def _compute_population_at_risk(records, config: dict) -> tuple[int, int]:
    """Compute total census population of all affected admin units.

    Returns:
        Tuple of (pop_in_affected_units, pop_in_affected_states).
        pop_in_affected_units: direct sum of census pop for ADM2 units with wind exposure.
        pop_in_affected_states: total census pop of all ADM1 parent regions that have
            at least one affected ADM2 unit (OCHA reporting level).
    """
    pop_by_pcode = {}
    adm1_by_pcode = {}  # Map ADM2 pcode -> ADM1 pcode
    pop_csv = config.get("population_csv")
    if pop_csv and Path(pop_csv).exists():
        with open(pop_csv, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pcode = (
                    row.get("ADM2_PCODE", "").strip()
                    or row.get("adm2_Pcode", "").strip()
                    or row.get("adm2_pcode", "").strip()
                )
                adm1 = (
                    row.get("ADM1_PCODE", "").strip()
                    or row.get("adm1_Pcode", "").strip()
                    or row.get("adm1_pcode", "").strip()
                )
                pop_val = row.get("T_TL") or row.get("T_TL_2023") or row.get("TOTAL") or "0"
                try:
                    pop_by_pcode[pcode] = int(float(str(pop_val).replace(",", "")))
                except (ValueError, TypeError):
                    pass
                if adm1:
                    adm1_by_pcode[pcode] = adm1

    if not pop_by_pcode:
        return 0, 0

    # Direct pop in affected ADM2 units
    direct_total = 0
    affected_adm1 = set()
    for rec in records:
        direct_total += pop_by_pcode.get(rec.admin_pcode, 0)
        # Use census-derived ADM1 pcode if available, else derive from pcode
        a1 = adm1_by_pcode.get(rec.admin_pcode)
        if not a1 and rec.admin_pcode:
            # SLB: SB020204 -> SB02 (4 chars); FSM: FM201 -> FM2 (3 chars)
            a1 = rec.admin_pcode[:4] if len(rec.admin_pcode) >= 8 else rec.admin_pcode[:3]
        if a1:
            affected_adm1.add(a1)

    # Total pop in all affected ADM1 states
    state_total = 0
    for pcode, pop_val in pop_by_pcode.items():
        a1 = adm1_by_pcode.get(pcode)
        if not a1:
            a1 = pcode[:4] if len(pcode) >= 8 else pcode[:3]
        if a1 in affected_adm1:
            state_total += pop_val

    return direct_total, state_total


def _fetch_external_exposure_estimates(slug: str, config: dict, pop_results, pop_at_risk: int) -> None:
    """Fetch GDACS and OCHA CHD population estimates for cross-reference.

    Writes source_comparison.json to the event impact directory with:
    - Our A&A Cell estimate (WorldPop + census supplement)
    - GDACS population estimate (from GDACS API)
    - CHD harmonised estimate (from OCHA CHD dashboard)
    - Comparison metrics (ratios, differences)
    """
    from scripts.initial_impact.schemas import _write_json as _write

    gdacs_event_id = config.get("gdacs_event_id")
    storm_name = config.get("storm_name", "")
    iso3_list = config.get("iso3_list", [])

    # Our estimate
    aa_total = sum(sum(p.population_by_band.values()) for p in pop_results) if pop_results else 0

    comparison = {
        "schema_version": "1.0",
        "event_slug": slug,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "aa_cell": {
            "source": "worldpop_100m_census_supplement",
            "population_total": aa_total,
            "population_at_risk": pop_at_risk,
            "methodology": "WorldPop R2025A 100m constrained + census supplement for missed atolls",
        },
        "gdacs": {"source": "gdacs_api", "population_total": 0, "status": "not_fetched"},
        "chd": {"source": "ocha_chd_harmonisation", "population_total": 0, "status": "not_fetched"},
        "comparison": {},
        "warnings": [],
    }

    # --- Fetch GDACS estimate ---
    if gdacs_event_id:
        try:
            from scripts.initial_impact.providers.gdacs import GDACSEventFinder
            finder = GDACSEventFinder()
            gdacs_pop = finder.get_impact_population(
                event_id=int(gdacs_event_id), event_type="TC"
            )
            by_country = gdacs_pop.get("by_country", {})
            # Use country-specific figure if available for our activated country
            country_pop = 0
            if iso3_list and by_country:
                for iso3 in iso3_list:
                    country_pop += by_country.get(iso3, 0)

            comparison["gdacs"] = {
                "source": "gdacs_api",
                "population_total": gdacs_pop.get("total", 0),
                "population_country": country_pop,
                "population_by_buffer": gdacs_pop.get("by_buffer", {}),
                "population_by_country": by_country,
                "alert_level": gdacs_pop.get("alert_level", ""),
                "severity": gdacs_pop.get("severity", ""),
                "data_source": gdacs_pop.get("source", ""),
                "affected_countries": gdacs_pop.get("affected_countries", []),
                "status": "fetched",
            }
            total_display = gdacs_pop.get("total", 0)
            if country_pop > 0:
                print(f"    GDACS estimate: {total_display:,} total, {country_pop:,} for {','.join(iso3_list)} (alert: {gdacs_pop.get('alert_level', '?')})")
            else:
                countries_in_data = list(by_country.keys()) if by_country else gdacs_pop.get("affected_countries", [])
                print(f"    GDACS estimate: {total_display:,} total across {countries_in_data} (alert: {gdacs_pop.get('alert_level', '?')})")
        except Exception as e:
            comparison["gdacs"]["status"] = "error"
            comparison["warnings"].append(f"GDACS fetch failed: {e}")
            print(f"    GDACS fetch: unavailable ({e})")

    # --- Fetch CHD estimate ---
    try:
        from scripts.initial_impact.providers.chd import lookup_storm, fetch_chd_exposure
        chd_records = lookup_storm(
            event_id=int(gdacs_event_id) if gdacs_event_id else None,
            name=storm_name,
            iso3=iso3_list[0] if iso3_list else None,
        )
        if chd_records:
            chd_total = 0
            chd_by_source = {}
            for rec in chd_records:
                # Collect all source estimates
                if rec.pop_34kt_adam:
                    chd_by_source["adam_34kt"] = rec.pop_34kt_adam
                if rec.pop_34kt_gdacs:
                    chd_by_source["gdacs_34kt"] = rec.pop_34kt_gdacs
                if rec.pop_34kt_chd:
                    chd_by_source["chd_34kt"] = rec.pop_34kt_chd
                chd_total = max(chd_total, rec.max_population)

            comparison["chd"] = {
                "source": "ocha_chd_harmonisation",
                "url": "https://ocha-dap.github.io/ds-storm-impact-harmonisation/",
                "population_total": chd_total,
                "estimates_by_source": chd_by_source,
                "countries_matched": [r.iso3 for r in chd_records],
                "status": "fetched",
            }
            print(f"    CHD estimate: {chd_total:,} (sources: {list(chd_by_source.keys())})")
        else:
            comparison["chd"]["status"] = "not_found"
            print(f"    CHD: storm not found in harmonisation dashboard")
    except Exception as e:
        comparison["chd"]["status"] = "error"
        comparison["warnings"].append(f"CHD fetch failed: {e}")
        print(f"    CHD fetch: unavailable ({e})")

    # --- Compute comparison metrics ---
    gdacs_total = comparison["gdacs"].get("population_total", 0)
    gdacs_country = comparison["gdacs"].get("population_country", 0)
    chd_total = comparison["chd"].get("population_total", 0)

    # Prefer country-specific GDACS figure for like-for-like comparison
    gdacs_comparable = gdacs_country if gdacs_country > 0 else gdacs_total
    external_best = max(gdacs_comparable, chd_total)

    comp_metrics = {
        "aa_cell_total": aa_total,
        "gdacs_total": gdacs_total,
        "gdacs_country": gdacs_country,
        "chd_total": chd_total,
        "external_best_estimate": external_best,
    }
    if external_best > 0:
        comp_metrics["ratio_aa_to_external"] = round(aa_total / external_best, 3)
        comp_metrics["difference_pct"] = round((aa_total - external_best) / external_best * 100, 1)
    if gdacs_country > 0:
        comp_metrics["ratio_aa_to_gdacs_country"] = round(aa_total / gdacs_country, 3)
    if gdacs_total > 0:
        comp_metrics["ratio_aa_to_gdacs_total"] = round(aa_total / gdacs_total, 3)
    if chd_total > 0:
        comp_metrics["ratio_aa_to_chd"] = round(aa_total / chd_total, 3)

    comparison["comparison"] = comp_metrics

    # Write
    out_path = paths.event_impact_dir(slug) / "source_comparison.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _write(comparison, out_path)
    print(f"    ✓ source_comparison.json")


def _extract_gdacs_population(episode_data: dict) -> dict:
    """Extract population estimate from GDACS episode data response."""
    result = {"total": 0, "by_buffer": {}, "alert_level": "", "severity": ""}

    if not episode_data:
        return result

    # Navigate the GDACS API response structure
    props = episode_data
    if "properties" in episode_data:
        props = episode_data["properties"]
    elif "features" in episode_data:
        features = episode_data["features"]
        if features and isinstance(features, list):
            props = features[0].get("properties", {})

    # Alert level and severity
    result["alert_level"] = str(props.get("alertlevel", props.get("alert_level", "")))
    sev = props.get("severitydata", props.get("severity", {}))
    if isinstance(sev, dict):
        result["severity"] = str(sev.get("severity", sev.get("severity_value", "")))
    elif sev:
        result["severity"] = str(sev)

    # Population — multiple possible locations in response
    pop = props.get("population", props.get("populationdata", {}))
    if isinstance(pop, dict):
        result["total"] = int(pop.get("value", pop.get("total", pop.get("population", 0))) or 0)
        # Buffer-based breakdown
        for key, val in pop.items():
            if "buffer" in str(key).lower() or "km" in str(key).lower():
                result["by_buffer"][str(key)] = int(val) if val else 0
    elif isinstance(pop, (int, float)):
        result["total"] = int(pop)

    # Try episodedata nested population
    ep_data = props.get("episodedata", {})
    if isinstance(ep_data, dict):
        ep_pop = ep_data.get("population", {})
        if isinstance(ep_pop, dict) and not result["total"]:
            result["total"] = int(ep_pop.get("value", 0) or 0)
        elif isinstance(ep_pop, (int, float)) and not result["total"]:
            result["total"] = int(ep_pop)

    # Country-level populations if available
    countries = props.get("affectedcountries", props.get("countries", []))
    if isinstance(countries, list) and not result["total"]:
        total = 0
        for c in countries:
            if isinstance(c, dict):
                cp = c.get("population", c.get("pop", 0))
                if isinstance(cp, dict):
                    total += int(cp.get("value", 0) or 0)
                elif isinstance(cp, (int, float)):
                    total += int(cp)
        if total > 0:
            result["total"] = total

    return result


def _estimate_population_proportional(records, config: dict):
    """Fallback: estimate population from known admin-level populations.

    Uses census CSV (ADM2) or known ADM1 figures and computes the fraction of
    each admin unit's geometry that falls within wind bands.
    """
    import csv
    from scripts.initial_impact.population import PopulationExposure

    # Try to load ADM2 population from census CSV
    pop_by_pcode = {}
    pop_csv = config.get("population_csv")
    if pop_csv and Path(pop_csv).exists():
        with open(pop_csv, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Handle various pcode column names
                pcode = (
                    row.get("ADM2_PCODE", "").strip()
                    or row.get("adm2_Pcode", "").strip()
                    or row.get("adm2_pcode", "").strip()
                )
                # Try common population column names
                pop_val = (
                    row.get("T_TL")  # FSM census format
                    or row.get("T_TL_2023")
                    or row.get("TOTAL")
                    or row.get("Pop_Total")
                    or row.get("population")
                    or "0"
                )
                try:
                    pop_by_pcode[pcode] = int(float(str(pop_val).replace(",", "")))
                except (ValueError, TypeError):
                    pass

    # Known admin-level populations (ADM1 fallback)
    admin_pop_lookup = {
        # FSM 2023 Census (ADM1 by parent_pcode prefix)
        "FM1": 34_685,   # Pohnpei
        "FM2": 48_654,   # Chuuk
        "FM3": 11_376,   # Yap
        "FM4": 5_863,    # Kosrae
        # SLB 2019 Census (provinces by ADM1_PCODE)
        "SB01": 35_200,    # Choiseul
        "SB02": 94_400,    # Western
        "SB03": 30_500,    # Isabel
        "SB04": 30_800,    # Central
        "SB05": 84_000,    # Honiara
        "SB06": 161_000,   # Guadalcanal
        "SB07": 172_000,   # Malaita
        "SB08": 51_000,    # Makira-Ulawa
        "SB09": 24_500,    # Temotu
        "SB10": 3_800,     # Rennell-Bellona
    }

    results = []
    for rec in records:
        # First try ADM2 census CSV
        admin_pop = pop_by_pcode.get(rec.admin_pcode)

        if admin_pop is None:
            # Try ADM1 lookup using parent_pcode or pcode prefix
            parent = getattr(rec, 'parent_pcode', '') or ''
            if not parent and rec.admin_pcode:
                # Derive parent from pcode (e.g. SB020204 -> SB02, FM201 -> FM2)
                parent = rec.admin_pcode[:4] if len(rec.admin_pcode) > 4 else rec.admin_pcode[:3]
            province_pop = admin_pop_lookup.get(parent, 0)
            if province_pop > 0:
                # Distribute province pop equally across wards in same province
                wards_in_province = len([r for r in records if
                    (getattr(r, 'parent_pcode', '') or r.admin_pcode[:4] if len(r.admin_pcode) > 4 else r.admin_pcode[:3]) == parent])
                admin_pop = province_pop // max(wards_in_province, 1)

        if admin_pop is None:
            # Last resort: country average per admin unit
            country_pop = {"FSM": 105_544, "SLB": 721_455}
            n_admins = max(len([r for r in records if r.iso3 == rec.iso3]), 1)
            admin_pop = country_pop.get(rec.iso3, 100_000) // n_admins

        # Compute fraction of admin unit area within wind bands
        exposed_area = sum(rec.area_km2_by_band.values())

        # For ADM2 (small municipalities), the exposed fraction often ≈ 1.0
        # because the entire municipality is within wind bands
        total_admin_area = rec.total_area_km2 if hasattr(rec, 'total_area_km2') and rec.total_area_km2 > 0 else exposed_area
        exposure_fraction = min(exposed_area / max(total_admin_area, 0.01), 1.0)

        # Apply fraction to admin population
        exposed_pop = int(admin_pop * exposure_fraction)

        pop_by_band = {}
        for band_id, area_km2 in rec.area_km2_by_band.items():
            band_fraction = area_km2 / exposed_area if exposed_area > 0 else 0
            pop_by_band[band_id] = int(exposed_pop * band_fraction)

        results.append(PopulationExposure(
            admin_pcode=rec.admin_pcode,
            admin_name=rec.admin_name,
            iso3=rec.iso3,
            population_by_band=pop_by_band,
            population_cumulative={},
            raster_source="proportional_estimate",
            raster_year=2023,
        ))

    return results


# ============================================================================
# Step 6: Generate maps
# ============================================================================


def generate_maps(slug: str, config: dict) -> bool:
    """Generate map products."""
    print(f"\n  Generating map products...")

    try:
        from scripts.initial_impact.map_output import generate_impact_map, generate_advanced_maps

        # Generate overview map (with country/ADM1 boundaries)
        map_path = generate_impact_map(slug, dpi=300, config=config)
        print(f"    ✓ Overview map: {map_path}")

        # Generate storm track map (SSHS-colored)
        track_path = _generate_storm_track_map(slug, config)
        if track_path:
            print(f"    ✓ Storm track map: {track_path}")

        # Try advanced maps
        try:
            manifest = generate_advanced_maps(slug, products=["overview", "track"])
            print(f"    ✓ Advanced maps: {len(manifest.get('products', []))} products")
        except Exception as e:
            print(f"    Advanced maps skipped: {e}")

        return True
    except Exception as e:
        print(f"    Map generation failed: {e}")
        import traceback
        traceback.print_exc()
        print(f"    (Reports will note map unavailable)")
        return False


def _generate_storm_track_map(slug: str, config: dict) -> Path | None:
    """Generate SSHS-colored storm track map with boundaries.

    Replicates the style of generate_maila_track_map.py / generate_sinlaku_track_map.py
    but driven from pipeline config (generic for any event).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patheffects as pe
    from matplotlib.lines import Line2D
    import numpy as np

    try:
        import geopandas as gpd
        import pandas as pd
    except ImportError:
        return None

    track_csv = config.get("track_csv")
    if not track_csv or not Path(track_csv).exists():
        return None

    # SSHS colors
    SS_COLORS = {
        "TD": "#5B9BD5", "TS": "#00B050", "C1": "#FFFF00",
        "C2": "#FFC000", "C3": "#FF6600", "C4": "#FF0000",
        "C5": "#CC00CC", "EX": "#808080",
    }
    SS_LABELS = {
        "TD": "Tropical Depression", "TS": "Tropical Storm",
        "C1": "Category 1", "C2": "Category 2", "C3": "Category 3",
        "C4": "Category 4", "C5": "Category 5", "EX": "Extratropical",
    }

    def _kt_to_cat(kt):
        if kt >= 137: return "C5"
        elif kt >= 113: return "C4"
        elif kt >= 96: return "C3"
        elif kt >= 83: return "C2"
        elif kt >= 64: return "C1"
        elif kt >= 34: return "TS"
        else: return "TD"

    # Load track
    df = pd.read_csv(track_csv)
    if "lat" not in df.columns or "lon" not in df.columns:
        return None

    fig, ax = plt.subplots(1, 1, figsize=(16, 10))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#D6EAF8")

    # Draw neighbor boundaries
    for shp_path in config.get("neighbor_shps", []):
        if shp_path and Path(shp_path).exists():
            try:
                gdf = gpd.read_file(str(shp_path))
                if gdf.crs and gdf.crs.to_epsg() != 4326:
                    gdf = gdf.to_crs(epsg=4326)
                gdf.plot(ax=ax, color="#D7CCC8", edgecolor="#666666",
                         linewidth=0.6, zorder=2)
            except Exception:
                pass

    # Draw ADM1 boundaries
    adm1_shp = config.get("adm1_shp")
    if adm1_shp and Path(adm1_shp).exists():
        try:
            adm1 = gpd.read_file(str(adm1_shp))
            if adm1.crs and adm1.crs.to_epsg() != 4326:
                adm1 = adm1.to_crs(epsg=4326)
            adm1.plot(ax=ax, color="#E8DCC8", edgecolor="#666666",
                      linewidth=0.6, zorder=2)

            # Province labels
            name_col = "ADM1_NAME" if "ADM1_NAME" in adm1.columns else (
                "adm1_name" if "adm1_name" in adm1.columns else None)
            if name_col:
                for _, row in adm1.iterrows():
                    if row.geometry and not row.geometry.is_empty:
                        c = row.geometry.centroid
                        ax.annotate(row[name_col], (c.x, c.y),
                                    fontsize=9, fontweight="bold", ha="center",
                                    color="#333333",
                                    path_effects=[pe.withStroke(linewidth=2.5,
                                                                foreground="white")],
                                    zorder=8)
        except Exception:
            pass

    # Derive categories
    wind_col = "wind_kt" if "wind_kt" in df.columns else "wind_speed"
    df["_cat"] = df[wind_col].apply(_kt_to_cat)

    lats = df["lat"].values
    lons = df["lon"].values
    cats = df["_cat"].values
    winds = df[wind_col].values

    # Draw pairwise track segments
    for i in range(len(lats) - 1):
        color = SS_COLORS.get(cats[i], "#808080")
        ax.plot([lons[i], lons[i + 1]], [lats[i], lats[i + 1]],
                color=color, linewidth=3.5, solid_capstyle="round", zorder=5)

    # Draw track points (larger at 00Z)
    dt_col = "datetime" if "datetime" in df.columns else "time"
    for i, row in df.iterrows():
        cat_color = SS_COLORS.get(row["_cat"], "#808080")
        dt_str = str(row.get(dt_col, ""))
        is_00z = "00:00Z" in dt_str or "00Z" in dt_str or dt_str.endswith("T00:00:00Z")
        size = 60 if is_00z else 18
        ax.scatter(row["lon"], row["lat"], color=cat_color, s=size,
                   edgecolors="black", linewidths=0.5, zorder=6)

    # Date labels at 00Z
    for i, row in df.iterrows():
        dt_str = str(row.get(dt_col, ""))
        is_00z = "00:00Z" in dt_str or "00Z" in dt_str or dt_str.endswith("T00:00:00Z")
        if is_00z and dt_str:
            date_label = dt_str[5:10] if len(dt_str) >= 10 else dt_str[:5]
            ax.annotate(date_label, (row["lon"], row["lat"]),
                        xytext=(8, 6), textcoords="offset points",
                        fontsize=7, fontweight="bold", color="#333333",
                        path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                        zorder=7)

    # Peak intensity star
    peak_idx = int(np.argmax(winds))
    peak = df.iloc[peak_idx]
    peak_cat = cats[peak_idx]
    ax.scatter(peak["lon"], peak["lat"], color=SS_COLORS.get(peak_cat, "#FF0000"),
               s=180, edgecolors="black", linewidths=1.5, zorder=8, marker="*")

    # Peak annotation
    peak_kt = int(peak[wind_col])
    peak_kmh = int(peak_kt * 1.852)
    ax.annotate(f"PEAK\n{peak_kt} kt / {peak_kmh} km/h",
                (peak["lon"], peak["lat"]),
                xytext=(12, -20), textcoords="offset points",
                fontsize=8, fontweight="bold", color="#FF0000",
                path_effects=[pe.withStroke(linewidth=2, foreground="white")],
                arrowprops=dict(arrowstyle="->", color="#FF0000", lw=1.2),
                zorder=9)

    # Hurricane-force wind radius circle at peak (approximate)
    r64_nm = config.get("peak_wind_kt", 100) * 0.5  # rough radius estimate
    r64_deg = r64_nm / 60.0
    circle = plt.Circle((peak["lon"], peak["lat"]), r64_deg,
                         fill=False, edgecolor="#FF0000", linewidth=1.5,
                         linestyle="--", alpha=0.6, zorder=4)
    ax.add_patch(circle)
    ax.annotate("Hurricane-force\nwind radius",
                (peak["lon"] + r64_deg * 0.7, peak["lat"] + r64_deg * 0.7),
                fontsize=6.5, fontstyle="italic", color="#FF0000",
                path_effects=[pe.withStroke(linewidth=1.5, foreground="white")],
                zorder=7)

    # Extent — auto from track + boundaries
    pad = 2.0
    ax.set_xlim(min(lons) - pad, max(lons) + pad)
    ax.set_ylim(min(lats) - pad, max(lats) + pad)

    # Grid
    ax.grid(True, linewidth=0.3, color="#999999", alpha=0.5)
    ax.set_xlabel("Longitude (E)", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)
    ax.tick_params(labelsize=8)

    # Title
    storm_name = config.get("storm_name", slug)
    event_name = config.get("event_name", storm_name)
    date_range = f"{df[dt_col].iloc[0][:10]} to {df[dt_col].iloc[-1][:10]}" if dt_col in df.columns else ""
    ax.set_title(
        f"{event_name} -- Storm Track & Intensity\n"
        f"{date_range} | Peak: {peak_cat} ({peak_kt} kt / {peak_kmh} km/h)",
        fontsize=13, fontweight="bold", pad=12,
    )

    # Legend
    used_cats = sorted(set(cats), key=lambda c: list(SS_COLORS.keys()).index(c)
                       if c in SS_COLORS else 99)
    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=SS_COLORS[c],
               markeredgecolor="black", markersize=8, label=f"{c} - {SS_LABELS[c]}")
        for c in used_cats
    ]
    legend_handles.append(
        Line2D([0], [0], marker="*", color="w", markerfacecolor=SS_COLORS.get(peak_cat, "#FF0000"),
               markeredgecolor="black", markersize=12, label="Peak intensity")
    )
    ax.legend(handles=legend_handles, loc="upper right", fontsize=8,
              framealpha=0.9, title="Saffir-Simpson Scale", title_fontsize=8)

    # Attribution
    glide = config.get("glide", "")
    gdacs_id = config.get("gdacs_event_id", "")
    fig.text(0.5, 0.005,
             f"GLIDE: {glide} | GDACS Event {gdacs_id} | "
             f"Prepared: {pd.Timestamp.now().strftime('%d %b %Y')}\n"
             "Track: GDACS/JTWC best-track. Wind: 1-min sustained (JTWC).\n"
             "Boundaries: OCHA COD-AB (HDX). CRS: WGS84. "
             "For humanitarian situational awareness only.",
             ha="center", fontsize=6, color="#666666")

    # Save
    from .paths import output_maps_dir
    out = output_maps_dir(slug) / "storm_track.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


# ============================================================================
# Step 7: Export reports
# ============================================================================


# ============================================================================
# Step 6b: Discover ReliefWeb reports
# ============================================================================


def discover_reliefweb_reports(slug: str, config: dict) -> None:
    """Discover and catalogue ReliefWeb reports for the event."""
    print(f"\n  Discovering ReliefWeb reports...")
    try:
        from scripts.initial_impact.reliefweb_download import fetch_reliefweb_reports

        reports = fetch_reliefweb_reports(
            slug=slug,
            event_name=config.get("event_name", ""),
            iso3_list=config.get("iso3_list", []),
            gdacs_event_id=config.get("gdacs_event_id"),
            glide=config.get("glide"),
        )
        by_cat = {}
        for r in reports:
            cat = r.get("category", "other")
            by_cat[cat] = by_cat.get(cat, 0) + 1
        print(f"    ✓ {len(reports)} reports found: {by_cat}")
    except Exception as e:
        print(f"    ReliefWeb discovery skipped: {e}")


# ============================================================================
# Step 6c: Generate charts
# ============================================================================


def generate_charts(slug: str, config: dict) -> None:
    """Generate report charts (population bands, source comparison, admin exposure)."""
    print(f"\n  Generating report charts...")
    try:
        from scripts.initial_impact.report_model import build_report
        from scripts.initial_impact.charts import generate_report_charts

        report = build_report(slug)
        charts_dir = paths.output_maps_dir(slug)
        charts = generate_report_charts(slug, report, charts_dir)
        for name, path in charts.items():
            print(f"    ✓ {name}: {path.name}")
        if not charts:
            print(f"    No charts generated (insufficient data)")
    except Exception as e:
        print(f"    Chart generation skipped: {e}")


# ============================================================================
# Step 6d: Generate narrative
# ============================================================================


def generate_narrative_sections(slug: str, config: dict) -> None:
    """Generate AI or template narrative sections."""
    print(f"\n  Generating narrative sections...")
    try:
        from scripts.initial_impact.report_model import build_report
        from scripts.initial_impact.narrative import generate_narrative

        report = build_report(slug)

        # Load ReliefWeb reports from source index
        rw_reports = report.sections.reliefweb_reports

        narrative = generate_narrative(report, rw_reports)

        # Save narrative to JSON for report export
        narrative_path = paths.event_impact_dir(slug) / "narrative.json"
        _write_json(narrative, narrative_path)

        mode = "AI" if os.environ.get("OPENAI_API_KEY") else "template"
        print(f"    ✓ Narrative generated ({mode} mode)")
        for key in narrative:
            preview = narrative[key][:80] + "..." if len(narrative[key]) > 80 else narrative[key]
            print(f"      {key}: {preview}")
    except Exception as e:
        print(f"    Narrative generation skipped: {e}")


# ============================================================================
# Step 7: Export reports
# ============================================================================


def export_reports(slug: str, config: dict) -> bool:
    """Export Markdown, Excel, and Word reports."""
    print(f"\n  Exporting report products...")

    from scripts.initial_impact.report_model import build_report

    try:
        report = build_report(slug)
    except FileNotFoundError as e:
        print(f"  ERROR: {e}")
        return False

    # Attach narrative if generated
    narrative_path = paths.event_impact_dir(slug) / "narrative.json"
    if narrative_path.exists():
        try:
            narrative = _read_json(narrative_path)
            report.sections.narrative = narrative
        except Exception:
            pass

    output_dir = paths.output_reports_dir(slug)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Build output subdirectory for initial impact reports
    ii_dir = output_dir / "Initial Impact"
    ii_dir.mkdir(parents=True, exist_ok=True)

    success = True

    # Markdown
    try:
        from scripts.initial_impact.export_markdown import export_markdown
        md_path = export_markdown(report, ii_dir / f"initial_impact_{slug}.md")
        print(f"    ✓ Markdown: {md_path.name}")
    except Exception as e:
        print(f"    ✗ Markdown failed: {e}")
        success = False

    # Excel
    try:
        from scripts.initial_impact.export_excel import export_excel
        xlsx_path = export_excel(report, ii_dir / f"initial_impact_{slug}.xlsx")
        print(f"    ✓ Excel: {xlsx_path.name}")
    except Exception as e:
        print(f"    ✗ Excel failed: {e}")
        success = False

    # Word
    try:
        from scripts.initial_impact.export_word import export_word
        docx_path = export_word(report, ii_dir / f"initial_impact_{slug}.docx")
        print(f"    ✓ Word: {docx_path.name}")
    except Exception as e:
        print(f"    ✗ Word failed: {e}")
        success = False

    if success:
        print(f"\n  ✓ All reports exported to: {output_dir}")
    return success


# ============================================================================
# Main orchestrator
# ============================================================================


def run_full_pipeline(slug: str) -> int:
    """Run the complete Initial Impact pipeline for one event."""
    if slug not in EVENTS:
        print(f"ERROR: Unknown event '{slug}'. Available: {', '.join(EVENTS.keys())}")
        return 1

    config = EVENTS[slug]

    print(f"\n{'#'*60}")
    print(f"  INITIAL IMPACT PIPELINE: {config['event_name']}")
    print(f"  Countries: {', '.join(config['iso3_list'])}")
    print(f"  Activation: {config['activation_level']}")
    print(f"{'#'*60}")

    # Step 1: Seed workspace
    seed_event_workspace(slug, config)

    # Step 2: Build hazard geometry
    build_hazard_geometry(slug, config)

    # Step 3: Setup baseline
    setup_baseline(slug, config)

    # Step 4: Run overlay
    if not run_overlay(slug, config):
        print(f"\n  Pipeline STOPPED: Overlay failed for {slug}")
        return 1

    # Step 5: Run exposure
    if not run_exposure(slug, config):
        print(f"\n  Pipeline STOPPED: Exposure failed for {slug}")
        return 1

    # Step 6: Generate maps
    generate_maps(slug, config)

    # Step 6b: Discover ReliefWeb reports — SKIPPED (taken out for now)
    # discover_reliefweb_reports(slug, config)

    # Step 6c: Generate charts
    generate_charts(slug, config)

    # Step 6d: Generate narrative
    generate_narrative_sections(slug, config)

    # Step 7: Export reports
    if not export_reports(slug, config):
        print(f"\n  Pipeline completed with report export errors for {slug}")
        return 1

    print(f"\n{'='*60}")
    print(f"  ✓ PIPELINE COMPLETE: {config['event_name']}")
    print(f"  Reports: {paths.output_reports_dir(slug)}")
    print(f"{'='*60}")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Run full Initial Impact pipeline offline",
    )
    parser.add_argument("--event", choices=list(EVENTS.keys()), help="Event slug to process")
    parser.add_argument("--all", action="store_true", help="Process all configured events")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.WARNING)

    if args.all:
        results = {}
        for slug in EVENTS:
            rc = run_full_pipeline(slug)
            results[slug] = "✓ SUCCESS" if rc == 0 else "✗ FAILED"

        print(f"\n\n{'='*60}")
        print("  PIPELINE SUMMARY")
        print(f"{'='*60}")
        for slug, status in results.items():
            print(f"  {slug}: {status}")
        return max(run_full_pipeline(s) for s in EVENTS) if any(r.startswith("✗") for r in results.values()) else 0

    elif args.event:
        return run_full_pipeline(args.event)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
