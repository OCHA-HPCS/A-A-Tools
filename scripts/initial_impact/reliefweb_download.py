"""ReliefWeb report downloader for the Initial Impact pipeline.

Discovers and catalogues key ReliefWeb reports (government sitreps,
OCHA flash updates, cluster reports) for the activated event.  Metadata
is written to source_index.json so report exporters can list them as
background references.

Roadmap ID: II-10.01
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import event_impact_dir, source_index_file
from .schemas import _write_json, _read_json

logger = logging.getLogger(__name__)

RELIEFWEB_API_BASE = os.getenv(
    "RELIEFWEB_API_BASE_URL", "https://api.reliefweb.int/v2"
)
RELIEFWEB_APPNAME = os.getenv("RELIEFWEB_API_APPNAME", "A-A-Tools")

# Report formats we prioritise for download references
_PRIORITY_FORMATS = {"Situation Report", "Flash Update", "OCHA/CERF"}
_MAX_REPORTS = 20


def fetch_reliefweb_reports(
    slug: str,
    event_name: str,
    iso3_list: list[str],
    gdacs_event_id: int | None = None,
    glide: str | None = None,
    *,
    http_poster=None,
) -> list[dict]:
    """Discover and catalogue ReliefWeb reports for an event.

    Searches by GLIDE (preferred), event name, and country ISO3 codes.
    Writes discovered reports to ``source_index.json`` in the event
    impact directory.

    Returns:
        List of report metadata dicts (title, publisher, url, date).
    """
    post = http_poster or _default_http_post

    # Build search filters — combine strategies for best recall
    filters: dict[str, Any] = {"operator": "AND", "conditions": []}

    # Country filter always present
    if iso3_list:
        filters["conditions"].append(
            {"field": "country.iso3", "value": iso3_list}
        )

    # Narrow by disaster type (tropical cyclone)
    filters["conditions"].append(
        {"field": "disaster_type.name", "value": "Tropical Cyclone"}
    )

    # Date window: broad ±60 days around event (search is cheap)
    # We rely on relevance sorting to prioritise

    payload = {
        "filter": filters,
        "fields": {
            "include": [
                "title", "date", "source", "country", "url",
                "file", "format", "id", "body",
            ]
        },
        "sort": ["date.created:desc"],
        "limit": _MAX_REPORTS,
    }

    # First try: GLIDE-based search (most precise)
    reports: list[dict] = []
    if glide:
        glide_payload = dict(payload)
        glide_payload["filter"] = {
            "operator": "AND",
            "conditions": [
                {"field": "disaster.glide", "value": glide},
            ],
        }
        try:
            data = post("reports", glide_payload)
            reports = _parse_reports(data)
            logger.info("ReliefWeb GLIDE search: %d reports for %s", len(reports), glide)
        except Exception as e:
            logger.warning("ReliefWeb GLIDE search failed: %s", e)

    # Second try: name + country search (broader)
    if len(reports) < 3 and event_name:
        name_filters: dict[str, Any] = {"operator": "AND", "conditions": []}
        # Extract storm name (first word of event_name, skip "Tropical Cyclone")
        storm_name = event_name
        for prefix in ("Tropical Cyclone ", "Typhoon ", "Hurricane ", "Cyclone "):
            if storm_name.startswith(prefix):
                storm_name = storm_name[len(prefix):]
                break
        storm_name = storm_name.split("(")[0].strip().split("-")[0].strip()

        name_filters["conditions"].append(
            {"field": "title", "value": storm_name, "operator": "OR"}
        )
        if iso3_list:
            name_filters["conditions"].append(
                {"field": "country.iso3", "value": iso3_list}
            )
        name_payload = dict(payload)
        name_payload["filter"] = name_filters
        try:
            data = post("reports", name_payload)
            name_reports = _parse_reports(data)
            # Merge, avoiding duplicates
            seen = {r["report_id"] for r in reports}
            for r in name_reports:
                if r["report_id"] not in seen:
                    reports.append(r)
                    seen.add(r["report_id"])
            logger.info("ReliefWeb name search: %d total reports", len(reports))
        except Exception as e:
            logger.warning("ReliefWeb name search failed: %s", e)

    # Categorise reports
    for r in reports:
        title_lower = r["title"].lower()
        if any(k in title_lower for k in ("flash update", "flash appeal")):
            r["category"] = "flash_update"
        elif any(k in title_lower for k in ("situation report", "sitrep")):
            r["category"] = "sitrep"
        elif any(k in title_lower for k in ("government", "national", "ndmo", "ndrmo")):
            r["category"] = "government"
        elif any(k in title_lower for k in ("cluster", "wash", "shelter", "health", "food")):
            r["category"] = "cluster"
        else:
            r["category"] = "other"

    # Write to source_index.json
    _save_source_index(slug, reports)

    return reports


def _parse_reports(data: dict) -> list[dict]:
    """Parse ReliefWeb API response into report metadata dicts."""
    results = []
    for item in data.get("data", []):
        fields = item.get("fields", {})
        report_id = str(item.get("id", ""))

        # Source / publisher
        sources = fields.get("source", [])
        publisher = sources[0].get("name", "") if sources else "Unknown"

        # Date
        date_info = fields.get("date", {})
        published = None
        if isinstance(date_info, dict):
            published = date_info.get("created") or date_info.get("original")

        # URL
        url = fields.get("url", "")

        # File attachments
        files = fields.get("file", [])
        file_url = None
        if files:
            file_url = files[0].get("url")

        # Body excerpt (first 500 chars for AI narrative context)
        body = fields.get("body", "") or ""
        excerpt = body[:500].strip() if body else ""

        results.append({
            "report_id": report_id,
            "title": fields.get("title", ""),
            "publisher": publisher,
            "published_at": published,
            "url": url,
            "file_url": file_url,
            "excerpt": excerpt,
        })

    return results


def _save_source_index(slug: str, reports: list[dict]) -> None:
    """Save discovered reports to source_index.json."""
    si_path = source_index_file(slug)
    si_path.parent.mkdir(parents=True, exist_ok=True)

    # Load existing source index if present
    existing: dict = {}
    if si_path.exists():
        try:
            existing = _read_json(si_path)
        except Exception:
            existing = {}

    existing_sources = existing.get("sources", [])
    seen_ids = {s.get("source_id", "") for s in existing_sources}

    # Add new ReliefWeb reports
    for r in reports:
        sid = f"rw-report-{r['report_id']}"
        if sid in seen_ids:
            continue
        existing_sources.append({
            "source_id": sid,
            "source_type": "reliefweb",
            "title": r["title"],
            "publisher": r.get("publisher"),
            "url": r.get("url", ""),
            "file_url": r.get("file_url"),
            "published_at": r.get("published_at"),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "category": r.get("category", "other"),
            "excerpt": r.get("excerpt", ""),
        })

    existing["schema_version"] = "1.0"
    existing["event_slug"] = slug
    existing["updated_at"] = datetime.now(timezone.utc).isoformat()
    existing["sources"] = existing_sources

    _write_json(existing, si_path)
    logger.info("Wrote %d sources to %s", len(existing_sources), si_path)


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
