"""Historical tropical cyclone event collector.

Queries the GDACS API for past TC events in the Pacific region,
downloading event data, episode data, geometry, and impact estimates.
Used to build a reference library for calibration and comparison.

Output goes to data/events/_historical/{event_id}/.

Roadmap ID: II-10.01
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

from .paths import EVENTS_DIR
from .schemas import _write_json

logger = logging.getLogger(__name__)

GDACS_API = "https://www.gdacs.org/gdacsapi/api"
GDACS_CONTENT = "https://www.gdacs.org/contentdata/resources"

HISTORICAL_DIR = EVENTS_DIR / "_historical"

# Pacific bounding box: lat -25 to 30, lon 120 to 230 (wraps dateline)
PACIFIC_BBOX = {"min_lat": -25.0, "max_lat": 30.0, "min_lon": 120.0, "max_lon": 230.0}


def collect_historical_events(
    from_date: str,
    to_date: str,
    output_dir: Path | None = None,
    http_getter=None,
    delay: float = 1.0,
    region: str = "pacific",
) -> list[dict]:
    """Collect historical TC events from GDACS.

    Args:
        from_date: Start date (YYYY-MM-DD).
        to_date: End date (YYYY-MM-DD).
        output_dir: Override output directory. Default: data/events/_historical/.
        http_getter: Optional HTTP getter for testing.
        delay: Delay between API calls in seconds.
        region: Region filter ("pacific" or "all").

    Returns:
        List of event summary dicts.
    """
    getter = http_getter or _default_http_get
    out = output_dir or HISTORICAL_DIR
    out.mkdir(parents=True, exist_ok=True)

    # Fetch event list
    events = _fetch_event_list(from_date, to_date, getter)
    logger.info("GDACS returned %d TC events for %s to %s", len(events), from_date, to_date)

    # Filter to region
    if region == "pacific":
        events = _filter_pacific(events)
        logger.info("Filtered to %d Pacific events", len(events))

    # Collect each event
    results = []
    for i, evt in enumerate(events):
        event_id = evt["event_id"]
        event_dir = out / str(event_id)
        event_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Collecting event %d/%d: %s (ID=%s)",
                     i + 1, len(events), evt.get("event_name", ""), event_id)

        summary = _collect_single_event(evt, event_dir, getter, delay)
        results.append(summary)

    # Write index
    index = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "from_date": from_date,
        "to_date": to_date,
        "region": region,
        "total_events": len(results),
        "events": results,
    }
    _write_json(index, out / "historical_events.json")
    logger.info("Wrote historical_events.json with %d events", len(results))

    return results


def _fetch_event_list(from_date: str, to_date: str, getter) -> list[dict]:
    """Fetch TC event list from GDACS API."""
    params = urllib.parse.urlencode({
        "eventtype": "TC",
        "fromdate": from_date,
        "todate": to_date,
        "pageSize": "200",
    })
    url = f"{GDACS_API}/Events/geteventlist/search?{params}"
    try:
        text = getter(url)
        data = json.loads(text)
    except Exception as e:
        logger.error("Event list fetch failed: %s", e)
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
            "event_name": props.get("name", ""),
            "event_type": props.get("eventtype", "TC"),
            "country": props.get("country", ""),
            "iso3": props.get("iso3", ""),
            "latitude": coords[1] if len(coords) > 1 else None,
            "longitude": coords[0] if coords else None,
            "alert_level": props.get("alertlevel", ""),
            "severity": props.get("severity", {}).get("value")
            if isinstance(props.get("severity"), dict)
            else props.get("severity"),
            "from_date": props.get("fromdate", ""),
            "to_date": props.get("todate", ""),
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
        # Normalize longitude to 0-360 for Pacific crossing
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
        "has_impact": False,
    }

    # Fetch event data
    event_data = _fetch_event_data(event_id, event_type, getter)
    if event_data:
        _write_json(event_data, event_dir / "event.json")
    time.sleep(delay)

    # Fetch episode data
    if episode_id:
        episode_data = _fetch_episode_data(event_id, episode_id, event_type, getter)
        if episode_data:
            _write_json(episode_data, event_dir / "episode.json")
        time.sleep(delay)

    # Fetch geometry
    geometry = _fetch_geometry(event_id, episode_id, event_type, getter)
    if geometry:
        _write_json(geometry, event_dir / "geometry.geojson")
        result["has_geometry"] = True
    time.sleep(delay)

    # Fetch impact data
    impact = _fetch_impact_exports(event_data, getter, delay)
    if impact:
        _write_json(impact, event_dir / "impact.json")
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
    """Fetch GDACS impact export data from buffer URLs."""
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
                buf_data = json.loads(getter(url))
                pop = 0
                if isinstance(buf_data, dict):
                    pop = buf_data.get("population", buf_data.get("total_population", 0))
                result["buffers"][buffer_key] = {
                    "source": source,
                    "population": int(pop) if pop else 0,
                    "url": url,
                }
            except Exception as e:
                logger.debug("Buffer %s fetch failed: %s", buffer_key, e)
            time.sleep(delay)

    return result if result["buffers"] else None


def _default_http_get(url: str) -> str:
    """Default HTTP GET returning text."""
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "A-A-Tools/1.0",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")
