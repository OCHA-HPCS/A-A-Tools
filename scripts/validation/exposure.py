"""A&A Cell exposure calculator.

Computes population exposed per wind band (34/50/64 kt) using
GDACS wind radii polygons overlaid on WorldPop 100m rasters.

This is the core of the A&A Cell's own exposure model. For each
event it:
1. Parses GDACS GeoJSON into wind radii polygons
2. Builds disjoint (non-overlapping) bands
3. For each affected country, loads WorldPop 100m constrained raster
4. Computes zonal statistics per band
5. Outputs structured exposure JSON

Standalone validation version — migrates to initial_impact/ once proven.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union
from shapely.validation import make_valid

from .worldpop import PopulationRaster, MockPopulationRaster, download_raster
from .cod_ps import compute_scale_factors, adjust_population, get_codps

logger = logging.getLogger(__name__)

# Wind band priority: highest intensity first (for disjoint subtraction)
BAND_PRIORITY = ["wind_64kt", "wind_50kt", "wind_34kt"]

# Map GDACS speed thresholds (km/h) to band IDs
SPEED_TO_BAND = {
    "119": "wind_64kt",  # 64 kt = ~119 km/h
    "93": "wind_50kt",   # 50 kt = ~93 km/h
    "63": "wind_34kt",   # 34 kt = ~63 km/h
    "64": "wind_64kt",   # kt-based
    "50": "wind_50kt",
    "34": "wind_34kt",
}


@dataclass
class BandExposure:
    """Exposure within a single wind band."""
    band_id: str
    population_exclusive: int = 0
    area_km2: float = 0.0


@dataclass
class EventExposure:
    """Full exposure result for one event."""
    event_id: int | str
    event_name: str
    iso3_list: list[str] = field(default_factory=list)
    bands: list[dict] = field(default_factory=list)
    total_population: int = 0
    population_by_band: dict[str, int] = field(default_factory=dict)
    population_by_country: dict[str, dict] = field(default_factory=dict)
    population_by_admin1: list[dict] = field(default_factory=list)
    wind_radii_source: str = "gdacs"
    population_source: str = "worldpop_100m_constrained"
    calculated_at: str = ""
    warnings: list[str] = field(default_factory=list)


def compute_exposure(
    geometry_path: Path,
    worldpop_cache: Path,
    iso3_list: list[str] | None = None,
    raster_loader=None,
    wind_radii_path: Path | None = None,
    boundary_cache: Path | None = None,
    boundary_loader=None,
) -> EventExposure:
    """Compute A&A Cell population exposure for a TC event.

    Args:
        geometry_path: Path to GDACS geometry.geojson.
        worldpop_cache: Directory with cached WorldPop rasters.
        iso3_list: Countries to analyze (auto-detect if None).
        raster_loader: Optional callable(iso3, cache_dir) -> PopulationRaster.
        wind_radii_path: Path to KML-derived wind_radii.geojson (preferred).
        boundary_cache: Directory for cached admin boundaries.
        boundary_loader: Optional callable(iso3, level, cache_dir) -> list[dict].

    Returns:
        EventExposure with population by wind band, country, and admin1.
    """
    loader = raster_loader or _default_raster_loader

    # Try KML-derived wind radii first (primary source)
    wind_polygons = {}
    source_used = "none"

    if wind_radii_path and wind_radii_path.exists():
        with open(wind_radii_path, "r", encoding="utf-8") as f:
            kml_geojson = json.load(f)
        wind_polygons = _extract_kml_wind_polygons(kml_geojson)
        if wind_polygons:
            source_used = "gdacs_kml"

    # Fallback: parse original GeoJSON geometry
    if not wind_polygons and geometry_path.exists():
        with open(geometry_path, "r", encoding="utf-8") as f:
            geojson = json.load(f)
        wind_polygons = _extract_wind_polygons(geojson)
        if wind_polygons:
            source_used = "gdacs_geojson"

    # Fallback: alert envelopes from GeoJSON (Poly_Red/Orange/Green)
    if not wind_polygons and geometry_path.exists():
        with open(geometry_path, "r", encoding="utf-8") as f:
            geojson = json.load(f)
        wind_polygons = _extract_alert_envelopes(geojson)
        if wind_polygons:
            source_used = "gdacs_alert_envelopes"

    if not wind_polygons:
        return EventExposure(
            event_id="",
            event_name="",
            calculated_at=datetime.now(timezone.utc).isoformat(),
            warnings=[f"No wind radii polygons found (tried KML + GeoJSON)"],
        )

    # Build disjoint bands
    disjoint = _build_disjoint_bands(wind_polygons)

    # Detect affected countries from ISO3 list or geometry bbox
    countries = iso3_list or []

    # Compute population per band, per country, per admin1
    pop_by_band: dict[str, float] = {}
    pop_by_country: dict[str, dict[str, float]] = {}  # iso3 -> {band_id -> pop}
    admin1_rows: list[dict] = []
    warnings: list[str] = []

    # Load admin1 boundaries if boundary_cache provided
    admin1_by_country: dict[str, list[dict]] = {}
    if boundary_cache:
        from .boundaries import load_admin_boundaries
        _bdry_loader = boundary_loader or load_admin_boundaries
        for iso3 in countries:
            try:
                units = _bdry_loader(iso3, 1, boundary_cache)
                if units:
                    admin1_by_country[iso3] = units
            except Exception as e:
                warnings.append(f"Admin1 boundary load failed for {iso3}: {e}")

    for iso3 in countries:
        raster = loader(iso3, worldpop_cache)
        if raster is None:
            warnings.append(f"No WorldPop raster for {iso3}")
            continue

        country_pop: dict[str, float] = {}

        # --- COD-PS adjustment setup ---
        # First pass: compute raw WorldPop totals per admin1 (across all bands)
        # so we can derive scale factors before the main loop.
        admin1_units = admin1_by_country.get(iso3, [])
        scale_factors: dict[str, float] = {}
        if admin1_units and get_codps(iso3) is not None:
            wp_totals: dict[str, float] = {}
            for unit in admin1_units:
                unit_name = unit["name"]
                unit_geom = unit["geometry"]
                try:
                    raw_total = raster.zonal_sum(unit_geom)
                    wp_totals[unit_name] = raw_total
                except Exception:
                    wp_totals[unit_name] = 0.0
            scale_factors = compute_scale_factors(iso3, wp_totals)
            logger.info("COD-PS adjustment active for %s: %s",
                        iso3, {k: round(v, 3) for k, v in scale_factors.items()})

        try:
            for band_id in BAND_PRIORITY:
                band_geom = disjoint.get(band_id)
                if band_geom is None or band_geom.is_empty:
                    continue

                pop = raster.zonal_sum(band_geom)

                # If we have COD-PS factors and admin1 units, use adjusted
                # per-admin1 sums instead of the raw country-wide zonal sum.
                # This gives more accurate results because the adjustment is
                # applied per admin1 spatial unit.
                band_admin1_adjusted_total = 0.0
                has_admin1 = False

                if not admin1_units:
                    # No admin1 breakdown — use raw zonal sum
                    pass
                else:
                    band_bounds = band_geom.bounds
                    band_envelope = box(*band_bounds)
                    for unit in admin1_units:
                        unit_geom = unit["geometry"]
                        if not band_envelope.intersects(box(*unit_geom.bounds)):
                            continue
                        try:
                            clipped = band_geom.intersection(unit_geom)
                            if clipped.is_empty:
                                continue
                            unit_pop = raster.zonal_sum(clipped)
                            if unit_pop > 0:
                                has_admin1 = True
                                adjusted_pop = adjust_population(
                                    unit_pop, unit["name"], scale_factors,
                                )
                                band_admin1_adjusted_total += adjusted_pop
                                admin1_rows.append({
                                    "iso3": iso3,
                                    "admin1_name": unit["name"],
                                    "admin1_pcode": unit.get("pcode", ""),
                                    "band_id": band_id,
                                    "population": int(round(adjusted_pop)),
                                    "population_raw": int(round(unit_pop)),
                                    "codps_factor": round(
                                        scale_factors.get(unit["name"], 1.0), 3
                                    ),
                                    "area_km2": round(_approx_area_km2(clipped), 2),
                                })
                        except Exception as e:
                            logger.debug("Admin1 intersection failed for %s/%s/%s: %s",
                                         iso3, unit["name"], band_id, e)

                # Use admin1-adjusted total if available, else raw
                effective_pop = band_admin1_adjusted_total if has_admin1 else pop
                if effective_pop > 0:
                    pop_by_band[band_id] = pop_by_band.get(band_id, 0) + effective_pop
                    country_pop[band_id] = effective_pop

        finally:
            raster.close()

        if country_pop:
            pop_by_country[iso3] = {
                band_id: int(round(v)) for band_id, v in country_pop.items()
            }
            pop_by_country[iso3]["total"] = int(round(sum(country_pop.values())))

    # Build output
    bands = []
    total = 0
    pop_int: dict[str, int] = {}
    for band_id in BAND_PRIORITY:
        pop = int(round(pop_by_band.get(band_id, 0)))
        pop_int[band_id] = pop
        total += pop
        area = _approx_area_km2(disjoint.get(band_id))
        bands.append({
            "band_id": band_id,
            "population_exclusive": pop,
            "area_km2": round(area, 2),
        })

    result_warnings = warnings
    if source_used == "gdacs_alert_envelopes":
        result_warnings.append("Used alert envelopes as proxy (no wind radii in KML or GeoJSON)")

    return EventExposure(
        event_id="",
        event_name="",
        iso3_list=countries,
        bands=bands,
        total_population=total,
        population_by_band=pop_int,
        population_by_country=pop_by_country,
        population_by_admin1=admin1_rows,
        wind_radii_source=source_used,
        calculated_at=datetime.now(timezone.utc).isoformat(),
        warnings=result_warnings,
    )


def _extract_kml_wind_polygons(geojson: dict) -> dict[str, Any]:
    """Extract wind radii from KML-derived GeoJSON (wind_radii.geojson).

    Features already have a 'band_id' property set by kml_parser.
    Returns dict mapping band_id -> shapely geometry (merged if multiple).
    """
    features = geojson.get("features", [])
    raw: dict[str, list] = {}

    for feat in features:
        props = feat.get("properties", {})
        geom_data = feat.get("geometry")
        if not geom_data:
            continue

        band_id = props.get("band_id")
        if not band_id or band_id not in BAND_PRIORITY:
            continue

        try:
            geom = shape(geom_data)
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                continue
            raw.setdefault(band_id, []).append(geom)
        except Exception as e:
            logger.debug("Invalid KML geometry: %s", e)

    # Merge multiple polygons per band
    merged: dict[str, Any] = {}
    for band_id, geoms in raw.items():
        if len(geoms) == 1:
            merged[band_id] = geoms[0]
        else:
            merged[band_id] = unary_union(geoms)

    return merged


def _extract_alert_envelopes(geojson: dict) -> dict[str, Any]:
    """Extract alert envelope polygons from GDACS GeoJSON as fallback.

    Maps: Poly_Red -> wind_64kt, Poly_Orange -> wind_50kt, Poly_Green -> wind_34kt.
    Uses the largest polygon of each class (max area) as representative.
    """
    features = geojson.get("features", [])
    raw: dict[str, list] = {}

    ALERT_TO_BAND = {
        "Poly_Red": "wind_64kt",
        "Poly_Orange": "wind_50kt",
        "Poly_Green": "wind_34kt",
    }

    for feat in features:
        props = feat.get("properties", {})
        geom_data = feat.get("geometry")
        if not geom_data:
            continue

        cls = props.get("Class", "")
        band_id = ALERT_TO_BAND.get(cls)
        if not band_id:
            continue

        try:
            geom = shape(geom_data)
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                continue
            raw.setdefault(band_id, []).append(geom)
        except Exception as e:
            logger.debug("Invalid alert envelope geometry: %s", e)

    # Merge polygons per band
    merged: dict[str, Any] = {}
    for band_id, geoms in raw.items():
        if len(geoms) == 1:
            merged[band_id] = geoms[0]
        else:
            merged[band_id] = unary_union(geoms)

    return merged


def _extract_wind_polygons(geojson: dict) -> dict[str, Any]:
    """Extract wind radii polygons from GDACS GeoJSON.

    Returns dict mapping band_id -> shapely geometry (merged if multiple).
    """
    features = geojson.get("features", [])
    raw: dict[str, list] = {}

    for feat in features:
        props = feat.get("properties", {})
        geom_data = feat.get("geometry")
        if not geom_data:
            continue

        band_id = _classify_wind_band(props)
        if not band_id:
            continue

        try:
            geom = shape(geom_data)
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                continue
            raw.setdefault(band_id, []).append(geom)
        except Exception as e:
            logger.debug("Invalid geometry: %s", e)

    # Merge multiple polygons per band
    merged: dict[str, Any] = {}
    for band_id, geoms in raw.items():
        if len(geoms) == 1:
            merged[band_id] = geoms[0]
        else:
            merged[band_id] = unary_union(geoms)

    return merged


def _classify_wind_band(props: dict) -> str | None:
    """Classify a GeoJSON feature's properties into a wind band ID.

    GDACS uses various property schemas across events. This handles:
    - "class": "poly_34", "poly_50", "poly_64"
    - "Name": "Speed > 119 km/h", "Speed > 93 km/h", "Speed > 63 km/h"
    - "eventtype" or "type" containing speed references
    - "windspeed" numeric fields
    """
    # Check "class" property (most common in GDACS GeoJSON)
    cls = str(props.get("class", ""))
    if "64" in cls:
        return "wind_64kt"
    if "50" in cls:
        return "wind_50kt"
    if "34" in cls:
        return "wind_34kt"

    # Check "Name" property
    name = str(props.get("Name", props.get("name", "")))
    if "119" in name or "64" in name:
        return "wind_64kt"
    if "93" in name or "50" in name:
        return "wind_50kt"
    if "63" in name or "34" in name:
        return "wind_34kt"

    # Check polygon type
    ptype = str(props.get("polygonType", props.get("polygontype", "")))
    if "64" in ptype or "119" in ptype:
        return "wind_64kt"
    if "50" in ptype or "93" in ptype:
        return "wind_50kt"
    if "34" in ptype or "63" in ptype:
        return "wind_34kt"

    return None


def _build_disjoint_bands(raw_bands: dict[str, Any]) -> dict[str, Any]:
    """Build disjoint (non-overlapping) bands from nested wind radii.

    64kt is innermost, 50kt ring is 50kt minus 64kt, 34kt ring is 34kt minus 50kt.
    """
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


def _approx_area_km2(geometry: Any) -> float:
    """Approximate area in km² from a WGS84 geometry."""
    if geometry is None or geometry.is_empty:
        return 0.0
    # Rough: 1 degree ≈ 111 km at equator, scaled by cos(latitude)
    import math
    centroid = geometry.centroid
    lat_rad = math.radians(centroid.y)
    km_per_deg_lon = 111.32 * math.cos(lat_rad)
    km_per_deg_lat = 110.574
    area_deg2 = geometry.area
    return area_deg2 * km_per_deg_lon * km_per_deg_lat


def _default_raster_loader(iso3: str, cache_dir: Path):
    """Load or download WorldPop raster for a country."""
    path = download_raster(iso3, cache_dir)
    if path is None:
        return None
    try:
        return PopulationRaster(path)
    except Exception as e:
        logger.error("Failed to open raster for %s: %s", iso3, e)
        return None


def write_exposure_json(exposure: EventExposure, path: Path) -> None:
    """Write exposure result to JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(exposure)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
