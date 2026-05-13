"""OCHA CHD storm exposure adapter.

Fetches and parses public exposure data from the OCHA Centre for
Humanitarian Data (CHD) storm impact harmonisation dashboard. The
dashboard exposes source-specific population exposure estimates from
ADAM, GDACS, and CHD at country and admin-1 levels.

Public data URLs:
  - Country: https://ocha-dap.github.io/ds-storm-impact-harmonisation/assets/exposure_data.json
  - Admin-1: https://ocha-dap.github.io/ds-storm-impact-harmonisation/assets/adm1_exposure_data.json

Sprint 8 backlog item: OCHA CHD exposure adapter.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import EVENTS_DIR
from ..schemas import _write_json

logger = logging.getLogger(__name__)

CHD_BASE_URL = "https://ocha-dap.github.io/ds-storm-impact-harmonisation/assets"
CHD_COUNTRY_URL = f"{CHD_BASE_URL}/exposure_data.json"
CHD_ADMIN1_URL = f"{CHD_BASE_URL}/adm1_exposure_data.json"

# Wind band suffixes used in CHD exposure fields
_EXPOSURE_BANDS = ["34kt", "50kt", "64kt"]
_SOURCES = ["adam", "gdacs", "chd"]


@dataclass
class CHDExposureRecord:
    """Single country or admin-1 exposure record from the CHD dashboard."""

    # Storm identity
    event_id: int = 0
    episode_id: int = 0
    sid: str = ""
    atcf_id: str = ""
    storm_id: str = ""
    name: str = ""
    season: int = 0
    from_date: str = ""
    genesis_basin: str = ""
    alert_level: str = ""
    source: str = ""

    # Geography
    iso3: str = ""
    country_name: str = ""
    adm1_name: str = ""
    fips_admin: str = ""
    gmi_admin: str = ""

    # Source-specific exposure estimates (population)
    pop_34kt_adam: int | None = None
    pop_50kt_adam: int | None = None
    pop_64kt_adam: int | None = None
    pop_34kt_gdacs: int | None = None
    pop_50kt_gdacs: int | None = None  # Not in country JSON, only admin-1
    pop_64kt_gdacs: int | None = None
    pop_34kt_chd: int | None = None
    pop_50kt_chd: int | None = None
    pop_64kt_chd: int | None = None

    @property
    def has_adam(self) -> bool:
        return any(v is not None and v > 0 for v in [
            self.pop_34kt_adam, self.pop_50kt_adam, self.pop_64kt_adam
        ])

    @property
    def has_gdacs(self) -> bool:
        return any(v is not None and v > 0 for v in [
            self.pop_34kt_gdacs, self.pop_50kt_gdacs, self.pop_64kt_gdacs
        ])

    @property
    def has_chd(self) -> bool:
        return any(v is not None and v > 0 for v in [
            self.pop_34kt_chd, self.pop_50kt_chd, self.pop_64kt_chd
        ])

    @property
    def max_population(self) -> int:
        """Return highest population estimate across all sources and bands."""
        values = [
            self.pop_34kt_adam, self.pop_50kt_adam, self.pop_64kt_adam,
            self.pop_34kt_gdacs, self.pop_50kt_gdacs, self.pop_64kt_gdacs,
            self.pop_34kt_chd, self.pop_50kt_chd, self.pop_64kt_chd,
        ]
        valid = [v for v in values if v is not None and v > 0]
        return max(valid) if valid else 0

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "event_id": self.event_id,
            "episode_id": self.episode_id,
            "sid": self.sid,
            "atcf_id": self.atcf_id,
            "storm_id": self.storm_id,
            "name": self.name,
            "season": self.season,
            "from_date": self.from_date,
            "iso3": self.iso3,
            "country_name": self.country_name,
            "alert_level": self.alert_level,
        }
        if self.adm1_name:
            d["adm1_name"] = self.adm1_name
            d["fips_admin"] = self.fips_admin
            d["gmi_admin"] = self.gmi_admin

        # Source estimates
        for src in _SOURCES:
            for band in _EXPOSURE_BANDS:
                key = f"pop_{band}_{src}"
                val = getattr(self, key, None)
                if val is not None:
                    d[key] = int(val)

        d["sources_available"] = []
        if self.has_adam:
            d["sources_available"].append("adam")
        if self.has_gdacs:
            d["sources_available"].append("gdacs")
        if self.has_chd:
            d["sources_available"].append("chd")

        return d


@dataclass
class CHDStormSummary:
    """Aggregated CHD data for a single storm across all countries."""

    event_id: int = 0
    sid: str = ""
    atcf_id: str = ""
    name: str = ""
    season: int = 0
    from_date: str = ""
    country_records: list[CHDExposureRecord] = field(default_factory=list)
    admin1_records: list[CHDExposureRecord] = field(default_factory=list)

    @property
    def countries_affected(self) -> list[str]:
        return sorted({r.iso3 for r in self.country_records if r.iso3})

    @property
    def sources_available(self) -> list[str]:
        sources = set()
        for r in self.country_records:
            if r.has_adam:
                sources.add("adam")
            if r.has_gdacs:
                sources.add("gdacs")
            if r.has_chd:
                sources.add("chd")
        return sorted(sources)

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "sid": self.sid,
            "atcf_id": self.atcf_id,
            "name": self.name,
            "season": self.season,
            "from_date": self.from_date,
            "countries_affected": self.countries_affected,
            "sources_available": self.sources_available,
            "country_records": [r.to_dict() for r in self.country_records],
            "admin1_records": [r.to_dict() for r in self.admin1_records],
        }


def fetch_chd_exposure(
    level: str = "country",
    http_getter=None,
) -> list[CHDExposureRecord]:
    """Fetch CHD exposure data from the public dashboard.

    Args:
        level: "country" or "admin1".
        http_getter: Optional HTTP getter (for testing).

    Returns:
        List of parsed CHDExposureRecord objects.
    """
    getter = http_getter or _default_http_get
    url = CHD_COUNTRY_URL if level == "country" else CHD_ADMIN1_URL

    logger.info("Fetching CHD %s exposure from %s", level, url)
    try:
        raw = getter(url)
    except Exception as e:
        logger.warning("CHD fetch failed: %s", e)
        return []

    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        logger.warning("CHD JSON parse failed: %s", e)
        return []

    records_data = data.get("data", data) if isinstance(data, dict) else data
    if not isinstance(records_data, list):
        logger.warning("Unexpected CHD response format")
        return []

    records = []
    for item in records_data:
        rec = _parse_record(item)
        records.append(rec)

    logger.info("Parsed %d CHD %s records", len(records), level)
    return records


def lookup_storm(
    event_id: int | None = None,
    sid: str | None = None,
    name: str | None = None,
    season: int | None = None,
    iso3: str | None = None,
    records: list[CHDExposureRecord] | None = None,
    http_getter=None,
) -> list[CHDExposureRecord]:
    """Look up CHD exposure records for a specific storm.

    Filters by any combination of event_id, sid, name+season, or iso3.

    Args:
        event_id: GDACS event ID.
        sid: IBTrACS storm ID (e.g., "2024270N21285").
        name: Storm name (case-insensitive).
        season: Storm season year.
        iso3: Filter to specific country.
        records: Pre-loaded records (if None, fetches from CHD).
        http_getter: Optional HTTP getter.

    Returns:
        Matching CHDExposureRecord list.
    """
    if records is None:
        records = fetch_chd_exposure(level="country", http_getter=http_getter)

    matches = records
    if event_id is not None:
        matches = [r for r in matches if r.event_id == event_id]
    if sid:
        matches = [r for r in matches if r.sid == sid]
    if name:
        name_lower = name.lower()
        matches = [r for r in matches if r.name.lower() == name_lower]
    if season is not None:
        matches = [r for r in matches if r.season == season]
    if iso3:
        iso3_upper = iso3.upper()
        matches = [r for r in matches if r.iso3.upper() == iso3_upper]

    return matches


def get_storm_summary(
    event_id: int | None = None,
    sid: str | None = None,
    name: str | None = None,
    season: int | None = None,
    http_getter=None,
) -> CHDStormSummary | None:
    """Get aggregated CHD data for a single storm (country + admin1).

    Args:
        event_id: GDACS event ID.
        sid: IBTrACS storm ID.
        name: Storm name.
        season: Storm season year.
        http_getter: Optional HTTP getter.

    Returns:
        CHDStormSummary or None if not found.
    """
    country_records = lookup_storm(
        event_id=event_id, sid=sid, name=name, season=season,
        http_getter=http_getter,
    )
    if not country_records:
        return None

    # Determine canonical identity from first record
    first = country_records[0]

    # Fetch admin1 if available
    admin1_records = []
    try:
        all_admin1 = fetch_chd_exposure(level="admin1", http_getter=http_getter)
        admin1_records = lookup_storm(
            event_id=first.event_id, sid=first.sid,
            records=all_admin1,
        )
    except Exception as e:
        logger.warning("Could not fetch admin1 CHD data: %s", e)

    return CHDStormSummary(
        event_id=first.event_id,
        sid=first.sid,
        atcf_id=first.atcf_id,
        name=first.name,
        season=first.season,
        from_date=first.from_date,
        country_records=country_records,
        admin1_records=admin1_records,
    )


def write_chd_comparison(
    slug: str,
    summary: CHDStormSummary,
    output_dir: Path | None = None,
) -> Path:
    """Write CHD comparison data to the event's impact directory.

    Args:
        slug: Event slug.
        summary: CHD storm summary.
        output_dir: Override output directory.

    Returns:
        Path to written JSON file.
    """
    from ..paths import event_impact_dir

    out_dir = output_dir or event_impact_dir(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "chd_exposure.json"

    output = {
        "source": "ocha_chd_harmonisation_dashboard",
        "url": CHD_COUNTRY_URL,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        **summary.to_dict(),
    }
    _write_json(output, out_path)
    logger.info("Wrote CHD exposure: %s", out_path)
    return out_path


def _parse_record(item: dict) -> CHDExposureRecord:
    """Parse a single JSON record into CHDExposureRecord."""
    return CHDExposureRecord(
        event_id=_int_or_zero(item.get("event_id")),
        episode_id=_int_or_zero(item.get("episode_id")),
        sid=item.get("sid") or "",
        atcf_id=item.get("atcf_id") or "",
        storm_id=item.get("storm_id") or "",
        name=item.get("name") or "",
        season=_int_or_zero(item.get("season")),
        from_date=item.get("from_date") or "",
        genesis_basin=item.get("genesis_basin") or "",
        alert_level=item.get("alert_level") or "",
        source=item.get("source") or "",
        iso3=item.get("iso3") or "",
        country_name=item.get("country_name") or "",
        adm1_name=item.get("adm1_name") or "",
        fips_admin=item.get("fips_admin") or "",
        gmi_admin=item.get("gmi_admin") or "",
        pop_34kt_adam=_int_or_none(item.get("pop_34kt_adam")),
        pop_50kt_adam=_int_or_none(item.get("pop_50kt_adam")),
        pop_64kt_adam=_int_or_none(item.get("pop_64kt_adam")),
        pop_34kt_gdacs=_int_or_none(item.get("pop_34kt_gdacs")),
        pop_50kt_gdacs=_int_or_none(item.get("pop_50kt_gdacs")),
        pop_64kt_gdacs=_int_or_none(item.get("pop_64kt_gdacs")),
        pop_34kt_chd=_int_or_none(item.get("pop_34kt_chd")),
        pop_50kt_chd=_int_or_none(item.get("pop_50kt_chd")),
        pop_64kt_chd=_int_or_none(item.get("pop_64kt_chd")),
    )


def _int_or_none(val) -> int | None:
    """Convert to int or return None."""
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def _int_or_zero(val) -> int:
    """Convert to int or return 0."""
    if val is None:
        return 0
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


def _default_http_get(url: str) -> str:
    """Default HTTP getter using urllib."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")
