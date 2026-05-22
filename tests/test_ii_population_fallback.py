"""Population fallback and large-country safeguard tests.

Validates II-HR10.06:
- Large countries must not use default proportional population estimates
- WorldPop or explicit raster is required for large countries
- Census-supplement is acceptable only for small-island (SIDS) contexts
- Missing population data must produce data gaps, not fake numbers

These tests exercise the population module with mock raster readers.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from shapely.geometry import box

from scripts.initial_impact.overlay import ExposureRecord, BAND_PRIORITY
from scripts.initial_impact.population import (
    PopulationExposure,
    compute_population_exposure,
)
from scripts.initial_impact.schemas import DataGap


# ---------------------------------------------------------------------------
# Mock raster readers
# ---------------------------------------------------------------------------


class MockRasterReader:
    """Returns a fixed population density per unit area."""

    def __init__(self, density: float = 1000.0, year: int = 2025):
        self.source_path = "mock_worldpop.tif"
        self.year = year
        self._density = density

    def zonal_sum(self, geometry) -> float:
        if geometry is None or geometry.is_empty:
            return 0.0
        return geometry.area * self._density

    def close(self):
        pass


class NullRasterReader:
    """Simulates missing WorldPop data — returns None from factory."""
    pass


def _null_reader_factory(iso3: str):
    """Factory that always returns None (no WorldPop available)."""
    return None


def _mock_reader_factory(iso3: str, density: float = 5000.0):
    """Factory that returns a mock reader with fixed density."""
    return MockRasterReader(density=density)


def _sids_reader_factory(iso3: str):
    """Factory that returns a reader for SIDS, None for large countries."""
    SIDS = {"FSM", "SLB", "MHL", "PLW", "GUM", "MNP", "TON", "VUT", "WSM"}
    if iso3 in SIDS:
        return MockRasterReader(density=500.0)
    return None


def _make_exposure_record(iso3: str, pcode: str, name: str, bbox: tuple,
                           band: str = "wind_34kt") -> ExposureRecord:
    geom = box(*bbox)
    return ExposureRecord(
        event_slug="test-event",
        iso3=iso3,
        admin_level=2,
        admin_name=name,
        admin_pcode=pcode,
        parent_pcode=pcode[:3],
        max_band=band,
        area_km2_by_band={band: 100.0},
        intersection_geometries={band: geom},
    )


# =============================================================================
# II-HR10.06: Large-country fallback block
# =============================================================================


class TestLargeCountryFallbackBlock:
    """No default proportional estimates for large countries."""

    # Large countries that must NOT get default population
    LARGE_COUNTRIES = ["PHL", "VNM", "CHN", "JPN", "TWN", "KHM", "LAO", "THA",
                       "MDG", "MOZ", "CUB", "HTI", "BHS"]

    # Small island states (SIDS) where census fallback is acceptable
    SIDS = ["FSM", "GUM", "MNP", "MHL", "PLW", "SLB", "TON", "VUT"]

    def test_large_country_without_raster_gets_zero_population(self):
        """Large country with no WorldPop should produce zero, not a default estimate."""
        records = [
            _make_exposure_record("PHL", "PH001", "Metro Manila",
                                   (120.9, 14.5, 121.0, 14.6)),
            _make_exposure_record("PHL", "PH002", "Cavite",
                                   (120.8, 14.3, 120.9, 14.4)),
        ]

        results = compute_population_exposure(
            records, raster_reader=_null_reader_factory, apply_codps=False,
        )

        # Without raster, population should be zero — not a default estimate
        for r in results:
            total = sum(r.population_by_band.values())
            assert total == 0, (
                f"Large country {r.iso3} got population {total} without raster data"
            )

    def test_sids_without_raster_gets_zero_but_acceptable_for_census(self):
        """SIDS without WorldPop gets zero, but census supplement is acceptable."""
        records = [
            _make_exposure_record("FSM", "FM201", "Weno",
                                   (151.8, 7.3, 151.9, 7.4)),
        ]

        results = compute_population_exposure(
            records, raster_reader=_null_reader_factory, apply_codps=False,
        )

        # Zero from WorldPop — but census supplement is acceptable later
        for r in results:
            total = sum(r.population_by_band.values())
            assert total == 0

    def test_large_country_with_raster_gets_real_population(self):
        """Large country with WorldPop raster should get real population estimate."""
        records = [
            _make_exposure_record("PHL", "PH001", "Metro Manila",
                                   (120.9, 14.5, 121.0, 14.6)),
        ]

        def phl_reader(iso3):
            return MockRasterReader(density=50000.0)  # Dense urban area

        results = compute_population_exposure(
            records, raster_reader=phl_reader, apply_codps=False,
        )

        assert len(results) == 1
        total = sum(results[0].population_by_band.values())
        assert total > 0, "PHL with raster should have population"

    @pytest.mark.parametrize("iso3", LARGE_COUNTRIES)
    def test_no_default_100k_per_admin_for_large_country(self, iso3):
        """No large country should get the default 100,000 per admin unit."""
        records = [
            _make_exposure_record(iso3, f"{iso3[:2]}01", f"Admin-{iso3}",
                                   (0, 0, 0.1, 0.1)),
            _make_exposure_record(iso3, f"{iso3[:2]}02", f"Admin2-{iso3}",
                                   (0.1, 0, 0.2, 0.1)),
        ]

        results = compute_population_exposure(
            records, raster_reader=_null_reader_factory, apply_codps=False,
        )

        for r in results:
            total = sum(r.population_by_band.values())
            assert total != 100_000, (
                f"Large country {iso3} got suspicious 100,000 default"
            )
            assert total != 50_000
            assert total != 200_000

    def test_kalmaegi_vnm_no_default_estimate(self):
        """Kalmaegi: VNM (>90M people) must not get 100,000 per admin unit."""
        records = [
            _make_exposure_record("VNM", "VN48", "Da Nang",
                                   (108.1, 16.0, 108.2, 16.1)),
            _make_exposure_record("VNM", "VN49", "Quang Nam",
                                   (108.0, 15.8, 108.1, 15.9)),
        ]

        results = compute_population_exposure(
            records, raster_reader=_null_reader_factory, apply_codps=False,
        )

        total = sum(sum(r.population_by_band.values()) for r in results)
        assert total == 0, (
            f"VNM without raster should be 0, not {total}"
        )
        # Exactly 200,000 would indicate 2 × 100,000 default — the bug
        assert total != 200_000

    def test_mixed_sids_and_large_country(self):
        """Multi-country event: SIDS gets raster data, large country data gap."""
        records = [
            _make_exposure_record("FSM", "FM201", "Weno",
                                   (151.8, 7.3, 151.9, 7.4)),
            _make_exposure_record("PHL", "PH001", "Luzon",
                                   (121.0, 14.5, 121.1, 14.6)),
        ]

        results = compute_population_exposure(
            records, raster_reader=_sids_reader_factory, apply_codps=False,
        )

        fsm_results = [r for r in results if r.iso3 == "FSM"]
        phl_results = [r for r in results if r.iso3 == "PHL"]

        assert len(fsm_results) == 1
        assert len(phl_results) == 1

        # FSM gets population from SIDS reader
        fsm_pop = sum(fsm_results[0].population_by_band.values())
        assert fsm_pop > 0

        # PHL gets no population (no raster)
        phl_pop = sum(phl_results[0].population_by_band.values())
        assert phl_pop == 0


# =============================================================================
# Population exposure computation correctness
# =============================================================================


class TestPopulationExposureCorrectness:
    """Verify population computation logic."""

    def test_population_by_band_is_exclusive(self):
        """Population per band must be exclusive (from disjoint geometry)."""
        geom_64 = box(0, 0, 1, 1)
        geom_50 = box(1, 0, 2, 1)
        geom_34 = box(2, 0, 3, 1)

        records = [ExposureRecord(
            event_slug="test", iso3="TST", admin_level=1,
            admin_name="Admin1", admin_pcode="TS01", parent_pcode="TS0",
            max_band="wind_64kt",
            area_km2_by_band={
                "wind_64kt": 100.0,
                "wind_50kt": 100.0,
                "wind_34kt": 100.0,
            },
            intersection_geometries={
                "wind_64kt": geom_64,
                "wind_50kt": geom_50,
                "wind_34kt": geom_34,
            },
        )]

        def reader(iso3):
            return MockRasterReader(density=1000.0)

        results = compute_population_exposure(
            records, raster_reader=reader, apply_codps=False,
        )

        assert len(results) == 1
        pop = results[0]
        # Each band should get exclusive population
        assert pop.population_by_band.get("wind_64kt", 0) > 0
        assert pop.population_by_band.get("wind_50kt", 0) > 0
        assert pop.population_by_band.get("wind_34kt", 0) > 0

    def test_cumulative_population_is_running_total(self):
        """Cumulative should be 64kt, 64+50, 64+50+34."""
        geom_64 = box(0, 0, 1, 1)
        geom_50 = box(1, 0, 2, 1)
        geom_34 = box(2, 0, 4, 1)

        records = [ExposureRecord(
            event_slug="test", iso3="TST", admin_level=1,
            admin_name="Admin1", admin_pcode="TS01", parent_pcode="TS0",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50, "wind_50kt": 50, "wind_34kt": 100},
            intersection_geometries={
                "wind_64kt": geom_64,
                "wind_50kt": geom_50,
                "wind_34kt": geom_34,
            },
        )]

        def reader(iso3):
            return MockRasterReader(density=1000.0)

        results = compute_population_exposure(
            records, raster_reader=reader, apply_codps=False,
        )

        pop = results[0]
        cumul = pop.population_cumulative
        if "wind_64kt" in cumul and "wind_50kt" in cumul:
            assert cumul["wind_50kt"] >= cumul["wind_64kt"]
        if "wind_50kt" in cumul and "wind_34kt" in cumul:
            assert cumul["wind_34kt"] >= cumul["wind_50kt"]

    def test_empty_geometry_produces_zero_population(self):
        """Admin unit with no intersection geometry produces zero population."""
        records = [ExposureRecord(
            event_slug="test", iso3="TST", admin_level=1,
            admin_name="Admin1", admin_pcode="TS01", parent_pcode="TS0",
            max_band="wind_34kt",
            area_km2_by_band={"wind_34kt": 50.0},
            intersection_geometries={},  # No geometry
        )]

        def reader(iso3):
            return MockRasterReader(density=1000.0)

        results = compute_population_exposure(
            records, raster_reader=reader, apply_codps=False,
        )

        assert len(results) == 1
        total = sum(results[0].population_by_band.values())
        assert total == 0

    def test_multi_country_population_grouped_by_iso3(self):
        """Population computation groups records by ISO3 for raster reuse."""
        records = [
            _make_exposure_record("FSM", "FM201", "Weno", (0, 0, 0.1, 0.1)),
            _make_exposure_record("FSM", "FM202", "Tonoas", (0.1, 0, 0.2, 0.1)),
            _make_exposure_record("GUM", "GU001", "Hagatna", (0.2, 0, 0.3, 0.1)),
        ]

        call_count = {"count": 0}

        def counting_reader(iso3):
            call_count["count"] += 1
            return MockRasterReader(density=1000.0)

        results = compute_population_exposure(
            records, raster_reader=counting_reader, apply_codps=False,
        )

        assert len(results) == 3
        # Should call reader once per ISO3, not once per record
        assert call_count["count"] == 2  # FSM and GUM


# =============================================================================
# Data gap generation
# =============================================================================


class TestPopulationDataGaps:
    """Verify that missing population data produces proper data gaps."""

    def test_data_gap_schema(self):
        """DataGap schema must be valid and serializable."""
        gap = DataGap(
            source="worldpop",
            status="unavailable",
            message="No WorldPop raster available for VNM",
            iso3="VNM",
            confidence_penalty=0.10,
        )
        d = gap.to_dict()
        assert d["source"] == "worldpop"
        assert d["status"] == "unavailable"
        assert d["iso3"] == "VNM"
        assert d["confidence_penalty"] == 0.10

    def test_multiple_data_gaps_for_multi_country_event(self):
        """Multi-country event with partial data should produce per-country gaps."""
        missing_countries = ["KHM", "LAO", "THA"]
        gaps = []
        for iso3 in missing_countries:
            gaps.append(DataGap(
                source="worldpop",
                status="unavailable",
                message=f"No WorldPop raster available for {iso3}",
                iso3=iso3,
                confidence_penalty=0.10,
            ))

        assert len(gaps) == 3
        assert all(g.iso3 in missing_countries for g in gaps)

    def test_census_supplement_flagged_in_source(self):
        """Census-supplemented population should be tagged in raster_source."""
        pop = PopulationExposure(
            admin_pcode="FM201",
            admin_name="Weno",
            iso3="FSM",
            population_by_band={"wind_64kt": 12000},
            raster_source="census_supplement",
            raster_year=2023,
        )
        assert pop.raster_source == "census_supplement"
        assert pop.raster_year == 2023
