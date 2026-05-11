"""Building exposure estimation via zonal statistics.

Computes building counts exposed per admin unit and hazard band by
intersecting admin/band geometries with WorldPop building count rasters.

Uses the same zonal-stats pipeline as population.py but without
COD-PS dasymetric adjustment (buildings are direct physical counts).

Data source:
    WorldPop building count 100m per country:
    https://data.worldpop.org/GIS/Covariates/Global_2015_2030/{ISO3}/
    buildings/gl/PIB/v1_1/{iso3_lower}_buildings_count_PIB_gl_100m_v1_1.tif

Roadmap ID: II-07.03
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .overlay import ExposureRecord, BAND_PRIORITY
from .paths import baseline_dir

logger = logging.getLogger(__name__)

# URL template for WorldPop building count rasters (100m PIB)
WORLDPOP_BUILDINGS_URL = (
    "https://data.worldpop.org/GIS/Covariates/Global_2015_2030/"
    "{ISO3_upper}/buildings/gl/PIB/v1_1/"
    "{iso3_lower}_buildings_count_PIB_gl_100m_v1_1.tif"
)


@dataclass
class BuildingExposure:
    """Building exposure result for one admin unit."""

    admin_pcode: str
    admin_name: str
    iso3: str
    buildings_by_band: dict[str, int] = field(default_factory=dict)
    buildings_total: int = 0
    raster_source: str = ""


def compute_building_exposure(
    exposure_records: list[ExposureRecord],
    raster_reader=None,
) -> list[BuildingExposure]:
    """Compute building counts in each admin/band intersection.

    Args:
        exposure_records: From overlay_admin_with_bands (have intersection geometries).
        raster_reader: Callable(iso3) -> RasterReader or None.
            If None, uses default file-based raster reader.

    Returns:
        List of BuildingExposure results.
    """
    reader = raster_reader or _default_building_reader

    results: list[BuildingExposure] = []
    # Group records by ISO3 for raster reuse
    by_iso3: dict[str, list[ExposureRecord]] = {}
    for rec in exposure_records:
        by_iso3.setdefault(rec.iso3, []).append(rec)

    for iso3, records in by_iso3.items():
        raster = reader(iso3)
        if raster is None:
            logger.info("No building raster for %s, skipping", iso3)
            for rec in records:
                results.append(BuildingExposure(
                    admin_pcode=rec.admin_pcode,
                    admin_name=rec.admin_name,
                    iso3=rec.iso3,
                ))
            continue

        for rec in records:
            bldg_by_band: dict[str, int] = {}

            for band_id in BAND_PRIORITY:
                geom = rec.intersection_geometries.get(band_id)
                if geom is None or geom.is_empty:
                    continue

                count = raster.zonal_sum(geom)
                if count > 0:
                    bldg_by_band[band_id] = int(round(count))

            total = sum(bldg_by_band.values())

            results.append(BuildingExposure(
                admin_pcode=rec.admin_pcode,
                admin_name=rec.admin_name,
                iso3=rec.iso3,
                buildings_by_band=bldg_by_band,
                buildings_total=total,
                raster_source=raster.source_path,
            ))

        raster.close()

    return results


def build_buildings_url(iso3: str) -> str:
    """Build the WorldPop buildings download URL for a country."""
    return WORLDPOP_BUILDINGS_URL.format(
        ISO3_upper=iso3.upper(),
        iso3_lower=iso3.lower(),
    )


def download_building_raster(
    iso3: str,
    http_getter=None,
) -> Path | None:
    """Download WorldPop building count raster for a country.

    Args:
        iso3: ISO3 country code.
        http_getter: Optional HTTP getter (for testing).

    Returns:
        Path to downloaded file, or None on failure.
    """
    import urllib.request

    url = build_buildings_url(iso3)
    out_dir = _buildings_dir(iso3)
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{iso3.lower()}_buildings_count_PIB_gl_100m_v1_1.tif"
    out_path = out_dir / filename

    if out_path.exists():
        logger.info("Building raster already cached: %s", out_path)
        return out_path

    logger.info("Downloading building raster for %s: %s", iso3, url)
    getter = http_getter or _default_http_get
    try:
        data = getter(url)
        out_path.write_bytes(data)
        logger.info("Downloaded building raster: %s (%d bytes)", out_path, len(data))
        return out_path
    except Exception as e:
        logger.warning("Building raster download failed for %s: %s", iso3, e)
        return None


def _buildings_dir(iso3: str) -> Path:
    """Directory for building rasters."""
    return baseline_dir(iso3) / "buildings"


def _default_building_reader(iso3: str):
    """Load the WorldPop building raster for a country."""
    bldg_dir = _buildings_dir(iso3)
    if not bldg_dir.exists():
        return None

    tif_files = sorted(bldg_dir.glob("*.tif"), reverse=True)
    if not tif_files:
        return None

    try:
        from .population import RasterReader
        return RasterReader(tif_files[0], year=0)
    except Exception as e:
        logger.error("Failed to open building raster %s: %s", tif_files[0], e)
        return None


def _default_http_get(url: str) -> bytes:
    """Default HTTP GET returning bytes."""
    import urllib.request
    req = urllib.request.Request(url, headers={
        "User-Agent": "A-A-Tools/1.0",
    })
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()
