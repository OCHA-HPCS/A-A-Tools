"""IBTrACS historical storm track adapter.

Fetches best-track data from the International Best Track Archive for
Climate Stewardship (IBTrACS). Provides canonical storm identifiers (SID),
track positions, and intensity data for historical tropical cyclones.

Data source:
    NOAA/NCEI IBTrACS v4:
    https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/

Available CSV products:
    - ibtracs.ALL.list.v04r01.csv (full archive, ~150MB)
    - ibtracs.since1980.list.v04r01.csv (1980+, ~80MB)
    - ibtracs.last3years.list.v04r01.csv (recent, ~5MB)
    - ibtracs.WP.list.v04r01.csv (Western Pacific only)
    - ibtracs.SP.list.v04r01.csv (South Pacific only)

Sprint 8 backlog item: IBTrACS historical/backfill adapter.
"""

from __future__ import annotations

import csv
import io
import logging
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import EVENTS_DIR
from ..schemas import _write_json

logger = logging.getLogger(__name__)

IBTRACS_BASE_URL = (
    "https://www.ncei.noaa.gov/data/"
    "international-best-track-archive-for-climate-stewardship-ibtracs/"
    "v04r01/access/csv"
)

IBTRACS_DATASETS = {
    "last3years": f"{IBTRACS_BASE_URL}/ibtracs.last3years.list.v04r01.csv",
    "since1980": f"{IBTRACS_BASE_URL}/ibtracs.since1980.list.v04r01.csv",
    "all": f"{IBTRACS_BASE_URL}/ibtracs.ALL.list.v04r01.csv",
    "WP": f"{IBTRACS_BASE_URL}/ibtracs.WP.list.v04r01.csv",
    "SP": f"{IBTRACS_BASE_URL}/ibtracs.SP.list.v04r01.csv",
    "EP": f"{IBTRACS_BASE_URL}/ibtracs.EP.list.v04r01.csv",
    "NA": f"{IBTRACS_BASE_URL}/ibtracs.NA.list.v04r01.csv",
}

# Key IBTrACS CSV column names
_COL_SID = "SID"
_COL_SEASON = "SEASON"
_COL_NAME = "NAME"
_COL_BASIN = "BASIN"
_COL_ISO_TIME = "ISO_TIME"
_COL_LAT = "LAT"
_COL_LON = "LON"
_COL_WMO_WIND = "WMO_WIND"
_COL_WMO_PRES = "WMO_PRES"
_COL_USA_WIND = "USA_WIND"
_COL_USA_SSHS = "USA_SSHS"
_COL_NATURE = "NATURE"
_COL_DIST2LAND = "DIST2LAND"
_COL_LANDFALL = "LANDFALL"
_COL_USA_ATCF_ID = "USA_ATCF_ID"


@dataclass
class IBTrACSTrackPoint:
    """Single track point from IBTrACS."""

    iso_time: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    wmo_wind_kt: float = 0.0
    wmo_pressure_mb: float = 0.0
    usa_wind_kt: float = 0.0
    usa_sshs: int = -5  # Saffir-Simpson category (-5 = missing)
    nature: str = ""  # TS, ET, DS, SS, NR, MX
    dist2land_km: float = 0.0
    landfall: int = 0  # 0=no, 1=within 1hr

    def to_dict(self) -> dict:
        return {
            "iso_time": self.iso_time,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "wmo_wind_kt": self.wmo_wind_kt,
            "wmo_pressure_mb": self.wmo_pressure_mb,
            "usa_wind_kt": self.usa_wind_kt,
            "usa_sshs": self.usa_sshs,
            "nature": self.nature,
            "dist2land_km": self.dist2land_km,
            "landfall": self.landfall,
        }


@dataclass
class IBTrACSStorm:
    """Complete storm record from IBTrACS."""

    sid: str = ""
    name: str = ""
    season: int = 0
    basin: str = ""
    atcf_id: str = ""
    track: list[IBTrACSTrackPoint] = field(default_factory=list)

    @property
    def start_date(self) -> str:
        if self.track:
            return self.track[0].iso_time
        return ""

    @property
    def end_date(self) -> str:
        if self.track:
            return self.track[-1].iso_time
        return ""

    @property
    def max_wind_kt(self) -> float:
        winds = [p.wmo_wind_kt for p in self.track if p.wmo_wind_kt > 0]
        return max(winds) if winds else 0.0

    @property
    def min_pressure_mb(self) -> float:
        pressures = [p.wmo_pressure_mb for p in self.track if p.wmo_pressure_mb > 0]
        return min(pressures) if pressures else 0.0

    @property
    def max_sshs_category(self) -> int:
        cats = [p.usa_sshs for p in self.track if p.usa_sshs > -5]
        return max(cats) if cats else -5

    @property
    def made_landfall(self) -> bool:
        return any(p.landfall > 0 for p in self.track)

    @property
    def track_as_geojson(self) -> dict:
        """Return track as a GeoJSON LineString."""
        coords = [
            [p.longitude, p.latitude] for p in self.track
            if p.latitude != 0 or p.longitude != 0
        ]
        return {
            "type": "LineString",
            "coordinates": coords,
        }

    def to_dict(self) -> dict:
        return {
            "sid": self.sid,
            "name": self.name,
            "season": self.season,
            "basin": self.basin,
            "atcf_id": self.atcf_id,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "max_wind_kt": self.max_wind_kt,
            "min_pressure_mb": self.min_pressure_mb,
            "max_sshs_category": self.max_sshs_category,
            "made_landfall": self.made_landfall,
            "track_points": len(self.track),
            "track": [p.to_dict() for p in self.track],
        }


def fetch_ibtracs_storms(
    dataset: str = "last3years",
    basin: str | None = None,
    season: int | None = None,
    name: str | None = None,
    sid: str | None = None,
    http_getter=None,
) -> list[IBTrACSStorm]:
    """Fetch and parse IBTrACS storm data.

    Args:
        dataset: Which IBTrACS dataset to use (last3years, since1980, all, WP, SP, etc.).
        basin: Filter by basin code (WP, SP, EP, NA, etc.).
        season: Filter by season year.
        name: Filter by storm name (case-insensitive).
        sid: Filter by specific SID.
        http_getter: Optional HTTP getter (for testing).

    Returns:
        List of IBTrACSStorm records.
    """
    getter = http_getter or _default_http_get
    url = IBTRACS_DATASETS.get(dataset)
    if not url:
        logger.error("Unknown IBTrACS dataset: %s", dataset)
        return []

    logger.info("Fetching IBTrACS %s data from %s", dataset, url)
    raw = getter(url)

    storms = _parse_ibtracs_csv(raw)
    logger.info("Parsed %d storms from IBTrACS %s", len(storms), dataset)

    # Apply filters
    if basin:
        basin_upper = basin.upper()
        storms = [s for s in storms if s.basin.upper() == basin_upper]
    if season is not None:
        storms = [s for s in storms if s.season == season]
    if name:
        name_upper = name.upper()
        storms = [s for s in storms if s.name.upper() == name_upper]
    if sid:
        storms = [s for s in storms if s.sid == sid]

    return storms


def lookup_storm_by_gdacs_event(
    event_id: int,
    event_name: str,
    event_season: int,
    storms: list[IBTrACSStorm] | None = None,
    http_getter=None,
) -> IBTrACSStorm | None:
    """Look up an IBTrACS storm matching a GDACS event.

    Matches by name + season (primary) or ATCF ID.

    Args:
        event_id: GDACS event ID (not directly in IBTrACS, used for logging).
        event_name: Storm name from GDACS.
        event_season: Season year.
        storms: Pre-loaded storms (fetches if None).
        http_getter: Optional HTTP getter.

    Returns:
        Matching IBTrACSStorm or None.
    """
    if storms is None:
        storms = fetch_ibtracs_storms(
            dataset="last3years", season=event_season, http_getter=http_getter,
        )

    name_upper = event_name.upper().strip()
    matches = [s for s in storms if s.name.upper() == name_upper and s.season == event_season]

    if len(matches) == 1:
        return matches[0]
    elif len(matches) > 1:
        logger.warning("Multiple IBTrACS matches for %s %d", event_name, event_season)
        return matches[0]

    logger.info("No IBTrACS match for GDACS %d (%s %d)", event_id, event_name, event_season)
    return None


def write_ibtracs_data(
    slug: str,
    storm: IBTrACSStorm,
    output_dir: Path | None = None,
) -> Path:
    """Write IBTrACS storm data to the event's impact directory.

    Args:
        slug: Event slug.
        storm: IBTrACS storm record.
        output_dir: Override output directory.

    Returns:
        Path to written JSON file.
    """
    from ..paths import event_impact_dir

    out_dir = output_dir or event_impact_dir(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "ibtracs_track.json"

    output = {
        "source": "ibtracs_v04r01",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        **storm.to_dict(),
    }
    _write_json(output, out_path)
    logger.info("Wrote IBTrACS track: %s (%d points)", out_path, len(storm.track))
    return out_path


def _parse_ibtracs_csv(raw: str) -> list[IBTrACSStorm]:
    """Parse IBTrACS CSV into storm records.

    IBTrACS CSV has a header row, a units row, then data rows.
    Multiple rows per storm (one per track point), grouped by SID.
    """
    lines = raw.splitlines()
    if len(lines) < 3:
        return []

    # First line is header, second is units, rest are data
    header = lines[0]
    data_lines = lines[2:]  # Skip units row

    reader = csv.DictReader(io.StringIO(header + "\n" + "\n".join(data_lines)))

    storms_by_sid: dict[str, IBTrACSStorm] = {}

    for row in reader:
        sid = row.get(_COL_SID, "").strip()
        if not sid:
            continue

        if sid not in storms_by_sid:
            storms_by_sid[sid] = IBTrACSStorm(
                sid=sid,
                name=row.get(_COL_NAME, "").strip(),
                season=_safe_int(row.get(_COL_SEASON, "")),
                basin=row.get(_COL_BASIN, "").strip(),
                atcf_id=row.get(_COL_USA_ATCF_ID, "").strip(),
            )

        point = IBTrACSTrackPoint(
            iso_time=row.get(_COL_ISO_TIME, "").strip(),
            latitude=_safe_float(row.get(_COL_LAT, "")),
            longitude=_safe_float(row.get(_COL_LON, "")),
            wmo_wind_kt=_safe_float(row.get(_COL_WMO_WIND, "")),
            wmo_pressure_mb=_safe_float(row.get(_COL_WMO_PRES, "")),
            usa_wind_kt=_safe_float(row.get(_COL_USA_WIND, "")),
            usa_sshs=_safe_int(row.get(_COL_USA_SSHS, "-5")),
            nature=row.get(_COL_NATURE, "").strip(),
            dist2land_km=_safe_float(row.get(_COL_DIST2LAND, "")),
            landfall=_safe_int(row.get(_COL_LANDFALL, "0")),
        )
        storms_by_sid[sid].track.append(point)

    return list(storms_by_sid.values())


def _safe_float(val: str) -> float:
    """Parse float, returning 0.0 on failure."""
    try:
        v = val.strip()
        if not v or v == " ":
            return 0.0
        return float(v)
    except (ValueError, TypeError):
        return 0.0


def _safe_int(val: str) -> int:
    """Parse int, returning 0 on failure."""
    try:
        v = val.strip()
        if not v or v == " ":
            return 0
        return int(float(v))
    except (ValueError, TypeError):
        return 0


def _default_http_get(url: str) -> str:
    """Default HTTP getter using urllib."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8")
