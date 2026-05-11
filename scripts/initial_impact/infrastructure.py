"""Infrastructure exposure: facilities and roads within hazard bands.

Counts infrastructure features (health, education, airports, ports, bridges)
per admin unit and band, and computes road length (km) intersecting each band.

Roadmap ID: II-08.03
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .overlay import ExposureRecord, BAND_PRIORITY

logger = logging.getLogger(__name__)


@dataclass
class InfraExposure:
    """Infrastructure exposure for one admin unit."""

    admin_pcode: str
    admin_name: str
    iso3: str
    facilities_by_band: dict[str, dict[str, int]] = field(default_factory=dict)
    road_km_by_band: dict[str, float] = field(default_factory=dict)
    total_facilities: dict[str, int] = field(default_factory=dict)
    total_road_km: float = 0.0


@dataclass
class InfraFeature:
    """A single infrastructure feature (point or line)."""

    layer: str  # health, education, roads, airports, ports, bridges
    name: str
    lat: float | None = None
    lon: float | None = None
    geometry: Any = None  # shapely LineString for roads
    osm_id: int | None = None
    source: str = "osm"  # osm or cod-ps


def compute_infra_exposure(
    exposure_records: list[ExposureRecord],
    features: list[InfraFeature],
) -> list[InfraExposure]:
    """Compute infrastructure exposure per admin/band.

    For point features (health, education, airports, ports, bridges):
        Counts features within each admin/band intersection geometry.

    For line features (roads):
        Computes length (km) of road segments intersecting each admin/band geometry.

    Args:
        exposure_records: From overlay (with intersection_geometries).
        features: Infrastructure features (points/lines).

    Returns:
        List of InfraExposure results.
    """
    from shapely.geometry import Point

    # Separate point and line features
    point_features = [f for f in features if f.geometry is None and f.lat is not None]
    line_features = [f for f in features if f.geometry is not None]

    results: list[InfraExposure] = []

    for rec in exposure_records:
        facilities_by_band: dict[str, dict[str, int]] = {}
        road_km_by_band: dict[str, float] = {}
        total_facilities: dict[str, int] = {}

        for band_id in BAND_PRIORITY:
            band_geom = rec.intersection_geometries.get(band_id)
            if band_geom is None or band_geom.is_empty:
                continue

            # Count point features in this admin/band
            band_counts: dict[str, int] = {}
            for feat in point_features:
                pt = Point(feat.lon, feat.lat)
                if band_geom.contains(pt):
                    layer = feat.layer
                    band_counts[layer] = band_counts.get(layer, 0) + 1
                    total_facilities[layer] = total_facilities.get(layer, 0) + 1

            if band_counts:
                facilities_by_band[band_id] = band_counts

            # Compute road km in this admin/band
            road_km = 0.0
            for feat in line_features:
                if feat.layer != "roads":
                    continue
                try:
                    if not band_geom.intersects(feat.geometry):
                        continue
                    clipped = band_geom.intersection(feat.geometry)
                    if not clipped.is_empty:
                        road_km += _line_length_km(clipped)
                except Exception as e:
                    logger.debug("Road intersection failed: %s", e)

            if road_km > 0:
                road_km_by_band[band_id] = round(road_km, 2)

        total_road_km = sum(road_km_by_band.values())

        results.append(InfraExposure(
            admin_pcode=rec.admin_pcode,
            admin_name=rec.admin_name,
            iso3=rec.iso3,
            facilities_by_band=facilities_by_band,
            road_km_by_band=road_km_by_band,
            total_facilities=total_facilities,
            total_road_km=round(total_road_km, 2),
        ))

    return results


def features_from_osm_elements(elements_by_layer: dict[str, list[dict]]) -> list[InfraFeature]:
    """Convert OSM Overpass elements to InfraFeature objects.

    Args:
        elements_by_layer: Dict from osm.query_all_layers().

    Returns:
        List of InfraFeature objects.
    """
    from shapely.geometry import LineString

    features: list[InfraFeature] = []

    for layer, elements in elements_by_layer.items():
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name", tags.get("name:en", ""))
            osm_id = el.get("id")
            osm_type = el.get("type")

            if osm_type == "node":
                lat = el.get("lat")
                lon = el.get("lon")
                if lat is not None and lon is not None:
                    features.append(InfraFeature(
                        layer=layer,
                        name=name,
                        lat=lat,
                        lon=lon,
                        osm_id=osm_id,
                        source="osm",
                    ))
            elif osm_type == "way":
                center = el.get("center", {})
                geom_data = el.get("geometry")

                if layer == "roads" and geom_data:
                    # Build LineString from way geometry
                    coords = [(pt["lon"], pt["lat"]) for pt in geom_data
                              if "lat" in pt and "lon" in pt]
                    if len(coords) >= 2:
                        try:
                            line = LineString(coords)
                            features.append(InfraFeature(
                                layer=layer,
                                name=name,
                                geometry=line,
                                osm_id=osm_id,
                                source="osm",
                            ))
                        except Exception:
                            pass
                elif center:
                    features.append(InfraFeature(
                        layer=layer,
                        name=name,
                        lat=center.get("lat"),
                        lon=center.get("lon"),
                        osm_id=osm_id,
                        source="osm",
                    ))

    return features


def merge_infra_into_exposure(
    exposure_records: list[ExposureRecord],
    infra_results: list[InfraExposure],
) -> list[dict]:
    """Merge infrastructure exposure into output rows.

    Adds columns: health_facilities, education_facilities, airports,
    ports, bridges (per band and total), road_km (per band and total).
    """
    infra_by_pcode = {r.admin_pcode: r for r in infra_results}

    merged = []
    for rec in exposure_records:
        row: dict[str, Any] = {
            "admin_pcode": rec.admin_pcode,
            "admin_name": rec.admin_name,
            "iso3": rec.iso3,
        }

        infra = infra_by_pcode.get(rec.admin_pcode)
        if infra:
            # Total counts
            row["health_facilities_total"] = infra.total_facilities.get("health", 0)
            row["education_facilities_total"] = infra.total_facilities.get("education", 0)
            row["airports_total"] = infra.total_facilities.get("airports", 0)
            row["ports_total"] = infra.total_facilities.get("ports", 0)
            row["bridges_total"] = infra.total_facilities.get("bridges", 0)
            row["road_km_total"] = infra.total_road_km

            # Per-band counts
            for band_id in BAND_PRIORITY:
                band_fac = infra.facilities_by_band.get(band_id, {})
                row[f"health_{band_id}"] = band_fac.get("health", 0)
                row[f"education_{band_id}"] = band_fac.get("education", 0)
                row[f"airports_{band_id}"] = band_fac.get("airports", 0)
                row[f"ports_{band_id}"] = band_fac.get("ports", 0)
                row[f"bridges_{band_id}"] = band_fac.get("bridges", 0)
                row[f"road_km_{band_id}"] = infra.road_km_by_band.get(band_id, 0.0)
        else:
            row["health_facilities_total"] = 0
            row["education_facilities_total"] = 0
            row["airports_total"] = 0
            row["ports_total"] = 0
            row["bridges_total"] = 0
            row["road_km_total"] = 0.0
            for band_id in BAND_PRIORITY:
                row[f"health_{band_id}"] = 0
                row[f"education_{band_id}"] = 0
                row[f"airports_{band_id}"] = 0
                row[f"ports_{band_id}"] = 0
                row[f"bridges_{band_id}"] = 0
                row[f"road_km_{band_id}"] = 0.0

        merged.append(row)

    return merged


def _line_length_km(geom: Any) -> float:
    """Approximate line length in km for EPSG:4326 geometry.

    Uses haversine approximation based on midpoint latitude.
    """
    import math

    if geom.is_empty:
        return 0.0

    bounds = geom.bounds
    mid_lat = (bounds[1] + bounds[3]) / 2.0
    lat_rad = math.radians(mid_lat)

    # Approximate degrees to km
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * math.cos(lat_rad)

    # Get length in degrees and convert
    length_deg = geom.length
    # Approximate: use average of lat/lon scales
    avg_km_per_deg = (km_per_deg_lat + km_per_deg_lon) / 2.0
    return length_deg * avg_km_per_deg
