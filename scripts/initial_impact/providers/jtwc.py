"""JTWC/ATCF tropical cyclone provider.

Fetches real-time and best-track data from the Joint Typhoon Warning Center
(JTWC) and parses ATCF (Automated Tropical Cyclone Forecasting) format data.

JTWC provides:
  - Warnings and TC forecasts for the Western Pacific, Indian Ocean, Southern
    Hemisphere (military/civil responsibility areas).
  - Best-track files in ATCF format.
  - Wind radii at 34, 50, and 64 kt thresholds by quadrant.

Data sources:
  - JTWC warnings: https://www.metoc.navy.mil/jtwc/jtwc.html
  - JTWC ATCF data: https://www.metoc.navy.mil/jtwc/products/
  - NHC ATCF (Atlantic/East Pacific): https://ftp.nhc.noaa.gov/atcf/

ATCF format reference:
  - b-deck: best track (post-analysis)
  - a-deck: automated aids
  - f-deck: fixes

Sprint 8 backlog item: JTWC/ATCF provider.
"""

from __future__ import annotations

import logging
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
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

# JTWC best track files (b-deck)
JTWC_BDECK_URL = "https://www.metoc.navy.mil/jtwc/products/best-tracks/{year}/{basin}/{file}"
# NHC ATCF b-deck (Atlantic and East Pacific)
NHC_BDECK_URL = "https://ftp.nhc.noaa.gov/atcf/btk/{file}"
# NHC advisory ATCF a-deck
NHC_ADECK_URL = "https://ftp.nhc.noaa.gov/atcf/aid_public/{file}"

# Basin codes for ATCF
ATCF_BASINS = {
    "WP": "Western Pacific",
    "IO": "Indian Ocean",
    "SH": "Southern Hemisphere",
    "CP": "Central Pacific",
    "EP": "Eastern Pacific",
    "AL": "Atlantic",
}

# Wind radii quadrants
_QUADRANTS = ["NE", "SE", "SW", "NW"]


@dataclass
class ATCFTrackPoint:
    """Single ATCF b-deck or a-deck track point."""

    datetime_utc: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    max_wind_kt: float = 0.0
    min_pressure_mb: float = 0.0
    development_level: str = ""  # DB, TD, TS, TY, ST, TC, HU, etc.
    wind_radii_34kt: dict[str, float] = field(default_factory=dict)  # NE, SE, SW, NW in nm
    wind_radii_50kt: dict[str, float] = field(default_factory=dict)
    wind_radii_64kt: dict[str, float] = field(default_factory=dict)
    forecast_hour: int = 0  # 0 = analysis, >0 = forecast

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "datetime_utc": self.datetime_utc,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "max_wind_kt": self.max_wind_kt,
            "min_pressure_mb": self.min_pressure_mb,
            "development_level": self.development_level,
        }
        if self.wind_radii_34kt:
            d["wind_radii_34kt_nm"] = self.wind_radii_34kt
        if self.wind_radii_50kt:
            d["wind_radii_50kt_nm"] = self.wind_radii_50kt
        if self.wind_radii_64kt:
            d["wind_radii_64kt_nm"] = self.wind_radii_64kt
        if self.forecast_hour > 0:
            d["forecast_hour"] = self.forecast_hour
        return d


@dataclass
class ATCFStorm:
    """Parsed ATCF storm record with track and wind radii."""

    basin: str = ""
    cyclone_number: int = 0
    year: int = 0
    name: str = ""
    atcf_id: str = ""  # e.g., "WP012024"
    track: list[ATCFTrackPoint] = field(default_factory=list)

    @property
    def start_date(self) -> str:
        if self.track:
            return self.track[0].datetime_utc
        return ""

    @property
    def end_date(self) -> str:
        if self.track:
            return self.track[-1].datetime_utc
        return ""

    @property
    def max_wind_kt(self) -> float:
        winds = [p.max_wind_kt for p in self.track if p.max_wind_kt > 0]
        return max(winds) if winds else 0.0

    @property
    def min_pressure_mb(self) -> float:
        pressures = [p.min_pressure_mb for p in self.track if p.min_pressure_mb > 0]
        return min(pressures) if pressures else 0.0

    @property
    def has_wind_radii(self) -> bool:
        return any(
            p.wind_radii_34kt or p.wind_radii_50kt or p.wind_radii_64kt
            for p in self.track
        )

    def analysis_points(self) -> list[ATCFTrackPoint]:
        """Return only analysis (tau=0) points."""
        return [p for p in self.track if p.forecast_hour == 0]

    def forecast_points(self) -> list[ATCFTrackPoint]:
        """Return only forecast (tau>0) points."""
        return [p for p in self.track if p.forecast_hour > 0]

    def to_dict(self) -> dict:
        return {
            "basin": self.basin,
            "cyclone_number": self.cyclone_number,
            "year": self.year,
            "name": self.name,
            "atcf_id": self.atcf_id,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "max_wind_kt": self.max_wind_kt,
            "min_pressure_mb": self.min_pressure_mb,
            "has_wind_radii": self.has_wind_radii,
            "track_points": len(self.track),
            "analysis_points": len(self.analysis_points()),
            "track": [p.to_dict() for p in self.track],
        }


class JTWCEventFinder(EventFinder):
    """JTWC/ATCF provider: discovers events from NHC/JTWC ATCF data."""

    provider_name = "jtwc"

    def __init__(self, http_getter=None):
        self._http_get = http_getter or _default_http_get

    def find_new_events(
        self,
        hazard: str,
        since: datetime | None = None,
    ) -> list[EventCandidate]:
        """Find TC events from ATCF.

        Note: JTWC/NHC don't expose a search API. This method returns an
        empty list — use find_event_by_id with a known ATCF ID instead.
        For real-time discovery, rely on GDACS which ingests JTWC data.
        """
        # JTWC doesn't have a discovery API; rely on GDACS for discovery
        return []

    def find_event_by_id(
        self,
        event_id: str,
        metadata: dict | None = None,
    ) -> EventCandidate | None:
        """Look up a specific storm by ATCF ID (e.g., 'WP012024').

        Args:
            event_id: ATCF cyclone ID (basin + number + year).
            metadata: Optional extra lookup parameters.
        """
        storm = fetch_atcf_bdeck(event_id, http_getter=self._http_get)
        if storm is None:
            return None

        record = ProviderRecord(
            provider_name="jtwc",
            provider_event_id=event_id,
            event_name=storm.name or f"TC {event_id}",
            hazard_type="TC",
            alert_level="",
            iso3_list=[],
            event_date=storm.start_date,
            extra={
                "atcf_id": storm.atcf_id,
                "basin": storm.basin,
                "max_wind_kt": storm.max_wind_kt,
            },
        )

        return EventCandidate(
            candidate_id=generate_candidate_id(),
            event_name=record.event_name,
            hazard_type="TC",
            event_date=storm.start_date,
            provider_records=[record.to_dict()],
            created_at=datetime.now(timezone.utc).isoformat(),
        )


class JTWCHazardProvider(HazardDataProvider):
    """Fetches ATCF best-track geometry for wind radii and track."""

    provider_name = "jtwc"

    def __init__(self, http_getter=None):
        self._http_get = http_getter or _default_http_get

    def fetch_hazard_details(self, selected_event: SelectedEvent) -> HazardGeometry | None:
        """Fetch ATCF best-track for a selected event.

        Requires atcf_id in selected_event metadata or provider records.
        """
        atcf_id = _extract_atcf_id(selected_event)
        if not atcf_id:
            logger.warning("No ATCF ID found for event %s", selected_event.slug)
            return None

        storm = fetch_atcf_bdeck(atcf_id, http_getter=self._http_get)
        if storm is None:
            return None

        return _storm_to_hazard_geometry(storm, slug=selected_event.slug)


def fetch_atcf_bdeck(
    atcf_id: str,
    http_getter=None,
) -> ATCFStorm | None:
    """Fetch and parse an ATCF b-deck file.

    Args:
        atcf_id: ATCF cyclone ID (e.g., "WP012024", "AL052024").
        http_getter: Optional HTTP getter.

    Returns:
        Parsed ATCFStorm or None on failure.
    """
    getter = http_getter or _default_http_get
    basin = atcf_id[:2].upper()
    filename = f"b{atcf_id.lower()}.dat"

    # Try NHC first for AL/EP/CP, JTWC for others
    url = NHC_BDECK_URL.format(file=filename)
    if basin not in ("AL", "EP", "CP"):
        # JTWC URL pattern — try generic
        url = NHC_BDECK_URL.format(file=filename)  # NHC mirror has many basins

    try:
        raw = getter(url)
    except Exception as e:
        logger.info("ATCF b-deck not found at %s: %s", url, e)
        return None

    storm = parse_atcf_data(raw, atcf_id=atcf_id)
    if storm and storm.track:
        logger.info("Parsed ATCF %s: %d track points, max wind %d kt",
                    atcf_id, len(storm.track), int(storm.max_wind_kt))
    return storm


def parse_atcf_data(
    raw: str,
    atcf_id: str = "",
) -> ATCFStorm | None:
    """Parse ATCF format data (b-deck or a-deck).

    ATCF format is comma-separated with fixed-width fields:
    BASIN, CY, YYYYMMDDHH, TECHNUM/MIN, TECH, TAU, LAT, LON, VMAX, MSLP,
    TY, RAD, WINDCODE, RAD1, RAD2, RAD3, RAD4, ...

    Args:
        raw: Raw ATCF text content.
        atcf_id: Expected ATCF ID for validation.

    Returns:
        Parsed ATCFStorm or None.
    """
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if not lines:
        return None

    storm = ATCFStorm(atcf_id=atcf_id)
    track_by_time: dict[str, ATCFTrackPoint] = {}

    for line in lines:
        fields = [f.strip() for f in line.split(",")]
        if len(fields) < 12:
            continue

        try:
            basin = fields[0]
            cyclone_num = _safe_int(fields[1])
            dtg = fields[2]  # YYYYMMDDHH
            tau = _safe_int(fields[5])
            lat_str = fields[6]
            lon_str = fields[7]
            vmax = _safe_float(fields[8])
            mslp = _safe_float(fields[9])
            dev_level = fields[10] if len(fields) > 10 else ""
            rad_threshold = _safe_int(fields[11]) if len(fields) > 11 else 0
        except (IndexError, ValueError):
            continue

        # Parse lat/lon (format: 123N or 1234W)
        lat = _parse_atcf_coord(lat_str, "NS")
        lon = _parse_atcf_coord(lon_str, "EW")

        if not storm.basin:
            storm.basin = basin
            storm.cyclone_number = cyclone_num
            storm.year = int(dtg[:4]) if len(dtg) >= 4 else 0
            if not storm.atcf_id:
                storm.atcf_id = f"{basin}{cyclone_num:02d}{storm.year}"

        # Format datetime
        dt_str = ""
        if len(dtg) >= 10:
            dt_str = f"{dtg[:4]}-{dtg[4:6]}-{dtg[6:8]}T{dtg[8:10]}:00:00Z"

        # Track point key (datetime + tau)
        point_key = f"{dtg}_{tau}"

        if point_key not in track_by_time:
            track_by_time[point_key] = ATCFTrackPoint(
                datetime_utc=dt_str,
                latitude=lat,
                longitude=lon,
                max_wind_kt=vmax,
                min_pressure_mb=mslp,
                development_level=dev_level,
                forecast_hour=tau,
            )

        point = track_by_time[point_key]

        # Parse wind radii if present
        if rad_threshold > 0 and len(fields) >= 16:
            radii = {
                "NE": _safe_float(fields[13]) if len(fields) > 13 else 0,
                "SE": _safe_float(fields[14]) if len(fields) > 14 else 0,
                "SW": _safe_float(fields[15]) if len(fields) > 15 else 0,
                "NW": _safe_float(fields[16]) if len(fields) > 16 else 0,
            }
            # Only store if there are actual values
            if any(v > 0 for v in radii.values()):
                if rad_threshold == 34:
                    point.wind_radii_34kt = radii
                elif rad_threshold == 50:
                    point.wind_radii_50kt = radii
                elif rad_threshold == 64:
                    point.wind_radii_64kt = radii

    if not track_by_time:
        return None

    # Sort track by datetime then tau
    sorted_keys = sorted(track_by_time.keys())
    storm.track = [track_by_time[k] for k in sorted_keys]

    # Try to extract name from fields (often in extended columns)
    # Name is not standard in all ATCF formats; may need external lookup
    return storm


def write_atcf_data(
    slug: str,
    storm: ATCFStorm,
    output_dir: Path | None = None,
) -> Path:
    """Write ATCF storm data to the event directory.

    Args:
        slug: Event slug.
        storm: Parsed ATCF storm.
        output_dir: Override output directory.

    Returns:
        Path to written JSON file.
    """
    from ..paths import event_impact_dir
    from ..schemas import _write_json

    out_dir = output_dir or event_impact_dir(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "atcf_track.json"

    output = {
        "source": "jtwc_atcf",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        **storm.to_dict(),
    }
    _write_json(output, out_path)
    logger.info("Wrote ATCF track: %s", out_path)
    return out_path


def _storm_to_hazard_geometry(storm: ATCFStorm, slug: str = "") -> HazardGeometry | None:
    """Convert ATCFStorm to HazardGeometry schema.

    Uses the most recent analysis point with wind radii to build
    wind footprint polygons via circular quadrant approximation.
    """
    if not storm.track:
        return None

    # Build track coordinates
    analysis = storm.analysis_points()
    if not analysis:
        analysis = storm.track

    track_coords = [
        [p.longitude, p.latitude] for p in analysis
        if p.latitude != 0 or p.longitude != 0
    ]

    track_points = [{
        "type": "LineString",
        "coordinates": track_coords,
        "properties": {"atcf_id": storm.atcf_id},
    }]

    # Find latest point with wind radii for wind footprint
    radii_point = None
    for p in reversed(analysis):
        if p.wind_radii_34kt or p.wind_radii_50kt or p.wind_radii_64kt:
            radii_point = p
            break

    wind_radii = []
    if radii_point:
        for band_id, radii in [
            ("wind_64kt", radii_point.wind_radii_64kt),
            ("wind_50kt", radii_point.wind_radii_50kt),
            ("wind_34kt", radii_point.wind_radii_34kt),
        ]:
            if not radii or not any(v > 0 for v in radii.values()):
                continue
            # Build approximate polygon from quadrant radii
            poly = _radii_to_polygon(
                radii_point.latitude, radii_point.longitude, radii,
            )
            if poly:
                wind_radii.append({
                    "type": "Polygon",
                    "coordinates": poly,
                    "properties": {"class": band_id},
                })

    # Compute bounding box
    bbox = []
    if track_coords:
        lons = [c[0] for c in track_coords]
        lats = [c[1] for c in track_coords]
        bbox = [min(lons), min(lats), max(lons), max(lats)]

    return HazardGeometry(
        event_slug=slug,
        source_provider="jtwc",
        geometry_type="TC",
        track_points=track_points,
        wind_radii=wind_radii,
        cones=[],
        alert_polygons=[],
        bbox=bbox,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )


def _radii_to_polygon(
    center_lat: float,
    center_lon: float,
    radii_nm: dict[str, float],
    segments_per_quadrant: int = 10,
) -> list[list[list[float]]] | None:
    """Convert quadrant wind radii (NM) to approximate polygon coordinates.

    Creates a polygon ring by interpolating radii across each quadrant.

    Args:
        center_lat: Center latitude.
        center_lon: Center longitude.
        radii_nm: Dict with NE, SE, SW, NW radii in nautical miles.
        segments_per_quadrant: Number of segments per 90° arc.

    Returns:
        Polygon coordinates (GeoJSON format) or None.
    """
    import math

    if not radii_nm or not any(v > 0 for v in radii_nm.values()):
        return None

    # Convert NM to approximate degrees (1 NM ≈ 1/60 degree latitude)
    nm_to_deg_lat = 1.0 / 60.0
    nm_to_deg_lon = 1.0 / (60.0 * math.cos(math.radians(center_lat)))

    # Quadrant order: NE (0-90°), SE (90-180°), SW (180-270°), NW (270-360°)
    quadrant_angles = [
        (0, 90, radii_nm.get("NE", 0)),
        (90, 180, radii_nm.get("SE", 0)),
        (180, 270, radii_nm.get("SW", 0)),
        (270, 360, radii_nm.get("NW", 0)),
    ]

    coords: list[list[float]] = []
    for start_angle, end_angle, radius_nm in quadrant_angles:
        if radius_nm <= 0:
            radius_nm = 0.01  # Tiny radius to keep polygon valid

        for i in range(segments_per_quadrant):
            angle = math.radians(
                start_angle + (end_angle - start_angle) * i / segments_per_quadrant
            )
            # Bearing: 0=North, 90=East (geographic convention)
            dx = radius_nm * nm_to_deg_lon * math.sin(angle)
            dy = radius_nm * nm_to_deg_lat * math.cos(angle)
            coords.append([round(center_lon + dx, 4), round(center_lat + dy, 4)])

    # Close the ring
    if coords:
        coords.append(coords[0])

    return [coords] if coords else None


def _extract_atcf_id(selected_event: SelectedEvent) -> str:
    """Extract ATCF ID from a SelectedEvent."""
    # Check extra metadata on the event
    if hasattr(selected_event, "extra") and selected_event.extra:
        atcf = selected_event.extra.get("atcf_id", "")
        if atcf:
            return atcf

    # Check provider records
    if hasattr(selected_event, "provider_records"):
        for pr in selected_event.provider_records:
            if hasattr(pr, "extra") and pr.extra:
                atcf = pr.extra.get("atcf_id", "")
                if atcf:
                    return atcf

    return ""


def _parse_atcf_coord(val: str, hemispheres: str) -> float:
    """Parse ATCF coordinate string (e.g., '123N', '12345W', '1234').

    ATCF stores coordinates as integer tenths of degrees with hemisphere suffix.
    e.g., 123N = 12.3°N, 1234E = 123.4°E
    """
    val = val.strip()
    if not val:
        return 0.0

    # Check for hemisphere suffix
    hemisphere = ""
    if val[-1] in hemispheres:
        hemisphere = val[-1]
        val = val[:-1]

    try:
        numeric = float(val) / 10.0
    except ValueError:
        return 0.0

    if hemisphere in ("S", "W"):
        numeric = -numeric

    return numeric


def _safe_float(val: str) -> float:
    try:
        v = val.strip()
        if not v:
            return 0.0
        return float(v)
    except (ValueError, TypeError):
        return 0.0


def _safe_int(val: str) -> int:
    try:
        v = val.strip()
        if not v:
            return 0
        return int(v)
    except (ValueError, TypeError):
        return 0


def _default_http_get(url: str) -> str:
    """Default HTTP getter using urllib."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")
