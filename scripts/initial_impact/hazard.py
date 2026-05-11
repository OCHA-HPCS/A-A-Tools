"""GDACS hazard product downloader and KML geometry parser.

Downloads raw GDACS products (GeoJSON, KML, CAP) and parses KML into
normalized hazard geometry for exposure analysis.

Roadmap IDs: II-04.01, II-04.02
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import event_sources_dir, hazard_geometry_file
from .schemas import (
    HazardGeometry,
    SourceRecord,
    _write_json,
    write_schema_json,
)

logger = logging.getLogger(__name__)

# GDACS URL templates
GDACS_GEOJSON_URL = (
    "https://www.gdacs.org/contentdata/resources/{event_type}/{event_id}/"
    "geojson_{event_id}_{episode_id}.geojson"
)
GDACS_KML_URL = (
    "https://www.gdacs.org/contentdata/resources/{event_type}/{event_id}/"
    "kml_{event_id}_{episode_id}.kml"
)
GDACS_CAP_URL = (
    "https://www.gdacs.org/contentdata/resources/{event_type}/{event_id}/"
    "cap_{event_id}_{episode_id}.cap"
)
GDACS_EVENT_DATA_URL = (
    "https://www.gdacs.org/gdacsapi/api/events/geteventdata"
    "?eventtype={event_type}&eventid={event_id}"
)

# KML namespaces
KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}


def download_gdacs_products(
    slug: str,
    event_id: int,
    episode_id: int,
    event_type: str = "TC",
    http_getter=None,
) -> list[SourceRecord]:
    """Download raw GDACS products and return source records.

    Products: GeoJSON, KML, CAP, event data JSON.
    Files stored under data/events/{slug}/sources/gdacs/
    """
    getter = http_getter or _default_http_get
    gdacs_dir = event_sources_dir(slug) / "gdacs"
    gdacs_dir.mkdir(parents=True, exist_ok=True)

    sources: list[SourceRecord] = []
    now = datetime.now(timezone.utc).isoformat()

    products = [
        (
            "geojson",
            GDACS_GEOJSON_URL.format(
                event_type=event_type, event_id=event_id, episode_id=episode_id
            ),
            f"gdacs_polygons_{event_id}_{episode_id}.geojson",
            "geojson",
        ),
        (
            "kml",
            GDACS_KML_URL.format(
                event_type=event_type, event_id=event_id, episode_id=episode_id
            ),
            f"gdacs_event_{event_id}_{episode_id}.kml",
            "kml",
        ),
        (
            "cap",
            GDACS_CAP_URL.format(
                event_type=event_type, event_id=event_id, episode_id=episode_id
            ),
            f"gdacs_cap_{event_id}_{episode_id}.cap",
            "json",
        ),
        (
            "event_data",
            GDACS_EVENT_DATA_URL.format(
                event_type=event_type, event_id=event_id
            ),
            f"gdacs_event_data_{event_id}.json",
            "json",
        ),
    ]

    for product_name, url, filename, file_type in products:
        dest = gdacs_dir / filename
        try:
            data = getter(url)
            if isinstance(data, str):
                data = data.encode("utf-8")
            dest.write_bytes(data)
            sources.append(
                SourceRecord(
                    source_id=f"gdacs-{product_name}-{event_id}-{episode_id}",
                    event_slug=slug,
                    source_type="gdacs",
                    title=f"GDACS {product_name} for event {event_id}",
                    url=url,
                    local_path=str(dest),
                    file_type=file_type,
                    retrieved_at=now,
                    reliability="primary",
                    relevance="high",
                    provider_metadata={
                        "product": product_name,
                        "event_id": event_id,
                        "episode_id": episode_id,
                    },
                )
            )
            logger.info("Downloaded GDACS %s -> %s", product_name, dest)
        except Exception as e:
            logger.warning("Failed to download GDACS %s: %s", product_name, e)

    return sources


# =============================================================================
# KML Parser
# =============================================================================


def parse_kml(kml_text: str) -> list[dict]:
    """Parse GDACS KML into a list of normalized feature dicts.

    Features are classified as:
      - track_point: Point geometry from Placemark
      - track_segment: LineString that is NOT closed
      - wind_field: Closed LineString or Polygon with wind threshold
      - cone: Closed LineString or Polygon classified as cone
      - alert_envelope: Other polygon features (Green/Orange/Red/Affected)

    Degenerate polygons (< 3 unique coordinates) are filtered out.
    """
    try:
        root = ET.fromstring(kml_text)
    except ET.ParseError as e:
        logger.error("KML parse error: %s", e)
        return []

    features: list[dict] = []
    warnings: list[str] = []

    for placemark in root.iter("{http://www.opengis.net/kml/2.2}Placemark"):
        name = _kml_text(placemark, "kml:name", KML_NS) or ""
        desc = _kml_text(placemark, "kml:description", KML_NS) or ""

        # Parse coordinates from Point, LineString, or Polygon
        point_el = placemark.find(".//kml:Point/kml:coordinates", KML_NS)
        line_el = placemark.find(".//kml:LineString/kml:coordinates", KML_NS)
        poly_outer = placemark.find(
            ".//kml:Polygon/kml:outerBoundaryIs/kml:LinearRing/kml:coordinates",
            KML_NS,
        )

        if point_el is not None and point_el.text:
            coords = _parse_kml_coords(point_el.text.strip())
            if coords:
                features.append({
                    "feature_type": "track_point",
                    "name": name,
                    "geometry": {"type": "Point", "coordinates": coords[0]},
                    "properties": _extract_properties(name, desc),
                })

        elif poly_outer is not None and poly_outer.text:
            coords = _parse_kml_coords(poly_outer.text.strip())
            feature = _classify_polygon(coords, name, desc, warnings)
            if feature:
                features.append(feature)

        elif line_el is not None and line_el.text:
            coords = _parse_kml_coords(line_el.text.strip())
            if not coords:
                continue

            # Check if it's a closed LineString (GDACS encodes wind radii this way)
            if _is_closed(coords) and len(set(tuple(c) for c in coords)) >= 3:
                feature = _classify_polygon(coords, name, desc, warnings)
                if feature:
                    features.append(feature)
            elif _is_closed(coords):
                # Closed but degenerate (< 3 unique coords) — filter out
                warnings.append(
                    f"Degenerate closed linestring filtered: '{name}'"
                )
            else:
                features.append({
                    "feature_type": "track_segment",
                    "name": name,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coords,
                    },
                    "properties": _extract_properties(name, desc),
                })

    if warnings:
        logger.warning("KML parse warnings: %s", "; ".join(warnings))

    return features


def kml_features_to_hazard_geometry(
    features: list[dict],
    slug: str,
    source_url: str | None = None,
) -> HazardGeometry:
    """Convert parsed KML features into a HazardGeometry schema object."""
    track_points = []
    wind_radii = []
    cones = []
    alert_polygons = []

    for f in features:
        ft = f["feature_type"]
        entry = {
            "name": f.get("name", ""),
            "type": f["geometry"]["type"],
            "coordinates": f["geometry"]["coordinates"],
            "properties": f.get("properties", {}),
        }
        if ft == "track_point":
            track_points.append(entry)
        elif ft == "track_segment":
            track_points.append(entry)
        elif ft == "wind_field":
            entry["band_id"] = f.get("band_id")
            wind_radii.append(entry)
        elif ft == "cone":
            cones.append(entry)
        elif ft == "alert_envelope":
            alert_polygons.append(entry)

    bbox = _compute_features_bbox(features)

    return HazardGeometry(
        event_slug=slug,
        source_provider="gdacs",
        geometry_type="TC",
        track_points=track_points,
        wind_radii=wind_radii,
        cones=cones,
        alert_polygons=alert_polygons,
        bbox=bbox,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        source_url=source_url,
    )


# =============================================================================
# Internal helpers
# =============================================================================


def _default_http_get(url: str) -> bytes:
    """Default HTTP GET returning bytes."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def _parse_kml_coords(text: str) -> list[list[float]]:
    """Parse KML coordinate string into [[lon, lat, alt?], ...]."""
    coords = []
    for token in text.split():
        parts = token.strip().split(",")
        if len(parts) >= 2:
            try:
                lon = float(parts[0])
                lat = float(parts[1])
                alt = float(parts[2]) if len(parts) > 2 else 0.0
                coords.append([lon, lat, alt])
            except (ValueError, IndexError):
                continue
    return coords


def _is_closed(coords: list[list[float]], tolerance: float = 1e-6) -> bool:
    """Check if a coordinate ring is closed (first == last)."""
    if len(coords) < 2:
        return False
    return (
        abs(coords[0][0] - coords[-1][0]) < tolerance
        and abs(coords[0][1] - coords[-1][1]) < tolerance
    )


def _classify_polygon(
    coords: list[list[float]],
    name: str,
    desc: str,
    warnings: list[str],
) -> dict | None:
    """Classify a polygon feature from its name and coordinates."""
    unique = set(tuple(c[:2]) for c in coords)
    if len(unique) < 3:
        warnings.append(f"Degenerate polygon filtered: '{name}' ({len(unique)} unique coords)")
        return None

    # Ensure closed ring for GeoJSON
    ring = [c[:2] for c in coords]
    if ring[0] != ring[-1]:
        ring.append(ring[0])

    name_lower = name.lower()
    props = _extract_properties(name, desc)
    band_id = _detect_wind_band(name_lower)

    if band_id:
        return {
            "feature_type": "wind_field",
            "band_id": band_id,
            "name": name,
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": props,
        }
    elif "cone" in name_lower:
        return {
            "feature_type": "cone",
            "name": name,
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": props,
        }
    else:
        return {
            "feature_type": "alert_envelope",
            "name": name,
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": props,
        }


def _detect_wind_band(name_lower: str) -> str | None:
    """Detect wind threshold band from feature name."""
    # GDACS uses names like "WindRadii_34", "34kt", "Wind34", etc.
    if "64" in name_lower and ("wind" in name_lower or "kt" in name_lower or "radii" in name_lower):
        return "wind_64kt"
    if "50" in name_lower and ("wind" in name_lower or "kt" in name_lower or "radii" in name_lower):
        return "wind_50kt"
    if "34" in name_lower and ("wind" in name_lower or "kt" in name_lower or "radii" in name_lower):
        return "wind_34kt"
    # Try regex for patterns like "WindRadii_34" or "34kts"
    m = re.search(r"(\d+)\s*kt", name_lower)
    if m:
        kt = int(m.group(1))
        if kt >= 64:
            return "wind_64kt"
        elif kt >= 50:
            return "wind_50kt"
        elif kt >= 34:
            return "wind_34kt"
    return None


def _extract_properties(name: str, desc: str) -> dict:
    """Extract properties from Placemark name and description."""
    props: dict[str, Any] = {"name": name}
    if desc:
        props["description"] = desc
    return props


def _kml_text(elem: ET.Element, tag: str, ns: dict) -> str | None:
    """Get text of a KML child element."""
    child = elem.find(tag, ns)
    if child is not None and child.text:
        return child.text.strip()
    return None


def _compute_features_bbox(features: list[dict]) -> list[float]:
    """Compute bounding box from parsed features."""
    all_coords: list[list[float]] = []
    for f in features:
        geom = f.get("geometry", {})
        _flatten_coords(geom.get("coordinates", []), all_coords)

    if not all_coords:
        return []
    lons = [c[0] for c in all_coords]
    lats = [c[1] for c in all_coords]
    return [min(lons), min(lats), max(lons), max(lats)]


def _flatten_coords(obj: Any, result: list) -> None:
    """Recursively flatten coordinate arrays."""
    if not obj:
        return
    if isinstance(obj[0], (int, float)):
        result.append(obj[:2])
    else:
        for item in obj:
            _flatten_coords(item, result)
