"""ReliefWeb event provider.

Discovers disaster events and reports from the ReliefWeb API v2.
Provides activation/source-document evidence, not hazard geometry.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from .base import EventFinder, ProductDiscovery
from ..schemas import (
    EventCandidate,
    ProviderRecord,
    SelectedEvent,
    SourceRecord,
    generate_candidate_id,
)

logger = logging.getLogger(__name__)

RELIEFWEB_API_BASE = os.getenv(
    "RELIEFWEB_API_BASE_URL", "https://api.reliefweb.int/v2"
)
RELIEFWEB_APPNAME = os.getenv("RELIEFWEB_API_APPNAME", "A-A-Tools")


class ReliefWebEventFinder(EventFinder):
    """ReliefWeb provider: discovers disasters and reports."""

    provider_name = "reliefweb"

    def __init__(self, http_poster=None):
        """Initialize with optional HTTP poster for testing."""
        self._http_post = http_poster or _default_http_post

    def find_new_events(
        self,
        hazard: str,
        since: datetime | None = None,
    ) -> list[EventCandidate]:
        """Search ReliefWeb disasters by hazard type."""
        hazard_map = {
            "TC": "Tropical Cyclone",
            "EQ": "Earthquake",
            "FL": "Flood",
            "VO": "Volcano",
            "DR": "Drought",
            "TS": "Tsunami",
        }
        hazard_name = hazard_map.get(hazard, hazard)

        filters = {
            "operator": "AND",
            "conditions": [
                {"field": "type.name", "value": hazard_name},
                {"field": "status", "value": "current"},
            ],
        }

        if since:
            filters["conditions"].append(
                {
                    "field": "date.created",
                    "value": {"from": since.isoformat()},
                }
            )

        payload = {
            "filter": filters,
            "fields": {
                "include": [
                    "name",
                    "glide",
                    "date",
                    "country",
                    "type",
                    "status",
                    "url",
                    "id",
                ]
            },
            "sort": ["date.created:desc"],
            "limit": 20,
        }

        try:
            data = self._http_post("disasters", payload)
        except Exception as e:
            logger.error("ReliefWeb disaster search failed: %s", e)
            return []

        return _parse_disaster_response(data)

    def find_event_by_id(
        self,
        event_id: str,
        metadata: dict | None = None,
    ) -> EventCandidate | None:
        """Look up a ReliefWeb disaster by ID or GLIDE."""
        metadata = metadata or {}

        # If event_id looks like a GLIDE number, search by GLIDE
        if "-" in event_id and len(event_id) > 10:
            return self._search_by_glide(event_id)

        # Direct disaster ID lookup
        try:
            data = self._http_post(
                f"disasters/{event_id}",
                {"fields": {"include": ["name", "glide", "date", "country", "type", "status", "url"]}},
            )
            fields = data.get("data", [{}])[0].get("fields", {}) if data.get("data") else data.get("fields", {})
            if not fields:
                return None
            return _disaster_fields_to_candidate(fields, event_id)
        except Exception as e:
            logger.warning("ReliefWeb disaster lookup failed for %s: %s", event_id, e)
            return None

    def _search_by_glide(self, glide: str) -> EventCandidate | None:
        """Search by GLIDE number."""
        payload = {
            "filter": {"field": "glide", "value": glide},
            "fields": {
                "include": ["name", "glide", "date", "country", "type", "status", "url", "id"]
            },
            "limit": 1,
        }
        try:
            data = self._http_post("disasters", payload)
            candidates = _parse_disaster_response(data)
            return candidates[0] if candidates else None
        except Exception as e:
            logger.warning("ReliefWeb GLIDE search failed: %s", e)
            return None


class ReliefWebProductDiscovery(ProductDiscovery):
    """Discovers reports/documents related to a selected event."""

    provider_name = "reliefweb"

    def __init__(self, http_poster=None):
        self._http_post = http_poster or _default_http_post

    def discover_products(self, selected_event: SelectedEvent) -> list[SourceRecord]:
        """Search for reports associated with the event."""
        filters: dict[str, Any] = {"operator": "AND", "conditions": []}

        # Use disaster ID if available
        if selected_event.reliefweb_disaster_id:
            filters["conditions"].append(
                {"field": "disaster.id", "value": selected_event.reliefweb_disaster_id}
            )
        else:
            # Fallback: search by name and countries
            if selected_event.event_name:
                filters["conditions"].append(
                    {"field": "title", "value": selected_event.event_name, "operator": "OR"}
                )
            if selected_event.iso3_list:
                filters["conditions"].append(
                    {"field": "country.iso3", "value": selected_event.iso3_list}
                )

        if not filters["conditions"]:
            return []

        payload = {
            "filter": filters,
            "fields": {
                "include": [
                    "title",
                    "date",
                    "source",
                    "country",
                    "url",
                    "file",
                    "format",
                    "id",
                ]
            },
            "sort": ["date.created:desc"],
            "limit": 50,
        }

        try:
            data = self._http_post("reports", payload)
        except Exception as e:
            logger.error("ReliefWeb report search failed: %s", e)
            return []

        return _parse_report_response(data, selected_event.slug)


# --- HTTP helper ---


def _default_http_post(endpoint: str, payload: dict) -> dict:
    """POST to ReliefWeb API v2."""
    url = f"{RELIEFWEB_API_BASE}/{endpoint}?appname={urllib.parse.quote(RELIEFWEB_APPNAME)}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "A-A-Tools/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


# --- Response parsers ---


def _parse_disaster_response(data: dict) -> list[EventCandidate]:
    """Parse a ReliefWeb disasters API response into candidates."""
    candidates = []
    items = data.get("data", [])

    for item in items:
        fields = item.get("fields", {})
        disaster_id = str(item.get("id", ""))
        candidate = _disaster_fields_to_candidate(fields, disaster_id)
        if candidate:
            candidates.append(candidate)

    return candidates


def _disaster_fields_to_candidate(
    fields: dict, disaster_id: str
) -> EventCandidate | None:
    """Convert ReliefWeb disaster fields to an EventCandidate."""
    name = fields.get("name", "")
    if not name:
        return None

    # Extract countries
    countries = fields.get("country", [])
    iso3_list = []
    for c in countries:
        iso3 = c.get("iso3")
        if iso3:
            iso3_list.append(iso3.upper())

    # Extract GLIDE
    glide = fields.get("glide", "")
    if isinstance(glide, list):
        glide = glide[0] if glide else ""

    # Extract dates
    date_info = fields.get("date", {})
    event_date = None
    if isinstance(date_info, dict):
        event_date = date_info.get("created") or date_info.get("event")
    elif isinstance(date_info, str):
        event_date = date_info

    # Extract type
    type_info = fields.get("type", [])
    hazard_type = "TC"
    if isinstance(type_info, list) and type_info:
        type_name = type_info[0].get("name", "")
        hazard_type = _map_rw_type(type_name)

    url = fields.get("url", "")

    record = ProviderRecord(
        provider_name="reliefweb",
        provider_event_id=disaster_id,
        event_name=name,
        hazard_type=hazard_type,
        iso3_list=iso3_list,
        event_date=event_date,
        glide=glide or None,
        reliefweb_disaster_id=disaster_id,
        event_url=url or None,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )

    return EventCandidate(
        candidate_id=generate_candidate_id(),
        event_name=name,
        hazard_type=hazard_type,
        iso3_list=iso3_list,
        event_date=event_date,
        glide=glide or None,
        reliefweb_disaster_id=disaster_id,
        provider_records=[record.to_dict()],
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def _parse_report_response(data: dict, slug: str) -> list[SourceRecord]:
    """Parse a ReliefWeb reports API response into SourceRecords."""
    records = []
    items = data.get("data", [])

    for item in items:
        fields = item.get("fields", {})
        report_id = str(item.get("id", ""))
        title = fields.get("title", "")

        # Source/publisher
        sources = fields.get("source", [])
        publisher = sources[0].get("name", "") if sources else None

        # Date
        date_info = fields.get("date", {})
        published_at = None
        if isinstance(date_info, dict):
            published_at = date_info.get("created") or date_info.get("original")

        # URL
        url = fields.get("url", "")

        # File attachments
        files = fields.get("file", [])
        file_url = None
        file_type = "unknown"
        if files:
            file_url = files[0].get("url")
            filename = files[0].get("filename", "")
            if filename.endswith(".pdf"):
                file_type = "pdf"
            elif filename.endswith(".docx"):
                file_type = "docx"

        # Countries
        countries = fields.get("country", [])
        geography = [c.get("iso3", "").upper() for c in countries if c.get("iso3")]

        record = SourceRecord(
            source_id=f"rw-report-{report_id}",
            event_slug=slug,
            source_type="reliefweb",
            title=title,
            publisher=publisher,
            published_at=published_at,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            url=file_url or url,
            file_type=file_type,
            geography=geography,
            reliability="primary",
            relevance="high",
            provider_metadata={
                "report_id": report_id,
                "reliefweb_url": url,
            },
        )
        records.append(record)

    return records


def _map_rw_type(type_name: str) -> str:
    """Map ReliefWeb disaster type name to hazard code."""
    mapping = {
        "tropical cyclone": "TC",
        "earthquake": "EQ",
        "flood": "FL",
        "volcano": "VO",
        "drought": "DR",
        "tsunami": "TS",
    }
    return mapping.get(type_name.lower(), "TC")
