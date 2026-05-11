"""WorldPop population raster baseline adapter.

Downloads WorldPop population count rasters for selected countries
and registers them in the baseline index.

Resolution selection:
    - 100m R2025A constrained for SIDS (small island developing states)
    - 1km R2025A constrained for all other countries
    - CLI override via --worldpop-resolution flag

Roadmap IDs: II-07.01, II-07.04
"""

from __future__ import annotations

import hashlib
import logging
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..paths import baseline_dir, ensure_baseline, worldpop_raw_dir
from ..schemas import _write_json
from .registry import register_dataset

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# URL templates — R2025A (2025+) and legacy (2020)
# --------------------------------------------------------------------------

# R2025A constrained 100m (best for small islands)
WORLDPOP_R2025A_100M_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/"
    "{year}/{ISO3_upper}/v1/100m/constrained/"
    "{iso3_lower}_pop_{year}_CN_100m_R2025A_v1.tif"
)

# R2025A constrained 1km (good for large countries)
WORLDPOP_R2025A_1KM_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/"
    "{year}/{ISO3_upper}/v1/1km_ua/constrained/"
    "{iso3_lower}_pop_{year}_CN_1km_R2025A_UA_v1.tif"
)

# Legacy constrained 100m (pre-2025 data)
WORLDPOP_URL_TEMPLATE = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/"
    "{year}/maxar_v1/{ISO3_upper}/{iso3_lower}_ppp_{year}_constrained.tif"
)

# Unconstrained (fallback)
WORLDPOP_UNCONSTRAINED_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020/"
    "{year}/{ISO3_upper}/{iso3_lower}_ppp_{year}.tif"
)

DEFAULT_YEAR = 2025

# Small island developing states — prefer 100m resolution because
# 1km pixels miss tiny atolls that contain significant population.
SIDS_PREFER_100M = frozenset({
    "FSM", "MHL", "PLW", "KIR", "TUV", "NRU", "TON", "WSM",
    "MNP", "GUM", "SLB", "VUT", "FJI",
})


def build_worldpop_url(
    iso3: str,
    year: int = DEFAULT_YEAR,
    constrained: bool = True,
    resolution: str = "auto",
) -> str:
    """Build the WorldPop download URL for a country.

    Args:
        iso3: ISO3 country code.
        year: Population data year.
        constrained: Use constrained (True) or unconstrained (False) dataset.
        resolution: "100m", "1km", or "auto" (SIDS=100m, others=1km).
    """
    effective_res = _resolve_resolution(iso3, resolution)

    if not constrained:
        return WORLDPOP_UNCONSTRAINED_URL.format(
            ISO3_upper=iso3.upper(), iso3_lower=iso3.lower(), year=year,
        )

    if year >= 2025:
        template = WORLDPOP_R2025A_100M_URL if effective_res == "100m" else WORLDPOP_R2025A_1KM_URL
    else:
        template = WORLDPOP_URL_TEMPLATE

    return template.format(
        ISO3_upper=iso3.upper(), iso3_lower=iso3.lower(), year=year,
    )


def _resolve_resolution(iso3: str, resolution: str) -> str:
    """Resolve 'auto' resolution to a concrete value."""
    if resolution in ("100m", "1km"):
        return resolution
    return "100m" if iso3.upper() in SIDS_PREFER_100M else "1km"


def download_worldpop(
    iso3: str,
    year: int = DEFAULT_YEAR,
    constrained: bool = True,
    resolution: str = "auto",
    http_getter=None,
) -> Path | None:
    """Download WorldPop population raster for a country.

    Supports R2025A with smart resolution selection:
    - SIDS countries default to 100m (atolls visible)
    - Large countries default to 1km (efficient)
    - Override with resolution="100m" or "1km"

    Falls back through: R2025A constrained → legacy constrained → unconstrained.

    Args:
        iso3: ISO3 country code.
        year: Population data year.
        constrained: Use constrained dataset if True.
        resolution: "100m", "1km", or "auto".
        http_getter: Optional HTTP getter (url -> bytes) for testing.

    Returns:
        Path to the downloaded raster, or None on failure.
    """
    getter = http_getter or _default_download
    ensure_baseline(iso3)
    raw_dir = worldpop_raw_dir(iso3)
    raw_dir.mkdir(parents=True, exist_ok=True)

    effective_res = _resolve_resolution(iso3, resolution)
    kind = "constrained" if constrained else "unconstrained"
    filename = f"{iso3.lower()}_ppp_{year}_{kind}_{effective_res}.tif"
    dest_path = raw_dir / filename

    if dest_path.exists():
        logger.info("WorldPop raster already exists: %s", dest_path)
        _register_worldpop(iso3, year, constrained, dest_path, resolution=effective_res)
        return dest_path

    url = build_worldpop_url(iso3, year, constrained, resolution=resolution)
    try:
        data = getter(url)
        dest_path.write_bytes(data)
        checksum = hashlib.sha256(data).hexdigest()

        _register_worldpop(
            iso3, year, constrained, dest_path,
            source_url=url, checksum=checksum, resolution=effective_res,
        )

        logger.info("Downloaded WorldPop %s %d %s -> %s", iso3, year, effective_res, dest_path)
        return dest_path

    except Exception as e:
        logger.warning("WorldPop download failed for %s (%s, %s): %s", iso3, effective_res, kind, e)

        # Fallback chain: 100m → 1km → unconstrained
        if effective_res == "100m" and constrained:
            logger.info("Falling back to 1km for %s", iso3)
            return download_worldpop(iso3, year, constrained=True, resolution="1km", http_getter=http_getter)
        if constrained:
            logger.info("Falling back to unconstrained for %s", iso3)
            return download_worldpop(iso3, year, constrained=False, resolution=resolution, http_getter=http_getter)

        register_dataset(
            iso3=iso3,
            dataset_id=f"worldpop-{iso3.lower()}-{year}",
            dataset_type="worldpop",
            status="failed",
            source_url=url,
            notes=f"Download failed: {e}",
        )
        return None


def get_worldpop_metadata(iso3: str, year: int = DEFAULT_YEAR, resolution: str = "auto") -> dict:
    """Build metadata record for a WorldPop dataset.

    Returns dict with standard fields for baseline index tracking.
    """
    effective_res = _resolve_resolution(iso3, resolution)
    return {
        "iso3": iso3.upper(),
        "year": year,
        "resolution": effective_res,
        "source": "WorldPop",
        "dataset_type": "population_count",
        "nodata_value": -99999,
        "crs": "EPSG:4326",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


def _register_worldpop(
    iso3: str,
    year: int,
    constrained: bool,
    local_path: Path,
    source_url: str | None = None,
    checksum: str | None = None,
    resolution: str = "100m",
) -> None:
    """Register WorldPop raster in baseline index."""
    kind = "constrained" if constrained else "unconstrained"
    register_dataset(
        iso3=iso3,
        dataset_id=f"worldpop-{iso3.lower()}-{year}",
        dataset_type="worldpop",
        status="available",
        source_url=source_url or build_worldpop_url(iso3, year, constrained),
        local_path=str(local_path),
        checksum=checksum,
        notes=f"WorldPop {kind} {year}, {resolution} resolution",
    )


def _default_download(url: str) -> bytes:
    """Default HTTP download returning bytes."""
    req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read()
