"""GDACS impact estimate parser.

Extracts GDACS's own population exposure estimates from their impact
export endpoint. These serve as the comparison baseline (NOT gold standard,
but useful for calibration).

GDACS provides population within km-based buffers (39 km, 74 km)
and alert-level-specific buffers around TC tracks.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class GDACSImpact:
    """Parsed GDACS impact estimate for one event."""
    event_id: int | str
    event_name: str = ""
    alert_level: str = ""
    severity: str = ""
    population_affected: int = 0
    population_by_buffer: dict[str, int] = field(default_factory=dict)
    countries_affected: list[str] = field(default_factory=list)
    iso3_list: list[str] = field(default_factory=list)
    source_data: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def parse_gdacs_impact(
    event_dir: Path,
    event_id: int | str,
) -> GDACSImpact:
    """Parse GDACS impact data from collected event directory.

    Reads from:
        - event_dir/impact.json (GDACS export/getimpact)
        - event_dir/event.json (GDACS event data - population fields)
        - event_dir/episode.json (GDACS episode data - severity)

    Args:
        event_dir: Directory with collected GDACS data.
        event_id: GDACS event ID.

    Returns:
        GDACSImpact with extracted population estimates.
    """
    result = GDACSImpact(event_id=event_id)
    warnings: list[str] = []

    # Parse impact export
    impact_path = event_dir / "impact.json"
    if impact_path.exists():
        try:
            impact_data = _read_json(impact_path)
            _extract_from_impact(result, impact_data)
        except Exception as e:
            warnings.append(f"Impact parse error: {e}")

    # Parse event data for additional fields
    event_path = event_dir / "event.json"
    if event_path.exists():
        try:
            event_data = _read_json(event_path)
            _extract_from_event(result, event_data)
        except Exception as e:
            warnings.append(f"Event parse error: {e}")

    # Parse episode data
    episode_path = event_dir / "episode.json"
    if episode_path.exists():
        try:
            episode_data = _read_json(episode_path)
            _extract_from_episode(result, episode_data)
        except Exception as e:
            warnings.append(f"Episode parse error: {e}")

    result.warnings = warnings
    return result


def _extract_from_impact(result: GDACSImpact, data: dict) -> None:
    """Extract population data from GDACS impact export.

    Handles two formats:
    1. New format from collector: {"buffers": {"buffer39": {"population": N}, ...}}
    2. Legacy format: direct GDACS export JSON with datums/scalars
    """
    # New format: buffers dict from updated collector
    buffers = data.get("buffers", {})
    if buffers:
        for buf_key, buf_data in buffers.items():
            pop = buf_data.get("population", 0)
            if pop:
                result.population_by_buffer[buf_key] = int(pop)
        # Use buffer39 (wider) as total population
        if "buffer39" in result.population_by_buffer:
            result.population_affected = result.population_by_buffer["buffer39"]
        elif result.population_by_buffer:
            result.population_affected = max(result.population_by_buffer.values())
        result.source_data = data
        return

    # Pattern 1: Direct population field
    if "population" in data:
        pop = data["population"]
        if isinstance(pop, (int, float)):
            result.population_affected = int(pop)
        elif isinstance(pop, dict):
            result.population_affected = int(pop.get("value", pop.get("total", 0)))

    # Pattern 2: Buffer-based population
    for key in data:
        key_lower = key.lower()
        if "population" in key_lower and "buffer" in key_lower:
            val = data[key]
            if isinstance(val, dict):
                for buf_key, buf_val in val.items():
                    result.population_by_buffer[buf_key] = int(buf_val) if buf_val else 0
            elif isinstance(val, (int, float)):
                result.population_by_buffer[key] = int(val)

    # Pattern 3: Items list with population per buffer distance
    items = data.get("items", data.get("data", []))
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                dist = item.get("distance", item.get("buffer_km", ""))
                pop = item.get("population", item.get("pop", 0))
                if dist and pop:
                    result.population_by_buffer[str(dist)] = int(pop)

    # Pattern 4: Countries list
    countries = data.get("countries", data.get("affectedcountries", []))
    if isinstance(countries, list):
        for c in countries:
            if isinstance(c, str):
                result.countries_affected.append(c)
            elif isinstance(c, dict):
                name = c.get("name", c.get("country", ""))
                iso3 = c.get("iso3", c.get("countrycode", ""))
                if name:
                    result.countries_affected.append(name)
                if iso3:
                    result.iso3_list.append(iso3)

    result.source_data = data


def _extract_from_event(result: GDACSImpact, data: dict) -> None:
    """Extract fields from GDACS event data."""
    # Navigate nested structure
    props = data
    if "properties" in data:
        props = data["properties"]

    result.event_name = result.event_name or props.get("name", props.get("eventname", ""))
    result.alert_level = result.alert_level or str(props.get("alertlevel", ""))

    # Population from event properties
    pop_data = props.get("population", {})
    if isinstance(pop_data, dict) and not result.population_affected:
        result.population_affected = int(pop_data.get("value", 0))
    elif isinstance(pop_data, (int, float)) and not result.population_affected:
        result.population_affected = int(pop_data)

    # Severity
    sev = props.get("severity", props.get("severitydata", {}))
    if isinstance(sev, dict):
        result.severity = str(sev.get("severity", sev.get("severity_value", "")))
    elif sev:
        result.severity = str(sev)

    # Countries
    country = props.get("country", "")
    if country and country not in result.countries_affected:
        result.countries_affected.append(country)

    iso3 = props.get("iso3", "")
    if iso3 and iso3 not in result.iso3_list:
        result.iso3_list.append(iso3)

    # Check for nested features with episode data
    episodes = props.get("episodes", [])
    if isinstance(episodes, list):
        for ep in episodes:
            ep_pop = ep.get("population", {})
            if isinstance(ep_pop, dict):
                val = ep_pop.get("value", 0)
                if val and int(val) > result.population_affected:
                    result.population_affected = int(val)


def _extract_from_episode(result: GDACSImpact, data: dict) -> None:
    """Extract fields from GDACS episode data."""
    props = data.get("properties", data)

    # Episode-level population
    pop = props.get("population", {})
    if isinstance(pop, dict):
        val = int(pop.get("value", 0))
        if val > result.population_affected:
            result.population_affected = val

    # Severity from episode
    sev = props.get("severity", {})
    if isinstance(sev, dict):
        result.severity = result.severity or str(sev.get("severity_value", ""))

    # Country list from episode
    countries = props.get("affectedcountries", [])
    if isinstance(countries, list):
        for c in countries:
            if isinstance(c, dict):
                iso3 = c.get("iso3", "")
                if iso3 and iso3 not in result.iso3_list:
                    result.iso3_list.append(iso3)


def _read_json(path: Path) -> dict:
    """Read JSON file."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
