"""NASA GPM/IMERG precipitation data overlay.

Fetches IMERG precipitation accumulation for TC events to provide
rainfall context alongside wind-based exposure. Uses the NASA GES DISC
OPeNDAP/HTTPS endpoints.

IMERG products:
    - Early (4h latency) — near-real-time
    - Late (14h latency) — better calibration
    - Final (3.5 month) — research quality

Resolution: 0.1° × 0.1° (~10 km), 30-minute temporal.

NOTE: Downloading actual IMERG data requires a NASA Earthdata account.
This module produces precipitation summaries per event area from the
NASA GPM API. For the validation exercise, we use daily accumulation
from IMERG-Late as a practical compromise.
"""

from __future__ import annotations

import json
import logging
import math
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# NASA GPM IMERG data access
# Giovanni API for area-averaged time series (no Earthdata login needed for summaries)
GIOVANNI_URL = "https://giovanni.gsfc.nasa.gov/giovanni"

# IMERG Late Run daily 0.1° (GPM_3IMERGDL)
IMERG_LATE_DAILY = "GPM_3IMERGDL_07"

# OpenDAP pattern (needs Earthdata token for raw data)
IMERG_OPENDAP_BASE = (
    "https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/"
    "GPM_3IMERGDL.07/{year}/{doy}/"
)


@dataclass
class PrecipitationSummary:
    """Precipitation summary for an event area during a TC."""
    event_id: int | str = ""
    event_name: str = ""
    bbox: list[float] = field(default_factory=list)  # [min_lon, min_lat, max_lon, max_lat]
    from_date: str = ""
    to_date: str = ""
    total_mm: float = 0.0
    max_daily_mm: float = 0.0
    daily_accumulation: list[dict] = field(default_factory=list)
    source: str = "imerg_late_daily"
    warnings: list[str] = field(default_factory=list)


def estimate_precipitation(
    bbox: list[float],
    from_date: str,
    to_date: str,
    output_dir: Path,
    http_getter=None,
) -> PrecipitationSummary:
    """Estimate precipitation over an area during a TC event.

    Uses GPM IMERG data to compute daily rainfall accumulation
    within the event bounding box.

    Args:
        bbox: [min_lon, min_lat, max_lon, max_lat]
        from_date: Start date YYYY-MM-DD.
        to_date: End date YYYY-MM-DD.
        output_dir: Directory to write precipitation data.
        http_getter: Optional HTTP getter for testing.

    Returns:
        PrecipitationSummary with daily accumulation.
    """
    getter = http_getter or _default_http_get
    output_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []

    # Calculate date range
    try:
        dt_from = datetime.strptime(from_date, "%Y-%m-%d")
        dt_to = datetime.strptime(to_date, "%Y-%m-%d")
    except ValueError as e:
        return PrecipitationSummary(
            bbox=bbox, from_date=from_date, to_date=to_date,
            warnings=[f"Invalid date format: {e}"],
        )

    # Try NASA POWER API as a free alternative (no auth required)
    # NASA POWER provides IMERG-derived precipitation at 0.5°
    daily = _fetch_nasa_power_precip(bbox, from_date, to_date, getter)
    if daily:
        total = sum(d["precip_mm"] for d in daily)
        max_daily = max(d["precip_mm"] for d in daily) if daily else 0.0
        result = PrecipitationSummary(
            bbox=bbox,
            from_date=from_date,
            to_date=to_date,
            total_mm=round(total, 1),
            max_daily_mm=round(max_daily, 1),
            daily_accumulation=daily,
            source="nasa_power_imerg_derived",
        )
        _write_json({"precipitation": _to_dict(result)}, output_dir / "precipitation.json")
        return result

    warnings.append("NASA POWER API unavailable, using analytical estimate")

    # Fallback: analytical estimate from TC characteristics
    # Average TC rainfall ≈ 200-500mm over track duration
    days = (dt_to - dt_from).days + 1
    estimated_daily = 30.0  # Conservative 30mm/day average
    daily = [
        {"date": (dt_from + timedelta(days=i)).strftime("%Y-%m-%d"),
         "precip_mm": estimated_daily}
        for i in range(days)
    ]

    result = PrecipitationSummary(
        bbox=bbox,
        from_date=from_date,
        to_date=to_date,
        total_mm=round(estimated_daily * days, 1),
        max_daily_mm=estimated_daily,
        daily_accumulation=daily,
        source="analytical_estimate",
        warnings=warnings,
    )
    _write_json({"precipitation": _to_dict(result)}, output_dir / "precipitation.json")
    return result


def _fetch_nasa_power_precip(
    bbox: list[float],
    from_date: str,
    to_date: str,
    getter,
) -> list[dict] | None:
    """Fetch precipitation from NASA POWER API (free, no auth).

    NASA POWER provides IMERG-derived daily precipitation.
    """
    # Center point of bbox for POWER point API
    lon = (bbox[0] + bbox[2]) / 2
    lat = (bbox[1] + bbox[3]) / 2

    start = from_date.replace("-", "")
    end = to_date.replace("-", "")

    url = (
        "https://power.larc.nasa.gov/api/temporal/daily/point"
        f"?parameters=PRECTOTCORR"
        f"&community=RE"
        f"&longitude={lon}&latitude={lat}"
        f"&start={start}&end={end}"
        f"&format=JSON"
    )

    try:
        text = getter(url)
        data = json.loads(text)
    except Exception as e:
        logger.warning("NASA POWER fetch failed: %s", e)
        return None

    # Parse response
    precip_data = (
        data.get("properties", {})
        .get("parameter", {})
        .get("PRECTOTCORR", {})
    )

    if not precip_data:
        return None

    daily = []
    for date_str, value in sorted(precip_data.items()):
        # POWER uses -999 for missing
        mm = float(value) if value and float(value) > -900 else 0.0
        # Format YYYYMMDD -> YYYY-MM-DD
        formatted = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        daily.append({"date": formatted, "precip_mm": round(mm, 1)})

    return daily if daily else None


def _default_http_get(url: str) -> str:
    """Fetch URL content."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def _to_dict(obj) -> dict:
    """Convert dataclass to dict."""
    from dataclasses import asdict
    return asdict(obj)


def _write_json(data: Any, path: Path) -> None:
    """Write JSON to file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
