"""HDX (Humanitarian Data Exchange) dataset search helper.

Searches the HDX CKAN API for COD-AB and other humanitarian datasets
by ISO3 country code.

Roadmap ID: II-06.02
"""

from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

HDX_API_BASE = "https://data.humdata.org/api/3"
HDX_DATASET_SEARCH = f"{HDX_API_BASE}/action/package_search"
HDX_DATASET_SHOW = f"{HDX_API_BASE}/action/package_show"

# Preferred format order for COD-AB downloads
FORMAT_PREFERENCE = ["gpkg", "gdb", "shp", "geojson"]


def search_cod_ab(iso3: str, http_getter=None) -> list[dict]:
    """Search HDX for COD-AB datasets for a given country.

    Searches by dataset name pattern `cod-ab-{iso3}`.

    Args:
        iso3: ISO3 country code (e.g., "FSM").
        http_getter: Optional HTTP getter for testing (url -> str/bytes).

    Returns:
        List of dataset metadata dicts with keys:
            name, title, url, resources (list of resource dicts),
            organization, last_modified, cod_level.
    """
    getter = http_getter or _default_http_get
    iso_lower = iso3.lower()
    query = f"name:cod-ab-{iso_lower}"

    url = f"{HDX_DATASET_SEARCH}?q={_url_encode(query)}&rows=10"
    try:
        raw = getter(url)
        data = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception as e:
        logger.error("HDX search failed for %s: %s", iso3, e)
        return []

    results = data.get("result", {}).get("results", [])

    datasets = []
    for pkg in results:
        resources = _extract_resources(pkg.get("resources", []))
        ds = {
            "name": pkg.get("name", ""),
            "title": pkg.get("title", ""),
            "url": f"https://data.humdata.org/dataset/{pkg.get('name', '')}",
            "organization": pkg.get("organization", {}).get("title", ""),
            "last_modified": pkg.get("metadata_modified", ""),
            "cod_level": _detect_cod_level(pkg),
            "resources": resources,
        }
        datasets.append(ds)

    return datasets


def find_best_resource(resources: list[dict]) -> dict | None:
    """Select the best resource from an HDX dataset based on format preference.

    Preferred order: GPKG > GDB > SHP > GeoJSON.

    Returns the best resource dict, or None if no suitable resource found.
    """
    if not resources:
        return None

    format_map: dict[str, dict] = {}
    for r in resources:
        fmt = (r.get("format") or "").lower()
        if fmt not in format_map:
            format_map[fmt] = r

    for preferred in FORMAT_PREFERENCE:
        if preferred in format_map:
            return format_map[preferred]

    # Fallback: return first resource with a download URL
    for r in resources:
        if r.get("download_url"):
            return r

    return None


def get_dataset_details(dataset_name: str, http_getter=None) -> dict | None:
    """Fetch full details for an HDX dataset by name.

    Args:
        dataset_name: HDX dataset name (e.g., "cod-ab-fsm").
        http_getter: Optional HTTP getter for testing.

    Returns:
        Full dataset dict from HDX API, or None on failure.
    """
    getter = http_getter or _default_http_get
    url = f"{HDX_DATASET_SHOW}?id={_url_encode(dataset_name)}"
    try:
        raw = getter(url)
        data = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception as e:
        logger.error("HDX dataset fetch failed for %s: %s", dataset_name, e)
        return None

    if data.get("success"):
        return data.get("result")
    return None


# --- Internal helpers ---


def _extract_resources(resources: list[dict]) -> list[dict]:
    """Extract relevant metadata from HDX resource list."""
    result = []
    for r in resources:
        fmt = (r.get("format") or "").lower()
        result.append({
            "id": r.get("id", ""),
            "name": r.get("name", ""),
            "format": fmt,
            "download_url": r.get("url", ""),
            "file_size": r.get("size"),
            "last_modified": r.get("last_modified", ""),
        })
    return result


def _detect_cod_level(pkg: dict) -> str | None:
    """Detect COD classification level from dataset metadata."""
    tags = [t.get("name", "").lower() for t in pkg.get("tags", [])]

    # Check all tags for most specific match first
    has_enhanced = any("cod-enhanced" in tag for tag in tags)
    has_standard = any("cod-standard" in tag for tag in tags)
    has_cod = any("cod" in tag for tag in tags)

    if has_enhanced:
        return "enhanced"
    if has_standard:
        return "standard"
    if has_cod:
        return "standard"

    # Check title/notes
    title = (pkg.get("title") or "").lower()
    if "cod" in title:
        return "standard"
    return None


def _default_http_get(url: str) -> str:
    """Default HTTP GET returning string."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def _url_encode(text: str) -> str:
    """Minimal URL encoding for query parameters."""
    return text.replace(" ", "%20").replace(":", "%3A")
