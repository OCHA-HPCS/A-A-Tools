"""GDACS exposure comparison adapter.

Fetches GDACS impact estimates and compares them against A&A Cell
WorldPop-based exposure calculations. Produces a source_comparison.json
alongside the initial_impact.json.

Roadmap ID: II-09.04
"""

from __future__ import annotations

import json
import logging
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import event_impact_dir
from .schemas import _read_json, _write_json

logger = logging.getLogger(__name__)

GDACS_API = "https://www.gdacs.org/gdacsapi/api"


@dataclass
class GDACSComparison:
    """Side-by-side comparison of A&A Cell vs GDACS estimates."""

    event_slug: str = ""
    gdacs_event_id: int | str | None = None

    # A&A Cell totals
    aa_population_total: int = 0
    aa_pop_by_band: dict[str, int] = field(default_factory=dict)
    aa_pop_by_country: dict[str, int] = field(default_factory=dict)

    # GDACS totals
    gdacs_population_total: int = 0
    gdacs_pop_by_buffer: dict[str, int] = field(default_factory=dict)

    # Comparison metrics
    ratio_aa_to_gdacs: float = 0.0
    absolute_difference: int = 0
    relative_difference_pct: float = 0.0

    # Metadata
    warnings: list[str] = field(default_factory=list)
    compared_at: str = ""

    def to_dict(self) -> dict:
        return {
            "event_slug": self.event_slug,
            "gdacs_event_id": self.gdacs_event_id,
            "aa_cell": {
                "population_total": self.aa_population_total,
                "population_by_band": self.aa_pop_by_band,
                "population_by_country": self.aa_pop_by_country,
            },
            "gdacs": {
                "population_total": self.gdacs_population_total,
                "population_by_buffer": self.gdacs_pop_by_buffer,
            },
            "comparison": {
                "ratio_aa_to_gdacs": self.ratio_aa_to_gdacs,
                "absolute_difference": self.absolute_difference,
                "relative_difference_pct": self.relative_difference_pct,
            },
            "warnings": self.warnings,
            "compared_at": self.compared_at,
        }


def fetch_gdacs_impact(
    event_id: int | str,
    event_type: str = "TC",
    http_getter=None,
) -> dict:
    """Fetch GDACS impact estimates for an event.

    Retrieves population exposure from GDACS event data and impact
    export endpoints. Returns raw impact dict.

    Args:
        event_id: GDACS event ID.
        event_type: Hazard type (TC, EQ, FL).
        http_getter: Optional HTTP getter for testing.

    Returns:
        Dict with population_affected, buffers, countries.
    """
    getter = http_getter or _default_http_get
    result: dict[str, Any] = {
        "population_affected": 0,
        "buffers": {},
        "countries": [],
        "warnings": [],
    }

    # Fetch event data
    url = f"{GDACS_API}/Events/geteventdata?eventtype={event_type}&eventid={event_id}"
    try:
        text = getter(url)
        data = json.loads(text)
        _extract_event_population(data, result)
    except Exception as e:
        result["warnings"].append(f"Event data fetch failed: {e}")
        logger.warning("GDACS event data fetch failed for %s: %s", event_id, e)

    return result


def compare_with_gdacs(
    slug: str,
    gdacs_event_id: int | str,
    aa_pop_total: int,
    aa_pop_by_band: dict[str, int] | None = None,
    aa_pop_by_country: dict[str, int] | None = None,
    event_type: str = "TC",
    http_getter=None,
) -> GDACSComparison:
    """Compare A&A Cell exposure against GDACS estimates.

    Args:
        slug: Event slug.
        gdacs_event_id: GDACS event ID for comparison.
        aa_pop_total: A&A Cell total population exposed.
        aa_pop_by_band: A&A Cell population by wind band.
        aa_pop_by_country: A&A Cell population by country ISO3.
        event_type: Hazard type.
        http_getter: Optional HTTP getter for testing.

    Returns:
        GDACSComparison with side-by-side metrics.
    """
    impact = fetch_gdacs_impact(gdacs_event_id, event_type, http_getter)
    gdacs_total = impact["population_affected"]

    abs_diff = aa_pop_total - gdacs_total
    rel_diff = 0.0
    ratio = 0.0
    warnings = list(impact.get("warnings", []))

    if gdacs_total > 0:
        rel_diff = (abs_diff / gdacs_total) * 100
        ratio = aa_pop_total / gdacs_total
    elif aa_pop_total > 0:
        warnings.append("GDACS population is 0 — cannot compute ratio")

    comp = GDACSComparison(
        event_slug=slug,
        gdacs_event_id=gdacs_event_id,
        aa_population_total=aa_pop_total,
        aa_pop_by_band=aa_pop_by_band or {},
        aa_pop_by_country=aa_pop_by_country or {},
        gdacs_population_total=gdacs_total,
        gdacs_pop_by_buffer=impact.get("buffers", {}),
        ratio_aa_to_gdacs=round(ratio, 3),
        absolute_difference=abs_diff,
        relative_difference_pct=round(rel_diff, 1),
        warnings=warnings,
        compared_at=datetime.now(timezone.utc).isoformat(),
    )

    return comp


def write_comparison(slug: str, comparison: GDACSComparison) -> Path:
    """Write source_comparison.json to the event impact directory."""
    output_path = event_impact_dir(slug) / "source_comparison.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(comparison.to_dict(), output_path)
    logger.info("Wrote source_comparison.json for %s", slug)
    return output_path


def _extract_event_population(data: dict, result: dict) -> None:
    """Extract population data from GDACS event data response."""
    props = data.get("properties", data)

    # Population from event properties
    pop = props.get("population")
    if isinstance(pop, dict):
        val = pop.get("value", 0)
        if val:
            result["population_affected"] = int(val)
    elif isinstance(pop, (int, float)) and pop > 0:
        result["population_affected"] = int(pop)

    # Countries
    countries = props.get("affectedcountries", [])
    if isinstance(countries, list):
        for c in countries:
            if isinstance(c, dict):
                result["countries"].append(c.get("iso3", c.get("countryname", "")))
            elif isinstance(c, str):
                result["countries"].append(c)

    # Impact buffer data
    impacts = props.get("impacts", [])
    for impact_src in impacts:
        resources = impact_src.get("resource", {})
        for buf_key in ("buffer39", "buffer74"):
            url = resources.get(buf_key)
            if url:
                result["buffers"][buf_key] = {"url": url, "population": 0}


def _default_http_get(url: str) -> str:
    """Default HTTP GET returning text."""
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "A-A-Tools/1.0",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")
