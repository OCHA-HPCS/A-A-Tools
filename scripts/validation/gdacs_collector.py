"""GDACS historical TC event collector.

Queries the GDACS API for tropical cyclone events in the Pacific region
over a specified time range. Downloads event data, episode data, and
GeoJSON wind radii geometry for each event.

Outputs:
    data/validation/gdacs_events.json     — event index
    data/validation/{event_id}/event.json — per-event GDACS data
    data/validation/{event_id}/geometry.geojson — wind radii
    data/validation/{event_id}/impact.json — GDACS population estimates
"""

from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .kml_parser import fetch_kml, kml_to_geojson

logger = logging.getLogger(__name__)

GDACS_API = "https://www.gdacs.org/gdacsapi/api"
GDACS_CONTENT = "https://www.gdacs.org/contentdata/resources"

# Pacific bounding box (rough): lat -25 to 30, lon 120 to -130 (wraps)
PACIFIC_BBOX = {"min_lat": -25.0, "max_lat": 30.0, "min_lon": 120.0, "max_lon": 230.0}


def _http_get(url: str, timeout: int = 30) -> str:
    """Fetch URL content as string with timeout."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def collect_pacific_tc_events(
    from_date: str,
    to_date: str,
    output_dir: Path,
    http_getter=None,
    delay: float = 1.0,
) -> list[dict]:
    """Collect all TC events in the Pacific from GDACS.

    Args:
        from_date: Start date (YYYY-MM-DD).
        to_date: End date (YYYY-MM-DD).
        output_dir: Base output directory for validation data.
        http_getter: Optional HTTP getter for testing.
        delay: Seconds between API requests (rate limiting).

    Returns:
        List of event summary dicts.
    """
    getter = http_getter or _http_get
    output_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Fetch TC event list from GDACS
    events = _fetch_event_list(from_date, to_date, getter)
    logger.info("GDACS returned %d TC events for %s to %s", len(events), from_date, to_date)

    # Step 2: Filter to Pacific region
    pacific_events = _filter_pacific(events)
    logger.info("Filtered to %d Pacific TC events", len(pacific_events))

    collected = []
    for evt in pacific_events:
        event_id = evt.get("event_id")
        if not event_id:
            continue

        event_dir = output_dir / str(event_id)
        event_dir.mkdir(parents=True, exist_ok=True)

        try:
            result = _collect_single_event(evt, event_dir, getter, delay)
            collected.append(result)
        except Exception as e:
            logger.error("Failed to collect event %s: %s", event_id, e)
            collected.append({
                "event_id": event_id,
                "event_name": evt.get("event_name", ""),
                "status": "error",
                "error": str(e),
            })

    # Write event index
    index = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "from_date": from_date,
        "to_date": to_date,
        "total_events": len(collected),
        "events": collected,
    }
    index_path = output_dir / "gdacs_events.json"
    _write_json(index, index_path)
    logger.info("Event index written to %s", index_path)

    return collected


def _fetch_event_list(from_date: str, to_date: str, getter) -> list[dict]:
    """Fetch TC event list from GDACS API."""
    params = urllib.parse.urlencode({
        "eventlist": "TC",
        "fromDate": from_date,
        "toDate": to_date,
        "pageSize": "200",
        "pageNumber": "1",
    }, safe=";:")
    url = f"{GDACS_API}/Events/geteventlist/search?{params}"

    try:
        text = getter(url)
        data = json.loads(text)
    except Exception as e:
        logger.error("GDACS event list fetch failed: %s", e)
        return []

    features = data.get("features", [])
    events = []
    for feat in features:
        props = feat.get("properties", {})
        geom = feat.get("geometry", {})
        coords = geom.get("coordinates", [None, None])

        events.append({
            "event_id": props.get("eventid"),
            "episode_id": props.get("episodeid"),
            "event_name": props.get("name", props.get("eventname", "")),
            "event_type": props.get("eventtype", "TC"),
            "alert_level": props.get("alertlevel", ""),
            "severity": props.get("severity", {}).get("severity_value")
            if isinstance(props.get("severity"), dict)
            else props.get("severity"),
            "country": props.get("country", ""),
            "iso3": props.get("iso3", ""),
            "from_date": props.get("fromdate", ""),
            "to_date": props.get("todate", ""),
            "longitude": coords[0] if len(coords) >= 2 else None,
            "latitude": coords[1] if len(coords) >= 2 else None,
            "population_affected": props.get("population", {}).get("value")
            if isinstance(props.get("population"), dict)
            else props.get("population"),
        })

    return events


def _filter_pacific(events: list[dict]) -> list[dict]:
    """Filter events to Pacific region."""
    pacific = []
    for evt in events:
        lat = evt.get("latitude")
        lon = evt.get("longitude")
        if lat is None or lon is None:
            continue
        # Normalize longitude to 0-360 for Pacific check
        norm_lon = lon if lon >= 0 else lon + 360
        if (PACIFIC_BBOX["min_lat"] <= lat <= PACIFIC_BBOX["max_lat"] and
                PACIFIC_BBOX["min_lon"] <= norm_lon <= PACIFIC_BBOX["max_lon"]):
            pacific.append(evt)
    return pacific


def _collect_single_event(
    evt: dict,
    event_dir: Path,
    getter,
    delay: float,
) -> dict:
    """Collect all data for a single GDACS event."""
    event_id = evt["event_id"]
    episode_id = evt.get("episode_id")
    event_type = evt.get("event_type", "TC")

    result = {
        "event_id": event_id,
        "episode_id": episode_id,
        "event_name": evt.get("event_name", ""),
        "country": evt.get("country", ""),
        "iso3": evt.get("iso3", ""),
        "latitude": evt.get("latitude"),
        "longitude": evt.get("longitude"),
        "alert_level": evt.get("alert_level", ""),
        "severity": evt.get("severity"),
        "from_date": evt.get("from_date", ""),
        "to_date": evt.get("to_date", ""),
        "gdacs_population": evt.get("population_affected"),
        "status": "collected",
        "has_geometry": False,
        "has_wind_radii": False,
        "wind_radii_source": "",
        "has_wind_radii_fallback": False,
        "has_impact": False,
    }

    # Fetch detailed event data
    event_data = _fetch_event_data(event_id, event_type, getter)
    if event_data:
        _write_json(event_data, event_dir / "event.json")
        result["has_event_data"] = True
    time.sleep(delay)

    # Fetch episode data for latest episode
    if episode_id:
        episode_data = _fetch_episode_data(event_id, episode_id, event_type, getter)
        if episode_data:
            _write_json(episode_data, event_dir / "episode.json")
            result["has_episode_data"] = True
        time.sleep(delay)

    # Fetch KML and extract wind radii (primary source, per EPIC approach)
    kml_content = fetch_kml(event_id, http_getter=getter)
    if kml_content:
        _write_text(kml_content, event_dir / "event.kml")
        kml_geojson = kml_to_geojson(kml_content)
        if kml_geojson.get("features"):
            _write_json(kml_geojson, event_dir / "wind_radii.geojson")
            result["has_wind_radii"] = True
            result["wind_radii_source"] = "kml"
            wind_bands = set()
            for f in kml_geojson["features"]:
                bid = f.get("properties", {}).get("band_id", "")
                if bid:
                    wind_bands.add(bid)
            result["wind_bands_found"] = sorted(wind_bands)
            result["has_wind_radii_fallback"] = kml_geojson.get("properties", {}).get("has_wind_radii") is False
    time.sleep(delay)

    # Also fetch GeoJSON geometry (alert envelopes, track, etc.)
    geometry = _fetch_geometry(event_id, episode_id, event_type, getter)
    if geometry:
        _write_json(geometry, event_dir / "geometry.geojson")
        result["has_geometry"] = True
    time.sleep(delay)

    # Fetch GDACS impact estimates from buffer export URLs in event data
    impact_data = _fetch_impact_exports(event_data, getter, delay)
    if impact_data:
        _write_json(impact_data, event_dir / "impact.json")
        result["has_impact"] = True

    return result


def _fetch_event_data(event_id, event_type: str, getter) -> dict | None:
    """Fetch event data from GDACS API."""
    url = f"{GDACS_API}/Events/geteventdata?eventtype={event_type}&eventid={event_id}"
    try:
        return json.loads(getter(url))
    except Exception as e:
        logger.warning("Event data fetch failed for %s: %s", event_id, e)
        return None


def _fetch_episode_data(event_id, episode_id, event_type: str, getter) -> dict | None:
    """Fetch episode data from GDACS API."""
    url = (
        f"{GDACS_API}/Events/getepisodedata"
        f"?eventtype={event_type}&eventid={event_id}&episodeid={episode_id}"
    )
    try:
        return json.loads(getter(url))
    except Exception as e:
        logger.warning("Episode data fetch failed for %s/%s: %s", event_id, episode_id, e)
        return None


def _fetch_geometry(event_id, episode_id, event_type: str, getter) -> dict | None:
    """Fetch GeoJSON geometry from GDACS."""
    if not episode_id:
        return None

    # Try Polygons API first
    params = urllib.parse.urlencode({
        "eventtype": event_type,
        "eventid": str(event_id),
        "episodeid": str(episode_id),
    })
    url = f"{GDACS_API}/Polygons/getgeometry?{params}"
    try:
        data = json.loads(getter(url))
        if data.get("features"):
            return data
    except Exception as e:
        logger.debug("Polygons API failed for %s: %s", event_id, e)

    # Fallback: content GeoJSON
    geojson_url = (
        f"{GDACS_CONTENT}/{event_type}/{event_id}/"
        f"geojson_{event_id}_{episode_id}.geojson"
    )
    try:
        return json.loads(getter(geojson_url))
    except Exception as e:
        logger.debug("Content GeoJSON failed for %s: %s", event_id, e)
        return None


def _fetch_impact_exports(event_data: dict | None, getter, delay: float) -> dict | None:
    """Fetch GDACS impact export data from buffer URLs in event data.

    GDACS embeds impact export URLs inside event.json at
    properties.impacts[].resource.buffer39/buffer74. Each returns
    a JSON with population within that buffer distance of the TC track.
    """
    if not event_data:
        return None

    props = event_data.get("properties", event_data)
    impacts = props.get("impacts", [])
    if not impacts:
        return None

    result: dict[str, Any] = {"buffers": {}}
    for impact_src in impacts:
        source = impact_src.get("source", "unknown")
        resources = impact_src.get("resource", {})
        for buffer_key in ("buffer39", "buffer74"):
            url = resources.get(buffer_key)
            if not url:
                continue
            try:
                raw = json.loads(getter(url))
                pop = _parse_impact_population(raw)
                result["buffers"][buffer_key] = {
                    "source": source,
                    "url": url,
                    "population": pop,
                    "raw": raw,
                }
                logger.info("GDACS impact %s (%s): population = %d", buffer_key, source, pop)
            except Exception as e:
                logger.warning("Impact export fetch failed for %s: %s", buffer_key, e)
            time.sleep(delay)

        # Also try locations export for per-country breakdown
        locations_url = resources.get("locations")
        if locations_url:
            try:
                raw = json.loads(getter(locations_url))
                result["locations"] = raw
            except Exception as e:
                logger.debug("Locations export failed: %s", e)
            time.sleep(delay)

    return result if result["buffers"] else None


def _parse_impact_population(data: dict) -> int:
    """Extract population from GDACS impact export response.

    Format: datums[].datum[].scalars.scalar[] with name="SUMPOP50.0".
    """
    for datum_group in data.get("datums", []):
        for datum in datum_group.get("datum", []):
            scalars = datum.get("scalars", {})
            for scalar in scalars.get("scalar", []):
                name = scalar.get("name", "")
                if "SUMPOP" in name.upper():
                    try:
                        return int(scalar.get("value", 0))
                    except (ValueError, TypeError):
                        pass
    return 0


def _write_json(data: Any, path: Path) -> None:
    """Write JSON to file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _write_text(text: str, path: Path) -> None:
    """Write text to file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
