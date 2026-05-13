"""Population exposure estimation via zonal statistics.

Computes population exposed per admin unit and hazard band by
intersecting admin/band geometries with WorldPop population rasters.

Roadmap ID: II-07.02
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .overlay import ExposureRecord, BAND_PRIORITY
from .paths import worldpop_raw_dir

logger = logging.getLogger(__name__)


@dataclass
class PopulationExposure:
    """Population exposure result for one admin unit."""

    admin_pcode: str
    admin_name: str
    iso3: str
    population_by_band: dict[str, int] = field(default_factory=dict)
    population_cumulative: dict[str, int] = field(default_factory=dict)
    raster_source: str = ""
    raster_year: int = 0


def compute_population_exposure(
    exposure_records: list[ExposureRecord],
    raster_reader=None,
    apply_codps: bool = True,
) -> list[PopulationExposure]:
    """Compute population in each admin/band intersection.

    When apply_codps=True (default), performs a two-pass approach:
      Pass 1: Raw WorldPop zonal sums per admin1 boundary → scale factors
      Pass 2: Apply dasymetric adjustment to each band×admin intersection

    Args:
        exposure_records: From overlay_admin_with_bands (have intersection geometries).
        raster_reader: Callable(iso3) -> RasterReader or None.
            If None, uses default file-based raster reader.
        apply_codps: Apply COD-PS dasymetric adjustment. Default True.

    Returns:
        List of PopulationExposure results.
    """
    reader = raster_reader or _default_raster_reader

    # Import COD-PS if adjustment is enabled
    scale_factors_by_iso3: dict[str, dict[str, float]] = {}
    if apply_codps:
        try:
            from .baseline.codps_adjust import compute_scale_factors, get_codps
        except ImportError:
            logger.info("COD-PS module not available, skipping adjustment")
            apply_codps = False

    results: list[PopulationExposure] = []
    # Group records by ISO3 for raster reuse
    by_iso3: dict[str, list[ExposureRecord]] = {}
    for rec in exposure_records:
        by_iso3.setdefault(rec.iso3, []).append(rec)

    for iso3, records in by_iso3.items():
        raster = reader(iso3)
        if raster is None:
            logger.warning("No population raster for %s, skipping", iso3)
            for rec in records:
                results.append(PopulationExposure(
                    admin_pcode=rec.admin_pcode,
                    admin_name=rec.admin_name,
                    iso3=rec.iso3,
                ))
            continue

        # COD-PS Pass 1: Compute raw admin1 totals for scale factors
        factors: dict[str, float] = {}
        if apply_codps and get_codps(iso3) is not None:
            # Collect raw WorldPop totals per admin_name (admin1-level)
            raw_by_admin1: dict[str, float] = {}
            for rec in records:
                total = 0.0
                for band_id in BAND_PRIORITY:
                    geom = rec.intersection_geometries.get(band_id)
                    if geom and not geom.is_empty:
                        total += raster.zonal_sum(geom)
                raw_by_admin1[rec.admin_name] = raw_by_admin1.get(rec.admin_name, 0.0) + total
            factors = compute_scale_factors(iso3, raw_by_admin1)
            if factors:
                logger.info("COD-PS factors for %s: %s", iso3, factors)

        for rec in records:
            pop_by_band: dict[str, int] = {}

            for band_id in BAND_PRIORITY:
                geom = rec.intersection_geometries.get(band_id)
                if geom is None or geom.is_empty:
                    continue

                pop = raster.zonal_sum(geom)

                # Apply COD-PS adjustment if available
                if factors and rec.admin_name in factors:
                    pop = pop * factors[rec.admin_name]

                if pop > 0:
                    pop_by_band[band_id] = int(round(pop))

            # Compute cumulative (64kt = 64kt only, 50kt = 64+50, 34kt = 64+50+34)
            cumulative: dict[str, int] = {}
            running = 0
            for band_id in BAND_PRIORITY:
                running += pop_by_band.get(band_id, 0)
                if running > 0:
                    cumulative[band_id] = running

            results.append(PopulationExposure(
                admin_pcode=rec.admin_pcode,
                admin_name=rec.admin_name,
                iso3=rec.iso3,
                population_by_band=pop_by_band,
                population_cumulative=cumulative,
                raster_source=raster.source_path,
                raster_year=raster.year,
            ))

        raster.close()

    return results


class RasterReader:
    """Reads population values from a GeoTIFF raster using rasterio.

    Clips input geometries to the raster footprint to avoid
    rasterio_mask errors when geometry extends beyond raster bounds.
    Uses all_touched=True to capture pixels on atoll edges.
    """

    def __init__(self, path: Path, year: int = 0):
        import rasterio
        from shapely.geometry import box

        self._ds = rasterio.open(str(path))
        # Validate CRS — the pipeline assumes WGS84 (EPSG:4326)
        if self._ds.crs and self._ds.crs.to_epsg() != 4326:
            logger.warning(
                "Raster CRS is %s, expected EPSG:4326 — area/exposure "
                "calculations may be inaccurate: %s",
                self._ds.crs, path,
            )
        self._transform = self._ds.transform
        self._nodata = self._ds.nodata
        self.source_path = str(path)
        self.year = year
        # Build footprint polygon for clipping input geometries
        b = self._ds.bounds
        self._footprint = box(b.left, b.bottom, b.right, b.top)

    def zonal_sum(self, geometry: Any) -> float:
        """Sum raster values within a shapely geometry.

        Clips geometry to raster footprint, then uses rasterio.mask
        with all_touched=True to include edge pixels.
        """
        from rasterio.mask import mask as rasterio_mask
        import numpy as np

        try:
            clipped = geometry.intersection(self._footprint)
            if clipped.is_empty:
                return 0.0

            out_image, _ = rasterio_mask(
                self._ds, [clipped], crop=True, filled=True, all_touched=True,
            )
            data = out_image[0]  # First (only) band

            # Mask nodata and negative values
            if self._nodata is not None:
                valid = (data != self._nodata) & (data > 0)
            else:
                valid = data > 0

            return float(np.sum(data[valid]))
        except Exception as e:
            logger.warning("Zonal sum failed: %s", e)
            return 0.0

    def close(self):
        """Close the raster dataset."""
        if self._ds:
            self._ds.close()


class MockRasterReader:
    """Mock raster reader for testing without real raster files.

    Uses a fixed population density (people/deg²) approach:
    population = geometry_area_degrees² × density.
    """

    def __init__(self, density: float = 1000.0, source_path: str = "mock", year: int = 2020):
        self.density = density
        self.source_path = source_path
        self.year = year

    def zonal_sum(self, geometry: Any) -> float:
        """Estimate population from geometry area × density."""
        if geometry is None or geometry.is_empty:
            return 0.0
        # Area in square degrees × density per square degree
        return geometry.area * self.density

    def close(self):
        pass


def _default_raster_reader(iso3: str) -> RasterReader | None:
    """Load the WorldPop raster for a country from the baseline directory.

    Prefers the newest file. Extracts year from filename.
    """
    raw_dir = worldpop_raw_dir(iso3)
    if not raw_dir.exists():
        return None

    # Find the most recent raster file
    tif_files = sorted(raw_dir.glob("*.tif"), reverse=True)
    if not tif_files:
        return None

    # Extract year from filename patterns:
    #   {iso3}_ppp_{year}_{kind}.tif  (legacy)
    #   {iso3}_ppp_{year}_{kind}_{res}.tif  (new)
    path = tif_files[0]
    year = 2020
    parts = path.stem.split("_")
    for p in parts:
        if p.isdigit() and len(p) == 4:
            year = int(p)
            break

    try:
        return RasterReader(path, year=year)
    except Exception as e:
        logger.error("Failed to open raster %s: %s", path, e)
        return None


def merge_population_into_exposure(
    exposure_records: list[ExposureRecord],
    pop_results: list[PopulationExposure],
) -> list[dict]:
    """Merge population data into exposure records for CSV output.

    Returns list of dicts with all exposure + population columns.
    """
    # Index population by admin_pcode
    pop_by_pcode = {p.admin_pcode: p for p in pop_results}

    merged = []
    for rec in exposure_records:
        row = {
            "event_slug": rec.event_slug,
            "iso3": rec.iso3,
            "admin_level": rec.admin_level,
            "admin_name": rec.admin_name,
            "admin_pcode": rec.admin_pcode,
            "parent_pcode": rec.parent_pcode,
            "max_band": rec.max_band,
            "area_km2_wind_64kt": rec.area_km2_by_band.get("wind_64kt", 0.0),
            "area_km2_wind_50kt": rec.area_km2_by_band.get("wind_50kt", 0.0),
            "area_km2_wind_34kt": rec.area_km2_by_band.get("wind_34kt", 0.0),
            "area_km2_total": sum(rec.area_km2_by_band.values()),
            "population_wind_64kt_exclusive": 0,
            "population_wind_50kt_exclusive": 0,
            "population_wind_34kt_exclusive": 0,
            "population_wind_64kt_cumulative": 0,
            "population_wind_50kt_cumulative": 0,
            "population_wind_34kt_cumulative": 0,
            "population_source": "",
            "population_year": 0,
            "source_flags": rec.source_flags,
            "confidence": rec.confidence,
        }

        pop = pop_by_pcode.get(rec.admin_pcode)
        if pop:
            row["population_wind_64kt_exclusive"] = pop.population_by_band.get("wind_64kt", 0)
            row["population_wind_50kt_exclusive"] = pop.population_by_band.get("wind_50kt", 0)
            row["population_wind_34kt_exclusive"] = pop.population_by_band.get("wind_34kt", 0)
            row["population_wind_64kt_cumulative"] = pop.population_cumulative.get("wind_64kt", 0)
            row["population_wind_50kt_cumulative"] = pop.population_cumulative.get("wind_50kt", 0)
            row["population_wind_34kt_cumulative"] = pop.population_cumulative.get("wind_34kt", 0)
            row["population_source"] = pop.raster_source
            row["population_year"] = pop.raster_year

        merged.append(row)

    return merged
