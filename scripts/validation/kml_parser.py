"""GDACS KML parser for TC wind radii extraction.

GDACS serves wind radii through KML (not the GeoJSON Polygons API).
The KML contains Placemarks with IDs like:
    TC_{eventid}_WindRadii_34_{timestamp}_{idx}   (34-knot wind field)
    TC_{eventid}_WindRadii_50_{timestamp}_{idx}   (50-knot wind field)
    TC_{eventid}_WindRadii_64_{timestamp}_{idx}   (64-knot wind field)

These are encoded as LineStrings that must be closed into Polygons.
Alert envelopes (Poly_Green, Poly_Orange, Poly_Red) are also extracted
as fallback hazard zones when wind radii are unavailable.

Based on approach from external_research/epic/crates/epic_provider_gdacs/.
"""

from __future__ import annotations

import json
import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# GDACS KML namespace
KML_NS = "{http://www.opengis.net/kml/2.2}"

# Map knot thresholds in placemark IDs to band IDs
WIND_RADII_BANDS = {
    "64": "wind_64kt",
    "50": "wind_50kt",
    "34": "wind_34kt",
}

# Wind speed thresholds for intensity classification (km/h)
SPEED_64KT = 119  # 64 kt ≈ 119 km/h
SPEED_50KT = 93   # 50 kt ≈ 93 km/h
SPEED_34KT = 63   # 34 kt ≈ 63 km/h


def fetch_kml(event_id: int | str, http_getter=None) -> str | None:
    """Fetch KML from GDACS for a TC event.

    Args:
        event_id: GDACS event ID.
        http_getter: Optional HTTP getter (for testing).

    Returns:
        KML content string, or None on failure.
    """
    import urllib.request

    url = (
        f"http://www.gdacs.org/kml.aspx"
        f"?profile=archive&eventid={event_id}&eventtype=TC"
    )
    logger.info("Fetching KML from: %s", url)

    getter = http_getter or _http_get
    try:
        return getter(url)
    except Exception as e:
        logger.warning("KML fetch failed for event %s: %s", event_id, e)
        return None


def _http_get(url: str, timeout: int = 60) -> str:
    """Fetch URL content as string."""
    import urllib.request
    req = urllib.request.Request(url, headers={"Accept": "application/xml"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def parse_kml_wind_radii(kml_content: str) -> dict[str, list[dict]]:
    """Parse GDACS KML and extract wind radii as GeoJSON features.

    Returns:
        Dict mapping band_id -> list of GeoJSON feature dicts.
        E.g. {"wind_34kt": [feature, ...], "wind_64kt": [...]}
    """
    try:
        root = ET.fromstring(kml_content)
    except ET.ParseError as e:
        logger.error("KML parse error: %s", e)
        return {}

    features_by_band: dict[str, list[dict]] = {}
    placemark_count = 0
    wind_count = 0

    # Find all Placemarks (may be nested in Folders/Documents)
    for placemark in root.iter(f"{KML_NS}Placemark"):
        placemark_count += 1
        pm_id = placemark.get("id", "")
        name_el = placemark.find(f"{KML_NS}name")
        pm_name = name_el.text.strip() if name_el is not None and name_el.text else ""

        # Check if this is a WindRadii feature
        band_id = _classify_placemark_band(pm_id, pm_name)
        if not band_id:
            continue

        # Extract coordinates from LineString or Polygon
        coords = _extract_coordinates(placemark)
        if not coords or len(coords) < 3:
            continue

        # Close ring if not already closed
        if coords[0] != coords[-1]:
            coords.append(coords[0])

        # Filter degenerate polygons (all same point)
        unique = set(tuple(c) for c in coords)
        if len(unique) < 3:
            logger.debug("Skipping degenerate wind radii polygon: %s", pm_id)
            continue

        # Build GeoJSON feature
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
            "properties": {
                "band_id": band_id,
                "placemark_id": pm_id,
                "original_name": pm_name,
                "source": "gdacs_kml",
                "wind_speed_kmh": _extract_wind_speed(pm_id, pm_name),
            },
        }

        features_by_band.setdefault(band_id, []).append(feature)
        wind_count += 1

    logger.info(
        "KML parsed: %d placemarks, %d wind radii features across %d bands",
        placemark_count, wind_count, len(features_by_band),
    )
    return features_by_band


def parse_kml_alert_envelopes(kml_content: str) -> dict[str, list[dict]]:
    """Parse GDACS KML and extract alert envelope polygons as fallback.

    Returns:
        Dict mapping alert level -> list of GeoJSON feature dicts.
        E.g. {"alert_red": [...], "alert_orange": [...], "alert_green": [...]}
    """
    try:
        root = ET.fromstring(kml_content)
    except ET.ParseError as e:
        logger.error("KML parse error: %s", e)
        return {}

    features: dict[str, list[dict]] = {}

    for placemark in root.iter(f"{KML_NS}Placemark"):
        pm_id = placemark.get("id", "")
        name_el = placemark.find(f"{KML_NS}name")
        pm_name = name_el.text.strip() if name_el is not None and name_el.text else ""

        # Alert envelopes have IDs/names containing Red/Orange/Green
        alert_level = None
        id_upper = pm_id.upper()
        if "RED" in id_upper:
            alert_level = "alert_red"
        elif "ORANGE" in id_upper:
            alert_level = "alert_orange"
        elif "GREEN" in id_upper:
            alert_level = "alert_green"
        else:
            continue

        coords = _extract_coordinates(placemark)
        if not coords or len(coords) < 3:
            continue

        if coords[0] != coords[-1]:
            coords.append(coords[0])

        unique = set(tuple(c) for c in coords)
        if len(unique) < 3:
            continue

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
            "properties": {
                "alert_level": alert_level,
                "placemark_id": pm_id,
                "original_name": pm_name,
                "source": "gdacs_kml",
            },
        }

        features.setdefault(alert_level, []).append(feature)

    return features


def kml_to_geojson(kml_content: str) -> dict:
    """Convert GDACS KML to GeoJSON FeatureCollection with wind radii.

    Primary: wind radii from WindRadii placemarks.
    Fallback: alert envelopes mapped to approximate wind bands:
        Red -> wind_64kt, Orange -> wind_50kt, Green -> wind_34kt.

    Returns:
        GeoJSON FeatureCollection dict.
    """
    wind_radii = parse_kml_wind_radii(kml_content)

    all_features = []
    has_wind_radii = False

    # Add wind radii features
    for band_id, feats in wind_radii.items():
        all_features.extend(feats)
        has_wind_radii = True

    # If no wind radii found, use alert envelopes as fallback
    if not has_wind_radii:
        logger.info("No wind radii in KML, using alert envelopes as fallback")
        envelopes = parse_kml_alert_envelopes(kml_content)

        # Map alert levels to approximate wind bands
        alert_to_band = {
            "alert_red": "wind_64kt",
            "alert_orange": "wind_50kt",
            "alert_green": "wind_34kt",
        }

        for alert_level, feats in envelopes.items():
            band_id = alert_to_band.get(alert_level)
            if band_id:
                for feat in feats:
                    feat["properties"]["band_id"] = band_id
                    feat["properties"]["is_fallback"] = True
                all_features.extend(feats)

    return {
        "type": "FeatureCollection",
        "features": all_features,
        "properties": {
            "source": "gdacs_kml",
            "has_wind_radii": has_wind_radii,
            "feature_count": len(all_features),
        },
    }


def _classify_placemark_band(pm_id: str, pm_name: str) -> str | None:
    """Classify a KML Placemark into a wind band ID.

    Checks placemark ID for WindRadii_34, WindRadii_50, WindRadii_64 patterns.
    Falls back to checking name for wind speed values.
    """
    # Primary: check placemark ID (e.g. TC_1001238_WindRadii_34_2511280600_5)
    if "WindRadii" in pm_id:
        for kt, band in WIND_RADII_BANDS.items():
            # Match WindRadii_34, WindRadii_50, WindRadii_64
            if f"WindRadii_{kt}" in pm_id:
                return band

        # Try extracting numeric value after WindRadii_
        m = re.search(r"WindRadii_(\d+)", pm_id)
        if m:
            kt_val = int(m.group(1))
            if kt_val >= 64:
                return "wind_64kt"
            elif kt_val >= 50:
                return "wind_50kt"
            elif kt_val >= 34:
                return "wind_34kt"

    # Fallback: check name for speed in km/h
    name_lower = pm_name.lower()
    m = re.search(r"(\d+)\s*km/h", name_lower)
    if m:
        speed = int(m.group(1))
        if speed >= SPEED_64KT:
            return "wind_64kt"
        elif speed >= SPEED_50KT:
            return "wind_50kt"
        elif speed >= SPEED_34KT:
            return "wind_34kt"

    # Check name for knot values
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


def _extract_coordinates(placemark) -> list[list[float]]:
    """Extract coordinate ring from a KML Placemark.

    Handles LineString and Polygon geometries.
    """
    coords = []

    # Try LineString first (GDACS commonly uses LineString for wind radii)
    for ls in placemark.iter(f"{KML_NS}LineString"):
        coord_el = ls.find(f"{KML_NS}coordinates")
        if coord_el is not None and coord_el.text:
            coords = _parse_kml_coords(coord_el.text)
            if coords:
                return coords

    # Try Polygon
    for poly in placemark.iter(f"{KML_NS}Polygon"):
        outer = poly.find(f"{KML_NS}outerBoundaryIs")
        if outer is not None:
            ring = outer.find(f"{KML_NS}LinearRing")
            if ring is not None:
                coord_el = ring.find(f"{KML_NS}coordinates")
                if coord_el is not None and coord_el.text:
                    coords = _parse_kml_coords(coord_el.text)
                    if coords:
                        return coords

    return coords


def _parse_kml_coords(coord_str: str) -> list[list[float]]:
    """Parse KML coordinate string into list of [lon, lat] pairs.

    KML format: lon,lat,alt lon,lat,alt ...
    """
    ring = []
    for tuple_str in coord_str.strip().split():
        parts = tuple_str.split(",")
        if len(parts) >= 2:
            try:
                lon = float(parts[0])
                lat = float(parts[1])
                ring.append([lon, lat])
            except ValueError:
                continue
    return ring


def _extract_wind_speed(pm_id: str, pm_name: str) -> int:
    """Extract wind speed in km/h from placemark ID or name."""
    # From ID: WindRadii_34 -> 34kt -> 63 km/h
    m = re.search(r"WindRadii_(\d+)", pm_id)
    if m:
        kt = int(m.group(1))
        return int(kt * 1.852)

    # From name: "120 km/h" or "64kt"
    m = re.search(r"(\d+)\s*km/h", pm_name)
    if m:
        return int(m.group(1))

    m = re.search(r"(\d+)\s*kt", pm_name.lower())
    if m:
        return int(int(m.group(1)) * 1.852)

    return 0
