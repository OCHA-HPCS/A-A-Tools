"""GDACS event provider.

Discovers tropical cyclone (and other hazard) events via the GDACS REST API
(primary) with RSS feed fallback. Also fetches hazard geometry and episode data.

REST API: https://www.gdacs.org/gdacsapi/swagger/index.html
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

from .base import EventFinder, HazardDataProvider
from ..schemas import (
    EventCandidate,
    HazardGeometry,
    ProviderRecord,
    SelectedEvent,
    generate_candidate_id,
)

logger = logging.getLogger(__name__)

# Read from .env (loaded by package __init__), fall back to defaults
GDACS_API_BASE_URL = os.getenv(
    "GDACS_API_BASE_URL", "https://www.gdacs.org/gdacsapi/api"
)
GDACS_CONTENT_URL = os.getenv(
    "GDACS_CONTENT_URL", "https://www.gdacs.org/contentdata/resources"
)

GDACS_RSS_URL = "https://www.gdacs.org/xml/rss.xml"
GDACS_RSS_TC_URL = "https://www.gdacs.org/xml/rss_tc.xml"
GDACS_EVENT_GEOJSON_URL = (
    GDACS_CONTENT_URL + "/{type}/{event_id}/"
    "geojson_{event_id}_{episode_id}.geojson"
)
GDACS_REPORT_URL = (
    "https://gdacs.org/report.aspx?eventid={event_id}"
    "&episodeid={episode_id}&eventtype={event_type}"
)

# XML namespaces used in GDACS RSS
_NS = {
    "gdacs": "http://www.gdacs.org",
    "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#",
    "dc": "http://purl.org/dc/elements/1.1/",
}


class GDACSEventFinder(EventFinder):
    """GDACS provider: discovers events from GDACS REST API with RSS fallback."""

    provider_name = "gdacs"

    def __init__(self, http_getter=None):
        """Initialize with optional HTTP getter for testing."""
        self._http_get = http_getter or _default_http_get

    def find_new_events(
        self,
        hazard: str,
        since: datetime | None = None,
        alert_level: str | None = None,
        country: str | None = None,
    ) -> list[EventCandidate]:
        """Find recent events from GDACS REST API (with RSS fallback).

        Args:
            hazard: Hazard type filter (e.g. "TC", "EQ", "FL").
            since: Only return events after this datetime.
            alert_level: Filter by alert level (e.g. "Red", "Orange", "Green").
            country: Filter by country name.
        """
        # Primary: GDACS REST API
        candidates = self._find_via_api(hazard, since, alert_level, country)
        if candidates:
            return candidates

        # Fallback: RSS feed (no auth, limited filtering)
        logger.info("GDACS API returned no results, falling back to RSS")
        return self._find_via_rss(hazard, since)

    def _find_via_api(
        self,
        hazard: str,
        since: datetime | None = None,
        alert_level: str | None = None,
        country: str | None = None,
    ) -> list[EventCandidate]:
        """Query GDACS REST API for events."""
        import urllib.parse

        params = {"eventlist": hazard, "pageSize": "100", "pageNumber": "1"}
        if since:
            params["fromDate"] = since.strftime("%Y-%m-%dT%H:%M:%S")
        if alert_level:
            params["alertlevel"] = alert_level
        if country:
            params["country"] = country

        url = f"{GDACS_API_BASE_URL}/Events/geteventlist/search?{urllib.parse.urlencode(params, safe=';:')}"

        try:
            text = self._http_get(url)
            data = json.loads(text)
            return _parse_api_event_list(data, hazard)
        except Exception as e:
            logger.warning("GDACS API search failed: %s", e)
            return []

    def _find_via_rss(
        self,
        hazard: str,
        since: datetime | None = None,
    ) -> list[EventCandidate]:
        """Fallback: find events from RSS feed."""
        url = GDACS_RSS_TC_URL if hazard == "TC" else GDACS_RSS_URL
        try:
            xml_text = self._http_get(url)
        except Exception as e:
            logger.error("GDACS RSS fetch failed: %s", e)
            return []

        records = _parse_rss_items(xml_text, hazard)

        if since:
            records = [
                r for r in records
                if r.event_date and _parse_date_safe(r.event_date) is not None
                and _parse_date_safe(r.event_date) >= since
            ]

        candidates = []
        for record in records:
            candidate = EventCandidate(
                candidate_id=generate_candidate_id(),
                event_name=record.event_name,
                hazard_type=record.hazard_type,
                iso3_list=list(record.iso3_list),
                event_date=record.event_date,
                glide=record.glide,
                gdacs_event_id=record.gdacs_event_id,
                gdacs_episode_id=record.gdacs_episode_id,
                alert_level=record.alert_level,
                severity=record.severity,
                latitude=record.latitude,
                longitude=record.longitude,
                provider_records=[record.to_dict()],
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            candidates.append(candidate)
        return candidates

    def find_event_by_id(
        self,
        event_id: str,
        metadata: dict | None = None,
    ) -> EventCandidate | None:
        """Look up a GDACS event by numeric event ID.

        Uses REST API first, then GeoJSON content, then RSS fallback.
        """
        metadata = metadata or {}
        event_type = metadata.get("event_type", "TC")
        episode_id = metadata.get("episode_id")

        # Primary: REST API event data
        api_url = (
            f"{GDACS_API_BASE_URL}/Events/geteventdata"
            f"?eventtype={event_type}&eventid={event_id}"
        )
        try:
            text = self._http_get(api_url)
            data = json.loads(text)
            candidate = _parse_api_event_detail(data, event_id, event_type)
            if candidate:
                return candidate
        except Exception as e:
            logger.warning("GDACS API event lookup failed for %s: %s", event_id, e)

        # Fallback: GeoJSON content endpoint
        if episode_id:
            geojson_url = GDACS_EVENT_GEOJSON_URL.format(
                type=event_type,
                event_id=event_id,
                episode_id=episode_id,
            )
            try:
                geojson_text = self._http_get(geojson_url)
                data = json.loads(geojson_text)
                return _parse_geojson_event(data, event_id, episode_id, event_type)
            except Exception as e:
                logger.warning("GDACS GeoJSON fetch failed for %s: %s", event_id, e)

        # Last resort: RSS scan
        try:
            xml_text = self._http_get(GDACS_RSS_TC_URL if event_type == "TC" else GDACS_RSS_URL)
            records = _parse_rss_items(xml_text, event_type)
            for record in records:
                if str(record.gdacs_event_id) == str(event_id):
                    return EventCandidate(
                        candidate_id=generate_candidate_id(),
                        event_name=record.event_name,
                        hazard_type=record.hazard_type,
                        iso3_list=list(record.iso3_list),
                        event_date=record.event_date,
                        glide=record.glide,
                        gdacs_event_id=record.gdacs_event_id,
                        gdacs_episode_id=record.gdacs_episode_id,
                        alert_level=record.alert_level,
                        severity=record.severity,
                        latitude=record.latitude,
                        longitude=record.longitude,
                        provider_records=[record.to_dict()],
                        created_at=datetime.now(timezone.utc).isoformat(),
                    )
        except Exception as e:
            logger.error("GDACS RSS fallback search failed: %s", e)

        return None

    def get_episode_data(
        self,
        event_id: int,
        episode_id: int,
        event_type: str = "TC",
    ) -> dict | None:
        """Fetch episode data from GDACS API.

        Returns parsed JSON dict or None on failure.
        """
        url = (
            f"{GDACS_API_BASE_URL}/Events/getepisodedata"
            f"?eventtype={event_type}&eventid={event_id}&episodeid={episode_id}"
        )
        try:
            text = self._http_get(url)
            return json.loads(text)
        except Exception as e:
            logger.warning("GDACS episode data fetch failed: %s", e)
            return None

    def get_event_data(
        self,
        event_id: int,
        event_type: str = "TC",
    ) -> dict | None:
        """Fetch full event data from GDACS API.

        Returns parsed JSON dict or None on failure.
        The response includes impacts[] with resource URLs for population buffers.
        """
        url = (
            f"{GDACS_API_BASE_URL}/Events/geteventdata"
            f"?eventtype={event_type}&eventid={event_id}"
        )
        try:
            text = self._http_get(url)
            return json.loads(text)
        except Exception as e:
            logger.warning("GDACS event data fetch failed: %s", e)
            return None

    def get_impact_population(
        self,
        event_id: int,
        event_type: str = "TC",
    ) -> dict:
        """Fetch population exposure from GDACS impact export endpoints.

        For TCs, population data is NOT in the event/episode properties.
        It lives behind export/getimpact URLs referenced in the event's
        impacts[].resource.buffer39 and buffer74 fields.

        Returns dict with keys: total, by_buffer, by_country, alert_level,
        severity, source, affected_countries.
        """
        result = {
            "total": 0,
            "by_buffer": {},
            "by_country": {},
            "alert_level": "",
            "severity": "",
            "source": "",
            "affected_countries": [],
        }

        event_data = self.get_event_data(event_id, event_type)
        if not event_data:
            return result

        # Navigate to properties
        props = event_data.get("properties", event_data)

        result["alert_level"] = str(props.get("alertlevel", ""))
        sev = props.get("severitydata", {})
        if isinstance(sev, dict):
            result["severity"] = str(sev.get("severity", ""))

        result["affected_countries"] = [
            c.get("iso3", "") for c in props.get("affectedcountries", [])
        ]

        # Get impact export URLs
        impacts = props.get("impacts", [])
        if not impacts:
            return result

        resource = impacts[0].get("resource", {})
        result["source"] = impacts[0].get("source", "")

        # Fetch buffer populations (buffer39 = gale force, buffer74 = hurricane)
        for buf_key in ("buffer39", "buffer34", "buffer74"):
            buf_url = resource.get(buf_key)
            if not buf_url:
                continue
            try:
                text = self._http_get(buf_url)
                buf_data = json.loads(text)
                pop = self._parse_impact_population(buf_data)
                if pop > 0:
                    result["by_buffer"][buf_key] = pop
                    # Use the widest buffer (first found) as total
                    if result["total"] == 0:
                        result["total"] = pop
                # Extract per-country breakdown (only from first buffer with data)
                if not result["by_country"]:
                    result["by_country"] = self._parse_country_population(buf_data)
            except Exception as e:
                logger.debug("GDACS impact fetch failed for %s: %s", buf_key, e)

        return result

    @staticmethod
    def _parse_impact_population(impact_data: dict) -> int:
        """Parse total population from GDACS export/getimpact response.

        Structure: datums[].datum[].scalars.scalar[] where name=SUMPOP50.0
        """
        for group in impact_data.get("datums", []):
            if group.get("alias") != "Population":
                continue
            for datum in group.get("datum", []):
                for scalar in datum.get("scalars", {}).get("scalar", []):
                    if scalar.get("name") == "SUMPOP50.0":
                        val = scalar.get("value", "")
                        if val and scalar.get("valuetype") != "DBNull":
                            try:
                                return int(val)
                            except (ValueError, TypeError):
                                pass
        return 0

    @staticmethod
    def _parse_country_population(impact_data: dict) -> dict[str, int]:
        """Parse per-country POP_AFFECTED from GDACS impact data.

        The 'country' datum group contains one entry per affected country
        with ISO_3DIGIT and POP_AFFECTED fields.
        """
        by_country: dict[str, int] = {}
        for group in impact_data.get("datums", []):
            if group.get("alias") != "country":
                continue
            for datum in group.get("datum", []):
                scalars = datum.get("scalars", {}).get("scalar", [])
                scalar_dict = {}
                for s in scalars:
                    if s.get("value") and s.get("valuetype") != "DBNull":
                        scalar_dict[s["name"]] = s["value"]
                iso3 = scalar_dict.get("ISO_3DIGIT", "")
                pop_affected = scalar_dict.get("POP_AFFECTED", "")
                if iso3 and pop_affected:
                    try:
                        by_country[iso3] = int(pop_affected)
                    except (ValueError, TypeError):
                        pass
        return by_country

    def get_geometry(
        self,
        event_id: int,
        episode_id: int,
        event_type: str = "TC",
        polygon_type: str | None = None,
    ) -> dict | None:
        """Fetch geometry from GDACS Polygons API.

        Args:
            event_id: GDACS event ID.
            episode_id: Episode ID.
            event_type: Event type (TC, EQ, FL, etc).
            polygon_type: Optional polygon type filter.

        Returns GeoJSON FeatureCollection dict or None.
        """
        import urllib.parse

        params = {
            "eventtype": event_type,
            "eventid": str(event_id),
            "episodeid": str(episode_id),
        }
        if polygon_type:
            params["polygontype"] = polygon_type

        url = f"{GDACS_API_BASE_URL}/Polygons/getgeometry?{urllib.parse.urlencode(params)}"
        try:
            text = self._http_get(url)
            return json.loads(text)
        except Exception as e:
            logger.warning("GDACS Polygons API failed: %s", e)
            return None


class GDACSHazardProvider(HazardDataProvider):
    """Fetches hazard geometry (wind radii, track, cones) from GDACS."""

    provider_name = "gdacs"

    def __init__(self, http_getter=None):
        self._http_get = http_getter or _default_http_get

    def fetch_hazard_details(self, selected_event: SelectedEvent) -> HazardGeometry | None:
        """Fetch GDACS GeoJSON geometry for a selected event."""
        event_id = selected_event.gdacs_event_id
        episode_id = selected_event.gdacs_episode_id
        if not event_id:
            logger.warning("No GDACS event ID for %s", selected_event.slug)
            return None

        episode_id = episode_id or 1
        event_type = selected_event.hazard_type or "TC"

        geojson_url = GDACS_EVENT_GEOJSON_URL.format(
            type=event_type,
            event_id=event_id,
            episode_id=episode_id,
        )

        try:
            text = self._http_get(geojson_url)
            data = json.loads(text)
            return _parse_geojson_geometry(data, selected_event.slug, geojson_url)
        except Exception as e:
            logger.error("GDACS geometry fetch failed: %s", e)
            return None


# --- Parsing helpers ---


def _default_http_get(url: str) -> str:
    """Default HTTP GET implementation."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


# --- REST API response parsers ---


def _parse_api_event_list(data: Any, hazard_filter: str) -> list[EventCandidate]:
    """Parse GDACS REST API event list response into EventCandidates.

    The API returns either a GeoJSON FeatureCollection or a JSON object
    with a 'features' array. Each feature has properties describing the event.
    """
    candidates = []

    # Handle both FeatureCollection and plain list formats
    features = []
    if isinstance(data, dict):
        features = data.get("features", [])
    elif isinstance(data, list):
        features = data

    # Support semicolon-separated hazard filters (e.g. "TC;EQ;FL")
    allowed_types = set(hazard_filter.split(";")) if hazard_filter else set()

    for feature in features:
        props = feature.get("properties", {}) if isinstance(feature, dict) else {}
        if not props:
            continue

        event_type = props.get("eventtype", "")
        if event_type and allowed_types and event_type not in allowed_types:
            continue

        event_id_raw = props.get("eventid")
        if event_id_raw is None:
            continue

        try:
            event_id = int(event_id_raw)
        except (ValueError, TypeError):
            continue

        episode_id = None
        if props.get("episodeid") is not None:
            try:
                episode_id = int(props["episodeid"])
            except (ValueError, TypeError):
                pass

        # Extract coordinates from geometry
        lat, lon = None, None
        geom = feature.get("geometry", {})
        if geom and geom.get("type") == "Point" and geom.get("coordinates"):
            coords = geom["coordinates"]
            if len(coords) >= 2:
                lon, lat = float(coords[0]), float(coords[1])

        # Parse country/iso3
        country_str = props.get("country", "") or ""
        iso3_list = [c.strip() for c in country_str.split(",") if c.strip()]

        # Parse event date
        from_date = props.get("fromdate") or props.get("fromDate") or ""
        event_date = None
        if from_date:
            try:
                dt = datetime.fromisoformat(str(from_date).replace("Z", "+00:00"))
                event_date = dt.date().isoformat()
            except (ValueError, TypeError):
                event_date = str(from_date)

        event_name = (
            props.get("eventname")
            or props.get("name")
            or props.get("title")
            or f"GDACS-{event_type}-{event_id}"
        )
        alert_level = props.get("alertlevel") or None
        severity = props.get("severity") or props.get("severitydata") or None
        glide = props.get("glide") or None

        record = ProviderRecord(
            provider_name="gdacs",
            provider_event_id=str(event_id),
            event_name=event_name,
            hazard_type=event_type or hazard_filter,
            iso3_list=iso3_list,
            event_date=event_date,
            glide=glide,
            gdacs_event_id=event_id,
            gdacs_episode_id=episode_id,
            alert_level=alert_level,
            severity=str(severity) if severity else None,
            event_url=GDACS_REPORT_URL.format(
                event_id=event_id,
                episode_id=episode_id or 1,
                event_type=event_type or hazard_filter,
            ),
            latitude=lat,
            longitude=lon,
            product_urls=_build_product_urls(event_id, episode_id, event_type or hazard_filter),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )

        candidates.append(EventCandidate(
            candidate_id=generate_candidate_id(),
            event_name=event_name,
            hazard_type=event_type or hazard_filter,
            iso3_list=iso3_list,
            event_date=event_date,
            glide=glide,
            gdacs_event_id=event_id,
            gdacs_episode_id=episode_id,
            alert_level=alert_level,
            severity=str(severity) if severity else None,
            latitude=lat,
            longitude=lon,
            provider_records=[record.to_dict()],
            created_at=datetime.now(timezone.utc).isoformat(),
        ))

    return candidates


def _parse_api_event_detail(data: Any, event_id: str, event_type: str) -> EventCandidate | None:
    """Parse GDACS REST API event detail response into an EventCandidate.

    The /Events/geteventdata endpoint returns event data which may be a
    FeatureCollection or a single object with event properties.
    """
    if not data or not isinstance(data, dict):
        return None

    # May be a FeatureCollection with event info
    features = data.get("features", [])
    if features:
        props = features[0].get("properties", {})
        geom = features[0].get("geometry", {})
    else:
        # Maybe top-level props
        props = data.get("properties", data)
        geom = data.get("geometry", {})

    if not props:
        return None

    episode_id = None
    if props.get("episodeid") is not None:
        try:
            episode_id = int(props["episodeid"])
        except (ValueError, TypeError):
            pass

    lat, lon = None, None
    if geom and geom.get("type") == "Point" and geom.get("coordinates"):
        coords = geom["coordinates"]
        if len(coords) >= 2:
            lon, lat = float(coords[0]), float(coords[1])

    country_str = props.get("country", "") or ""
    iso3_list = [c.strip() for c in country_str.split(",") if c.strip()]

    from_date = props.get("fromdate") or props.get("fromDate") or ""
    event_date = None
    if from_date:
        try:
            dt = datetime.fromisoformat(str(from_date).replace("Z", "+00:00"))
            event_date = dt.date().isoformat()
        except (ValueError, TypeError):
            event_date = str(from_date)

    event_name = (
        props.get("eventname")
        or props.get("name")
        or props.get("title")
        or f"GDACS-{event_type}-{event_id}"
    )

    record = ProviderRecord(
        provider_name="gdacs",
        provider_event_id=str(event_id),
        event_name=event_name,
        hazard_type=event_type,
        iso3_list=iso3_list,
        event_date=event_date,
        glide=props.get("glide"),
        gdacs_event_id=int(event_id),
        gdacs_episode_id=episode_id,
        alert_level=props.get("alertlevel"),
        severity=str(props.get("severity")) if props.get("severity") else None,
        event_url=GDACS_REPORT_URL.format(
            event_id=event_id,
            episode_id=episode_id or 1,
            event_type=event_type,
        ),
        latitude=lat,
        longitude=lon,
        product_urls=_build_product_urls(int(event_id), episode_id, event_type),
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )

    return EventCandidate(
        candidate_id=generate_candidate_id(),
        event_name=event_name,
        hazard_type=event_type,
        iso3_list=iso3_list,
        event_date=event_date,
        glide=props.get("glide"),
        gdacs_event_id=int(event_id),
        gdacs_episode_id=episode_id,
        alert_level=props.get("alertlevel"),
        severity=str(props.get("severity")) if props.get("severity") else None,
        latitude=lat,
        longitude=lon,
        provider_records=[record.to_dict()],
        created_at=datetime.now(timezone.utc).isoformat(),
    )


# --- RSS parsers (fallback) ---


def _parse_rss_items(xml_text: str, hazard_filter: str) -> list[ProviderRecord]:
    """Parse GDACS RSS XML into provider records."""
    records = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        logger.error("GDACS RSS XML parse error: %s", e)
        return records

    for item in root.iter("item"):
        record = _parse_rss_item(item)
        if record and record.hazard_type == hazard_filter:
            records.append(record)
    return records


def _parse_rss_item(item: ET.Element) -> ProviderRecord | None:
    """Parse a single RSS <item> into a ProviderRecord."""
    title = _text(item, "title") or ""
    link = _text(item, "link") or ""

    event_type = _text(item, "gdacs:eventtype", _NS) or ""
    event_id_str = _text(item, "gdacs:eventid", _NS) or ""
    episode_id_str = _text(item, "gdacs:episodeid", _NS) or ""
    alert_level = _text(item, "gdacs:alertlevel", _NS) or ""
    severity_text = _text(item, "gdacs:severity", _NS) or ""
    country = _text(item, "gdacs:country", _NS) or ""
    glide = _text(item, "gdacs:glide", _NS) or ""
    from_date = _text(item, "gdacs:fromdate", _NS) or ""

    lat_str = _text(item, "geo:lat", _NS) or ""
    lon_str = _text(item, "geo:long", _NS) or ""

    if not event_id_str:
        return None

    try:
        event_id = int(event_id_str)
    except (ValueError, TypeError):
        return None

    episode_id = None
    if episode_id_str:
        try:
            episode_id = int(episode_id_str)
        except (ValueError, TypeError):
            pass

    lat = _safe_float(lat_str)
    lon = _safe_float(lon_str)

    # Parse ISO3 from country field
    iso3_list = [c.strip() for c in country.split(",") if c.strip()] if country else []

    # Parse event date
    event_date = None
    if from_date:
        try:
            dt = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
            event_date = dt.date().isoformat()
        except (ValueError, TypeError):
            event_date = from_date

    return ProviderRecord(
        provider_name="gdacs",
        provider_event_id=str(event_id),
        event_name=title,
        hazard_type=event_type,
        iso3_list=iso3_list,
        event_date=event_date,
        glide=glide or None,
        gdacs_event_id=event_id,
        gdacs_episode_id=episode_id,
        alert_level=alert_level or None,
        severity=severity_text or None,
        event_url=link or None,
        latitude=lat,
        longitude=lon,
        product_urls=_build_product_urls(event_id, episode_id, event_type),
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )


def _parse_geojson_event(
    data: dict, event_id: str, episode_id: int, event_type: str
) -> EventCandidate | None:
    """Parse a GDACS GeoJSON response into an EventCandidate."""
    features = data.get("features", [])
    if not features:
        return None

    # Look for the main event feature (usually first or one with properties)
    props = features[0].get("properties", {})
    name = props.get("eventname") or props.get("name") or f"GDACS-{event_id}"
    country = props.get("country") or ""
    iso3_list = [c.strip() for c in country.split(",") if c.strip()] if country else []

    # Try to get coordinates from first feature geometry
    geom = features[0].get("geometry", {})
    lat, lon = None, None
    if geom.get("type") == "Point" and geom.get("coordinates"):
        coords = geom["coordinates"]
        lon, lat = coords[0], coords[1]

    record = ProviderRecord(
        provider_name="gdacs",
        provider_event_id=str(event_id),
        event_name=name,
        hazard_type=event_type,
        iso3_list=iso3_list,
        event_date=props.get("fromdate"),
        glide=props.get("glide"),
        gdacs_event_id=int(event_id),
        gdacs_episode_id=episode_id,
        alert_level=props.get("alertlevel"),
        severity=props.get("severity"),
        event_url=GDACS_REPORT_URL.format(
            event_id=event_id, episode_id=episode_id, event_type=event_type
        ),
        latitude=lat,
        longitude=lon,
        product_urls=_build_product_urls(int(event_id), episode_id, event_type),
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )

    return EventCandidate(
        candidate_id=generate_candidate_id(),
        event_name=name,
        hazard_type=event_type,
        iso3_list=iso3_list,
        event_date=props.get("fromdate"),
        glide=props.get("glide"),
        gdacs_event_id=int(event_id),
        gdacs_episode_id=episode_id,
        alert_level=props.get("alertlevel"),
        latitude=lat,
        longitude=lon,
        provider_records=[record.to_dict()],
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def _parse_geojson_geometry(
    data: dict, slug: str, source_url: str
) -> HazardGeometry:
    """Parse GDACS GeoJSON into normalized HazardGeometry."""
    track_points = []
    wind_radii = []
    cones = []
    alert_polygons = []

    for feature in data.get("features", []):
        geom = feature.get("geometry", {})
        props = feature.get("properties", {})
        geom_type = geom.get("type", "")
        class_name = props.get("class", "").lower()

        if geom_type == "Point":
            track_points.append({
                "coordinates": geom.get("coordinates"),
                "properties": props,
            })
        elif geom_type in ("Polygon", "MultiPolygon"):
            entry = {
                "type": geom_type,
                "coordinates": geom.get("coordinates"),
                "properties": props,
            }
            if "wind" in class_name or "kt" in class_name:
                wind_radii.append(entry)
            elif "cone" in class_name:
                cones.append(entry)
            else:
                alert_polygons.append(entry)
        elif geom_type == "LineString":
            track_points.append({
                "type": "LineString",
                "coordinates": geom.get("coordinates"),
                "properties": props,
            })

    # Compute bounding box from all coordinates
    bbox = _compute_bbox(data)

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


def _compute_bbox(geojson: dict) -> list[float]:
    """Compute bounding box [min_lon, min_lat, max_lon, max_lat] from GeoJSON."""
    all_coords = []
    _extract_coords(geojson, all_coords)
    if not all_coords:
        return []
    lons = [c[0] for c in all_coords]
    lats = [c[1] for c in all_coords]
    return [min(lons), min(lats), max(lons), max(lats)]


def _extract_coords(obj: Any, result: list) -> None:
    """Recursively extract coordinate pairs from a GeoJSON-like object."""
    if isinstance(obj, list):
        if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
            result.append(obj[:2])
        else:
            for item in obj:
                _extract_coords(item, result)
    elif isinstance(obj, dict):
        for v in obj.values():
            _extract_coords(v, result)


def _build_product_urls(event_id: int, episode_id: int | None, event_type: str) -> dict[str, str]:
    """Build known product URLs for a GDACS event."""
    ep = episode_id or 1
    base = f"https://www.gdacs.org/contentdata/resources/{event_type}/{event_id}"
    return {
        "report": GDACS_REPORT_URL.format(
            event_id=event_id, episode_id=ep, event_type=event_type
        ),
        "geojson": f"{base}/geojson_{event_id}_{ep}.geojson",
    }


def _text(elem: ET.Element, tag: str, ns: dict | None = None) -> str | None:
    """Get text of a child element."""
    child = elem.find(tag, ns) if ns else elem.find(tag)
    if child is not None and child.text:
        return child.text.strip()
    return None


def _safe_float(val: str) -> float | None:
    """Convert string to float or None."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _parse_date_safe(date_str: str) -> datetime | None:
    """Parse a date string (ISO or date-only) into a timezone-aware datetime."""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        pass
    # Try date-only (YYYY-MM-DD)
    try:
        from datetime import date as _date
        d = _date.fromisoformat(date_str)
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None
