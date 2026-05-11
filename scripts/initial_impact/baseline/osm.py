"""OSM Overpass API adapter for infrastructure data.

Queries OpenStreetMap via Overpass for infrastructure features
(health, education, roads, airports, ports, bridges) within
a hazard bounding box. Includes retry logic for 429/504 errors
and local caching.

Roadmap ID: II-08.02
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import event_sources_dir

logger = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Standard infrastructure queries by layer
OVERPASS_QUERIES = {
    "health": """
        [out:json][timeout:120];
        (
            node["amenity"="hospital"]({bbox});
            node["amenity"="clinic"]({bbox});
            node["amenity"="doctors"]({bbox});
            node["amenity"="pharmacy"]({bbox});
            way["amenity"="hospital"]({bbox});
            way["amenity"="clinic"]({bbox});
        );
        out center;
    """,
    "education": """
        [out:json][timeout:120];
        (
            node["amenity"="school"]({bbox});
            node["amenity"="university"]({bbox});
            node["amenity"="college"]({bbox});
            node["amenity"="kindergarten"]({bbox});
            way["amenity"="school"]({bbox});
            way["amenity"="university"]({bbox});
        );
        out center;
    """,
    "roads": """
        [out:json][timeout:180];
        (
            way["highway"="primary"]({bbox});
            way["highway"="secondary"]({bbox});
            way["highway"="trunk"]({bbox});
            way["highway"="motorway"]({bbox});
        );
        out geom;
    """,
    "airports": """
        [out:json][timeout:60];
        (
            node["aeroway"="aerodrome"]({bbox});
            way["aeroway"="aerodrome"]({bbox});
            node["aeroway"="helipad"]({bbox});
        );
        out center;
    """,
    "ports": """
        [out:json][timeout:60];
        (
            node["harbour"="yes"]({bbox});
            node["amenity"="ferry_terminal"]({bbox});
            way["harbour"="yes"]({bbox});
            node["landuse"="harbour"]({bbox});
        );
        out center;
    """,
    "bridges": """
        [out:json][timeout:60];
        (
            way["bridge"="yes"]["highway"]({bbox});
        );
        out geom;
    """,
}

MAX_RETRIES = 3
RETRY_DELAYS = [30, 60, 120]  # seconds between retries


def query_overpass(
    bbox: tuple[float, float, float, float],
    layer: str,
    http_poster=None,
) -> dict:
    """Query Overpass API for a single infrastructure layer.

    Args:
        bbox: (south, west, north, east) bounding box.
        layer: Layer name (health, education, roads, airports, ports, bridges).
        http_poster: Optional HTTP poster for testing (data -> response_text).

    Returns:
        Overpass JSON response as dict.
    """
    if layer not in OVERPASS_QUERIES:
        raise ValueError(f"Unknown layer: {layer}. Available: {list(OVERPASS_QUERIES.keys())}")

    template = OVERPASS_QUERIES[layer]
    bbox_str = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
    query = template.replace("{bbox}", bbox_str).strip()

    poster = http_poster or _default_post

    for attempt in range(MAX_RETRIES):
        try:
            text = poster(query)
            return json.loads(text)
        except OverpassRateLimitError:
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_DELAYS[attempt]
                logger.warning(
                    "Overpass rate limited (attempt %d/%d), waiting %ds",
                    attempt + 1, MAX_RETRIES, delay,
                )
                time.sleep(delay)
            else:
                raise
        except OverpassTimeoutError:
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_DELAYS[attempt]
                logger.warning(
                    "Overpass timeout (attempt %d/%d), waiting %ds",
                    attempt + 1, MAX_RETRIES, delay,
                )
                time.sleep(delay)
            else:
                raise

    return {"elements": []}


def query_all_layers(
    bbox: tuple[float, float, float, float],
    slug: str,
    layers: list[str] | None = None,
    http_poster=None,
) -> dict[str, list[dict]]:
    """Query all infrastructure layers and cache results.

    Args:
        bbox: (south, west, north, east) bounding box.
        slug: Event slug for caching.
        layers: Optional subset of layers to query.
        http_poster: Optional HTTP poster for testing.

    Returns:
        Dict mapping layer name -> list of feature dicts.
    """
    target_layers = layers or list(OVERPASS_QUERIES.keys())
    cache_dir = _cache_dir(slug)
    cache_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, list[dict]] = {}

    for layer in target_layers:
        cache_file = cache_dir / f"osm_{layer}.json"

        # Use cache if available
        if cache_file.exists():
            logger.info("Using cached OSM data for %s/%s", slug, layer)
            with open(cache_file, encoding="utf-8") as f:
                data = json.load(f)
            results[layer] = data.get("elements", [])
            continue

        try:
            response = query_overpass(bbox, layer, http_poster=http_poster)
            elements = response.get("elements", [])
            results[layer] = elements

            # Cache raw response
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(response, f)

            logger.info("OSM %s: %d features", layer, len(elements))
        except (OverpassRateLimitError, OverpassTimeoutError) as e:
            logger.error("OSM query failed for %s: %s", layer, e)
            results[layer] = []

    return results


def extract_features(elements: list[dict], layer: str) -> list[dict]:
    """Extract standardized features from Overpass elements.

    Normalizes node/way/relation elements into a common format with
    lat/lon (or geometry for ways).

    Returns list of dicts with: osm_id, osm_type, lat, lon, name, tags.
    """
    features = []
    seen_ids = set()

    for el in elements:
        osm_id = el.get("id")
        osm_type = el.get("type")
        key = f"{osm_type}/{osm_id}"

        if key in seen_ids:
            continue
        seen_ids.add(key)

        tags = el.get("tags", {})
        name = tags.get("name", tags.get("name:en", ""))

        feature: dict[str, Any] = {
            "osm_id": osm_id,
            "osm_type": osm_type,
            "name": name,
            "layer": layer,
            "tags": tags,
        }

        # Get coordinates
        if osm_type == "node":
            feature["lat"] = el.get("lat")
            feature["lon"] = el.get("lon")
        elif osm_type == "way":
            # For ways with center (out center), use center coords
            center = el.get("center", {})
            if center:
                feature["lat"] = center.get("lat")
                feature["lon"] = center.get("lon")
            # For ways with geometry (out geom), store geometry
            geom = el.get("geometry")
            if geom:
                feature["geometry"] = geom

        features.append(feature)

    return features


def bbox_from_hazard_geometry(hazard_geom: dict) -> tuple[float, float, float, float]:
    """Extract bounding box from a hazard geometry.

    Returns (south, west, north, east) suitable for Overpass.
    """
    from shapely.geometry import shape

    # Try wind radii first (largest extent)
    wind_radii = hazard_geom.get("wind_radii", [])
    if wind_radii:
        from shapely.ops import unary_union

        geoms = []
        for wr in wind_radii:
            coords = wr.get("coordinates")
            gtype = wr.get("type")
            if coords and gtype:
                try:
                    g = shape({"type": gtype, "coordinates": coords})
                    if g.is_valid and not g.is_empty:
                        geoms.append(g)
                except Exception:
                    continue

        if geoms:
            union = unary_union(geoms)
            minx, miny, maxx, maxy = union.bounds
            return (miny, minx, maxy, maxx)

    # Fallback: track points with buffer
    track = hazard_geom.get("track", {})
    points = track.get("points", [])
    if points:
        lats = [p["lat"] for p in points if "lat" in p]
        lons = [p["lon"] for p in points if "lon" in p]
        if lats and lons:
            buffer = 2.0  # degree buffer
            return (
                min(lats) - buffer,
                min(lons) - buffer,
                max(lats) + buffer,
                max(lons) + buffer,
            )

    raise ValueError("Cannot determine bbox from hazard geometry")


def _cache_dir(slug: str) -> Path:
    """Cache directory for OSM data."""
    return event_sources_dir(slug) / "osm"


def _default_post(query: str) -> str:
    """Default HTTP POST to Overpass API."""
    import urllib.request

    data = f"data={query}".encode("utf-8")
    req = urllib.request.Request(OVERPASS_URL, data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise OverpassRateLimitError("Rate limited by Overpass") from e
        elif e.code == 504:
            raise OverpassTimeoutError("Overpass gateway timeout") from e
        raise


class OverpassRateLimitError(Exception):
    """Overpass API returned 429 Too Many Requests."""
    pass


class OverpassTimeoutError(Exception):
    """Overpass API returned 504 Gateway Timeout."""
    pass
