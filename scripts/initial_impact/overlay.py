"""Hazard / admin-boundary overlay and disjoint band computation.

Intersects hazard wind-radii bands with admin boundaries to produce
exposure geometry metrics per admin unit, avoiding double-counting
across overlapping bands.

Roadmap ID: II-06.04
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape
from shapely.ops import unary_union
from shapely.validation import make_valid

from .paths import event_impact_dir, exposure_admin_csv, exposure_admin_geojson
from .schemas import HazardGeometry, _read_json, _write_json

logger = logging.getLogger(__name__)

# Band priority: highest intensity first for disjoint subtraction
BAND_PRIORITY = ["wind_64kt", "wind_50kt", "wind_34kt"]

# CSV columns for exposure_admin.csv
EXPOSURE_CSV_COLUMNS = [
    "event_slug",
    "iso3",
    "admin_level",
    "admin_name",
    "admin_pcode",
    "parent_pcode",
    "max_band",
    "area_km2_wind_64kt",
    "area_km2_wind_50kt",
    "area_km2_wind_34kt",
    "area_km2_total",
    "source_flags",
    "confidence",
]


@dataclass
class AdminUnit:
    """A single administrative boundary unit for overlay."""

    iso3: str
    admin_level: int
    admin_name: str
    admin_pcode: str
    parent_pcode: str
    geometry: Any  # shapely geometry


@dataclass
class ExposureRecord:
    """Exposure result for one admin unit."""

    event_slug: str
    iso3: str
    admin_level: int
    admin_name: str
    admin_pcode: str
    parent_pcode: str
    max_band: str
    area_km2_by_band: dict[str, float] = field(default_factory=dict)
    intersection_geometries: dict[str, Any] = field(default_factory=dict)
    source_flags: str = ""
    confidence: str = "medium"


def build_disjoint_bands(hazard_geometry: HazardGeometry) -> dict[str, Any]:
    """Build disjoint (non-overlapping) band polygons from hazard geometry.

    Wind radii are nested (64kt ⊂ 50kt ⊂ 34kt). To avoid double-counting:
    - 64kt band = original 64kt polygon
    - 50kt exclusive = 50kt polygon MINUS 64kt polygon
    - 34kt exclusive = 34kt polygon MINUS 50kt polygon

    Returns dict mapping band_id -> shapely geometry (or None if empty).
    """
    raw_bands: dict[str, Any] = {}

    for wr in hazard_geometry.wind_radii:
        band_id = wr.get("band_id")
        if not band_id or band_id not in BAND_PRIORITY:
            continue

        try:
            geom = shape({"type": wr["type"], "coordinates": wr["coordinates"]})
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                continue
        except Exception as e:
            logger.warning("Invalid wind radii geometry for %s: %s", band_id, e)
            continue

        if band_id in raw_bands:
            raw_bands[band_id] = unary_union([raw_bands[band_id], geom])
        else:
            raw_bands[band_id] = geom

    # Build disjoint bands by subtracting higher-priority from lower
    disjoint: dict[str, Any] = {}
    accumulated = None

    for band_id in BAND_PRIORITY:
        raw = raw_bands.get(band_id)
        if raw is None:
            continue

        if accumulated is None:
            disjoint[band_id] = raw
            accumulated = raw
        else:
            exclusive = raw.difference(accumulated)
            if not exclusive.is_empty:
                disjoint[band_id] = exclusive
            accumulated = unary_union([accumulated, raw])

    return disjoint


def overlay_admin_with_bands(
    admin_units: list[AdminUnit],
    disjoint_bands: dict[str, Any],
    event_slug: str,
) -> list[ExposureRecord]:
    """Intersect admin units with disjoint hazard bands.

    For each admin unit, computes intersection area (in approx km²)
    with each disjoint band.

    Returns a list of ExposureRecord for admin units that intersect
    at least one band.
    """
    records: list[ExposureRecord] = []
    intersection_failures = 0

    for admin in admin_units:
        admin_geom = admin.geometry
        if admin_geom is None or admin_geom.is_empty:
            continue

        if not admin_geom.is_valid:
            admin_geom = make_valid(admin_geom)

        area_by_band: dict[str, float] = {}
        intersection_geoms: dict[str, Any] = {}
        max_band = ""

        for band_id in BAND_PRIORITY:
            band_geom = disjoint_bands.get(band_id)
            if band_geom is None:
                continue

            try:
                if not admin_geom.intersects(band_geom):
                    continue

                intersection = admin_geom.intersection(band_geom)
                if intersection.is_empty:
                    continue

                area_km2 = _approx_area_km2(intersection)
                if area_km2 > 0:
                    area_by_band[band_id] = round(area_km2, 2)
                    intersection_geoms[band_id] = intersection
                    if not max_band:
                        max_band = band_id
            except Exception as e:
                intersection_failures += 1
                logger.warning(
                    "Intersection failed for %s / %s: %s",
                    admin.admin_pcode, band_id, e,
                )

        if area_by_band:
            records.append(
                ExposureRecord(
                    event_slug=event_slug,
                    iso3=admin.iso3,
                    admin_level=admin.admin_level,
                    admin_name=admin.admin_name,
                    admin_pcode=admin.admin_pcode,
                    parent_pcode=admin.parent_pcode,
                    max_band=max_band,
                    area_km2_by_band=area_by_band,
                    intersection_geometries=intersection_geoms,
                )
            )

    if intersection_failures:
        logger.warning(
            "Overlay completed with %d intersection failures out of %d admin units",
            intersection_failures, len(admin_units),
        )

    return records


def write_exposure_csv(
    records: list[ExposureRecord],
    slug: str,
) -> Path:
    """Write exposure records to CSV.

    Returns the path to the written CSV file.
    """
    csv_path = exposure_admin_csv(slug)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=EXPOSURE_CSV_COLUMNS)
        writer.writeheader()

        for rec in records:
            row = {
                "event_slug": rec.event_slug,
                "iso3": rec.iso3,
                "admin_level": rec.admin_level,
                "admin_name": rec.admin_name,
                "admin_pcode": rec.admin_pcode,
                "parent_pcode": rec.parent_pcode,
                "max_band": rec.max_band,
                "area_km2_wind_64kt": rec.area_km2_by_band.get("wind_64kt", 0.0),
                "area_km2_wind_50kt": rec.area_km2_by_band.get("wind_50kt", 0.0),
                "area_km2_wind_34kt": rec.area_km2_by_band.get("wind_34kt", 0.0),
                "area_km2_total": sum(rec.area_km2_by_band.values()),
                "source_flags": rec.source_flags,
                "confidence": rec.confidence,
            }
            writer.writerow(row)

    return csv_path


def write_exposure_geojson(
    records: list[ExposureRecord],
    slug: str,
) -> Path:
    """Write exposure records as GeoJSON with intersection geometries.

    Each feature's geometry is the union of all band intersections for
    that admin unit. Band-specific areas are stored as properties.
    """
    geojson_path = exposure_admin_geojson(slug)
    geojson_path.parent.mkdir(parents=True, exist_ok=True)

    features = []
    for rec in records:
        # Union all intersection geometries for this admin
        geoms = [g for g in rec.intersection_geometries.values() if g and not g.is_empty]
        if not geoms:
            continue

        union_geom = unary_union(geoms)
        feature = {
            "type": "Feature",
            "geometry": mapping(union_geom),
            "properties": {
                "event_slug": rec.event_slug,
                "iso3": rec.iso3,
                "admin_level": rec.admin_level,
                "admin_name": rec.admin_name,
                "admin_pcode": rec.admin_pcode,
                "parent_pcode": rec.parent_pcode,
                "max_band": rec.max_band,
                "area_km2_wind_64kt": rec.area_km2_by_band.get("wind_64kt", 0.0),
                "area_km2_wind_50kt": rec.area_km2_by_band.get("wind_50kt", 0.0),
                "area_km2_wind_34kt": rec.area_km2_by_band.get("wind_34kt", 0.0),
                "area_km2_total": round(sum(rec.area_km2_by_band.values()), 2),
                "source_flags": rec.source_flags,
                "confidence": rec.confidence,
            },
        }
        features.append(feature)

    geojson = {
        "type": "FeatureCollection",
        "features": features,
    }

    _write_json(geojson, geojson_path)
    return geojson_path


def _approx_area_km2(geom: Any) -> float:
    """Approximate area in km² for a geometry in EPSG:4326.

    Uses a simple latitude-based scaling. For more precise results,
    project to an equal-area CRS first.
    """
    if geom.is_empty:
        return 0.0

    bounds = geom.bounds  # (minx, miny, maxx, maxy)
    mid_lat = (bounds[1] + bounds[3]) / 2.0

    import math

    # Degrees to km at given latitude
    lat_km = 111.32  # 1 degree latitude ≈ 111.32 km
    lon_km = 111.32 * math.cos(math.radians(mid_lat))

    # Scale the geometry area (in degree²) to km²
    area_deg2 = geom.area
    return area_deg2 * lat_km * lon_km
