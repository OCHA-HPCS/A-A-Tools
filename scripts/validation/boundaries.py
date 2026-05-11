"""Admin boundary loader for exposure breakdown.

Downloads admin level 0/1 boundaries from geoBoundaries API and caches
them locally. Used to disaggregate population exposure by country and
admin1 unit.

geoBoundaries API:
    https://www.geoboundaries.org/api/current/gbOpen/{ISO3}/ADM{level}/
"""

from __future__ import annotations

import json
import logging
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

from shapely.geometry import shape
from shapely.validation import make_valid

logger = logging.getLogger(__name__)

GEOBOUNDARIES_API = "https://www.geoboundaries.org/api/current/gbOpen"


def load_admin_boundaries(
    iso3: str,
    level: int,
    cache_dir: Path,
    http_getter=None,
) -> list[dict]:
    """Load admin boundaries for a country at given level.

    Returns list of dicts with 'name', 'pcode', 'iso3', 'level', 'geometry'.

    Args:
        iso3: ISO3 country code.
        level: Admin level (0 or 1).
        cache_dir: Directory to cache downloaded boundaries.
        http_getter: Optional HTTP getter for testing.

    Returns:
        List of admin unit dicts with shapely geometry.
    """
    getter = http_getter or _default_http_get
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{iso3.lower()}_adm{level}.geojson"

    # Try cache first
    if cache_path.exists():
        return _parse_geojson_boundaries(cache_path, iso3, level)

    # Download from geoBoundaries
    geojson = _download_geoboundaries(iso3, level, getter)
    if geojson:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(geojson, f, ensure_ascii=False)
        return _parse_geojson_boundaries(cache_path, iso3, level)

    logger.warning("No admin%d boundaries found for %s", level, iso3)
    return []


def _download_geoboundaries(iso3: str, level: int, getter) -> dict | None:
    """Download boundaries from geoBoundaries API."""
    api_url = f"{GEOBOUNDARIES_API}/{iso3}/ADM{level}/"
    try:
        text = getter(api_url)
        meta = json.loads(text)
    except Exception as e:
        logger.warning("geoBoundaries API failed for %s ADM%d: %s", iso3, level, e)
        return None

    # The API returns metadata with a gjDownloadURL
    geojson_url = meta.get("gjDownloadURL")
    if not geojson_url:
        logger.warning("No GeoJSON download URL for %s ADM%d", iso3, level)
        return None

    try:
        geojson_text = getter(geojson_url)
        return json.loads(geojson_text)
    except Exception as e:
        logger.warning("geoBoundaries GeoJSON download failed for %s ADM%d: %s", iso3, level, e)
        return None


def _parse_geojson_boundaries(
    path: Path, iso3: str, level: int,
) -> list[dict]:
    """Parse GeoJSON file into admin boundary dicts."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    units = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        geom_data = feat.get("geometry")
        if not geom_data:
            continue

        try:
            geom = shape(geom_data)
            if not geom.is_valid:
                geom = make_valid(geom)
            if geom.is_empty:
                continue
            # Simplify at load time for faster intersection.
            # Use finer tolerance for small island nations to preserve atolls.
            _SIDS_CODES = {"FSM", "MHL", "PLW", "KIR", "TUV", "NRU",
                           "TON", "WSM", "SLB", "VUT", "FJI", "MNP", "GUM"}
            tol = 0.0001 if iso3.upper() in _SIDS_CODES else 0.001
            geom = geom.simplify(tol, preserve_topology=True)
        except Exception as e:
            logger.debug("Invalid boundary geometry: %s", e)
            continue

        # geoBoundaries uses shapeName / shapeISO / shapeID
        name = (props.get("shapeName") or props.get("NAME_1")
                or props.get("ADM1_EN") or props.get("name") or "")
        pcode = (props.get("shapeID") or props.get("ADM1_PCODE")
                 or props.get("HASC_1") or props.get("pcode") or "")

        units.append({
            "name": name,
            "pcode": pcode,
            "iso3": iso3,
            "level": level,
            "geometry": geom,
        })

    logger.info("Loaded %d admin%d units for %s from %s", len(units), level, iso3, path.name)
    return units


def _default_http_get(url: str) -> str:
    """Fetch URL as string."""
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "AA-Tools-Validation/1.0",
    })
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")
