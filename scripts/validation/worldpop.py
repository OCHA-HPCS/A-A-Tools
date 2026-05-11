"""WorldPop 100m constrained population raster manager.

Downloads per-country WorldPop constrained 100m population rasters,
caches locally, and provides zonal statistics via rasterio.

This is the standalone validation version. Once validated, the approach
merges into scripts/initial_impact/population.py.
"""

from __future__ import annotations

import hashlib
import logging
import urllib.request
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# WorldPop R2025A constrained 100m URL (best resolution, preferred)
WORLDPOP_R2025A_100M_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/"
    "{year}/{ISO3}/v1/100m/constrained/{iso3}_pop_{year}_CN_100m_R2025A_v1.tif"
)

# WorldPop R2025A constrained 1km URL (matching EPIC's working pattern)
WORLDPOP_R2025A_1KM_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/"
    "{year}/{ISO3}/v1/1km_ua/constrained/{iso3}_pop_{year}_CN_1km_R2025A_UA_v1.tif"
)

# WorldPop older 100m constrained pattern (may 404 for some countries)
WORLDPOP_CONSTRAINED_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/"
    "{year}/maxar_v1/{ISO3}/{iso3}_ppp_{year}_constrained.tif"
)

# Fallback unconstrained
WORLDPOP_UNCONSTRAINED_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020/"
    "{year}/{ISO3}/{iso3}_ppp_{year}.tif"
)

DEFAULT_YEAR = 2025


def build_url(iso3: str, year: int = DEFAULT_YEAR, constrained: bool = True, tier: str = "r2025a_100m") -> str:
    """Build WorldPop download URL.

    Tiers (tried in order by download_raster):
        'r2025a_100m' — R2025A 100m constrained (best for small islands)
        'r2025a'      — R2025A 1km constrained (EPIC-verified)
        'constrained' — older 100m constrained
        'unconstrained' — fallback
    """
    if tier == "r2025a_100m":
        return WORLDPOP_R2025A_100M_URL.format(ISO3=iso3.upper(), iso3=iso3.lower(), year=year)
    if tier == "r2025a":
        return WORLDPOP_R2025A_1KM_URL.format(ISO3=iso3.upper(), iso3=iso3.lower(), year=year)
    template = WORLDPOP_CONSTRAINED_URL if constrained else WORLDPOP_UNCONSTRAINED_URL
    return template.format(ISO3=iso3.upper(), iso3=iso3.lower(), year=year)


def download_raster(
    iso3: str,
    cache_dir: Path,
    year: int = DEFAULT_YEAR,
    http_getter=None,
) -> Path | None:
    """Download WorldPop 100m constrained raster for a country.

    Downloads to cache_dir/{iso3}_ppp_{year}_constrained.tif.
    Skips if file already exists.

    Args:
        iso3: ISO3 country code.
        cache_dir: Local cache directory.
        year: Data year.
        http_getter: Optional HTTP getter (url -> bytes) for testing.

    Returns:
        Path to raster file, or None on failure.
    """
    getter = http_getter or _default_download
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Small island developing states benefit from 100m resolution because
    # 1km pixels miss tiny atolls.  For large countries, 1km is preferred
    # (100m rasters are >100MB and slow to process).
    _SIDS_PREFER_100M = {
        "FSM", "MHL", "PLW", "KIR", "TUV", "NRU", "TON", "WSM",
        "MNP", "GUM", "SLB", "VUT", "FJI",
    }
    use_100m = iso3.upper() in _SIDS_PREFER_100M

    if use_100m:
        # Tier 0: R2025A 100m constrained (best resolution for small islands)
        filename_100m = f"{iso3.lower()}_pop_{year}_CN_100m_R2025A.tif"
        dest_100m = cache_dir / filename_100m
        if dest_100m.exists():
            logger.info("WorldPop raster cached: %s", dest_100m)
            return dest_100m

        url_100m = build_url(iso3, year, tier="r2025a_100m")
        try:
            data = getter(url_100m)
            dest_100m.write_bytes(data)
            logger.info("Downloaded WorldPop R2025A 100m %s -> %s (%d bytes)",
                         iso3, dest_100m, len(data))
            return dest_100m
        except Exception as e:
            logger.warning("R2025A 100m download failed for %s: %s", iso3, e)

    # Tier 1: R2025A 1km constrained (EPIC-verified, most reliable)
    filename_r2025 = f"{iso3.lower()}_pop_{year}_CN_1km_R2025A.tif"
    dest_r2025 = cache_dir / filename_r2025
    if dest_r2025.exists():
        logger.info("WorldPop raster cached: %s", dest_r2025)
        return dest_r2025

    url_r2025 = build_url(iso3, year, tier="r2025a")
    try:
        data = getter(url_r2025)
        dest_r2025.write_bytes(data)
        logger.info("Downloaded WorldPop R2025A %s -> %s (%d bytes)",
                     iso3, dest_r2025, len(data))
        return dest_r2025
    except Exception as e:
        logger.warning("R2025A download failed for %s: %s", iso3, e)

    # Tier 2: 100m constrained (older pattern)
    filename = f"{iso3.lower()}_ppp_{year}_constrained.tif"
    dest = cache_dir / filename

    if dest.exists():
        logger.info("WorldPop raster cached: %s", dest)
        return dest

    url = build_url(iso3, year, constrained=True, tier="constrained")
    try:
        data = getter(url)
        dest.write_bytes(data)
        logger.info("Downloaded WorldPop constrained %s -> %s (%d bytes)",
                     iso3, dest, len(data))
        return dest
    except Exception as e:
        logger.warning("Constrained download failed for %s: %s", iso3, e)

    # Fallback to unconstrained
    url_unc = build_url(iso3, year, constrained=False, tier="unconstrained")
    filename_unc = f"{iso3.lower()}_ppp_{year}_unconstrained.tif"
    dest_unc = cache_dir / filename_unc
    try:
        data = getter(url_unc)
        dest_unc.write_bytes(data)
        logger.info("Downloaded WorldPop unconstrained %s -> %s (%d bytes)",
                     iso3, dest_unc, len(data))
        return dest_unc
    except Exception as e:
        logger.error("All WorldPop downloads failed for %s: %s", iso3, e)
        return None


def _default_download(url: str) -> bytes:
    """Download a file and return bytes."""
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


class PopulationRaster:
    """Reads WorldPop GeoTIFF and provides zonal statistics."""

    def __init__(self, path: Path, year: int = DEFAULT_YEAR):
        import rasterio
        from shapely.geometry import box as shapely_box
        self._ds = rasterio.open(str(path))
        self._nodata = self._ds.nodata
        self.source_path = str(path)
        self.year = year
        self.bounds = self._ds.bounds
        self.resolution = self._ds.res
        # Precompute raster footprint for clipping (EPIC approach)
        b = self._ds.bounds
        self._footprint = shapely_box(b.left, b.bottom, b.right, b.top)

    def zonal_sum(self, geometry: Any) -> float:
        """Sum population values within a shapely geometry.

        Clips geometry to raster footprint first (EPIC approach) to avoid
        'Input shapes do not overlap raster' errors when wind radii
        extend far beyond the country's land area.
        """
        from rasterio.mask import mask as rasterio_mask
        import numpy as np

        # Clip to raster footprint — skip if no overlap
        clipped = geometry.intersection(self._footprint)
        if clipped.is_empty:
            return 0.0

        try:
            out_image, _ = rasterio_mask(
                self._ds, [clipped], crop=True, filled=True, all_touched=True
            )
            data = out_image[0]
            if self._nodata is not None:
                valid = (data != self._nodata) & (data > 0)
            else:
                valid = data > 0
            return float(np.sum(data[valid]))
        except Exception as e:
            logger.warning("Zonal sum failed: %s", e)
            return 0.0

    def sample_point(self, lon: float, lat: float) -> float:
        """Get population value at a single point."""
        try:
            vals = list(self._ds.sample([(lon, lat)]))
            if vals and vals[0][0] is not None:
                v = float(vals[0][0])
                return v if v > 0 else 0.0
        except Exception:
            pass
        return 0.0

    def close(self):
        if self._ds:
            self._ds.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class MockPopulationRaster:
    """Mock raster for testing (area × density)."""

    def __init__(self, density: float = 500.0, year: int = 2020):
        self.density = density
        self.year = year
        self.source_path = "mock_worldpop_100m"
        self.bounds = None
        self.resolution = (0.000833, 0.000833)  # ~100m

    def zonal_sum(self, geometry: Any) -> float:
        if geometry is None or geometry.is_empty:
            return 0.0
        return geometry.area * self.density

    def sample_point(self, lon: float, lat: float) -> float:
        return self.density * 0.0001

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass
