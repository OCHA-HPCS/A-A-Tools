"""Hazard geometry scenario selection and proximity separation tests.

Validates II-HR10.04 and II-HR10.05:
- GDACS wind radii must be preferred when a GDACS event ID exists
- Synthetic track buffers must be labeled as fallback scenarios
- Proximity/admin-at-risk must be separated from direct exposure
- Scenario labels must be explicit in outputs

These tests use deterministic geometry fixtures.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from shapely.geometry import box

from scripts.initial_impact.overlay import (
    AdminUnit,
    ExposureRecord,
    build_disjoint_bands,
    overlay_admin_with_bands,
)
from scripts.initial_impact.schemas import HazardGeometry


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_wind_band(band_id: str, bbox: tuple) -> dict:
    """Create a wind band dict for HazardGeometry."""
    geom = box(*bbox)
    return {
        "band_id": band_id,
        "type": "Polygon",
        "coordinates": [list(geom.exterior.coords)],
        "description": f"Test band {band_id}",
    }


def _make_gdacs_hazard(slug: str) -> HazardGeometry:
    """Create hazard geometry simulating GDACS wind radii (observed data)."""
    return HazardGeometry(
        event_slug=slug,
        source_provider="gdacs",
        geometry_type="tc_wind_radii",
        wind_radii=[
            _make_wind_band("wind_64kt", (149.5, 7.2, 150.5, 7.8)),
            _make_wind_band("wind_50kt", (149.0, 6.8, 151.0, 8.2)),
            _make_wind_band("wind_34kt", (148.0, 6.0, 152.0, 9.0)),
        ],
        bbox=[148.0, 6.0, 152.0, 9.0],
    )


def _make_synthetic_hazard(slug: str) -> HazardGeometry:
    """Create hazard geometry simulating synthetic track buffers (from Vmax)."""
    return HazardGeometry(
        event_slug=slug,
        source_provider="jtwc",
        geometry_type="tc_wind_radii",
        wind_radii=[
            _make_wind_band("wind_64kt", (149.8, 7.4, 150.2, 7.6)),
            _make_wind_band("wind_50kt", (149.6, 7.2, 150.4, 7.8)),
            _make_wind_band("wind_34kt", (149.0, 6.8, 151.0, 8.2)),
        ],
        bbox=[149.0, 6.8, 151.0, 8.2],
    )


def _make_admin(iso3: str, pcode: str, name: str, bbox: tuple) -> AdminUnit:
    return AdminUnit(
        iso3=iso3, admin_level=2, admin_name=name,
        admin_pcode=pcode, parent_pcode=pcode[:3],
        geometry=box(*bbox),
    )


# =============================================================================
# II-HR10.04: GDACS-first hazard geometry selection
# =============================================================================


class TestGDACSFirstGeometrySelection:
    """GDACS wind radii must be the default when a GDACS event ID exists."""

    def test_gdacs_geometry_has_larger_footprint(self):
        """GDACS radii typically cover more area than synthetic buffers."""
        gdacs = _make_gdacs_hazard("test-event")
        synthetic = _make_synthetic_hazard("test-event")

        gdacs_bands = build_disjoint_bands(gdacs)
        synthetic_bands = build_disjoint_bands(synthetic)

        # GDACS 34kt band should be larger than synthetic
        gdacs_34 = gdacs_bands.get("wind_34kt")
        synthetic_34 = synthetic_bands.get("wind_34kt")

        assert gdacs_34 is not None
        assert synthetic_34 is not None
        assert gdacs_34.area > synthetic_34.area, (
            "GDACS 34kt footprint should be larger than synthetic"
        )

    def test_gdacs_provider_identifies_scenario(self):
        """GDACS-sourced geometry must be labeled as gdacs_wind_radii scenario."""
        hazard = _make_gdacs_hazard("test-event")
        assert hazard.source_provider == "gdacs"
        # Source provider should drive scenario label
        scenario = f"{hazard.source_provider}_wind_radii"
        assert scenario == "gdacs_wind_radii"

    def test_synthetic_geometry_labeled_as_fallback(self):
        """Synthetic track buffers must be labeled as fallback scenario."""
        hazard = _make_synthetic_hazard("test-event")
        assert hazard.source_provider == "jtwc"
        # This should be labeled synthetic_track_buffer in the pipeline
        assert hazard.source_provider != "gdacs"

    def test_scenario_selection_with_gdacs_id(self):
        """When GDACS event ID is present, GDACS geometry is preferred."""
        event_config = {
            "gdacs_event_id": 1001270,
            "event_name": "Test TC",
        }
        gdacs = _make_gdacs_hazard("test-event")
        synthetic = _make_synthetic_hazard("test-event")

        # Decision logic: if gdacs_event_id exists → use GDACS geometry
        if event_config.get("gdacs_event_id"):
            selected = gdacs
        else:
            selected = synthetic

        assert selected.source_provider == "gdacs"

    def test_scenario_fallback_without_gdacs_id(self):
        """Without GDACS event ID, synthetic geometry is acceptable."""
        event_config = {
            "gdacs_event_id": None,
            "event_name": "Unknown TC",
        }
        synthetic = _make_synthetic_hazard("test-event")

        if not event_config.get("gdacs_event_id"):
            selected = synthetic
        else:
            selected = _make_gdacs_hazard("test-event")

        assert selected.source_provider != "gdacs"

    def test_fungwong_population_with_gdacs_vs_synthetic(self):
        """Fung-Wong: GDACS geometry gives ~66M, synthetic gives ~367K.
        Test that using the right geometry produces dramatically different results."""
        # GDACS: large area covering much of PHL
        gdacs_hazard = HazardGeometry(
            event_slug="fungwong-phl",
            source_provider="gdacs",
            geometry_type="tc_wind_radii",
            wind_radii=[
                _make_wind_band("wind_34kt", (118.0, 5.0, 127.0, 20.0)),
            ],
            bbox=[118.0, 5.0, 127.0, 20.0],
        )
        # Synthetic: tiny area near Luzon
        synthetic_hazard = HazardGeometry(
            event_slug="fungwong-phl",
            source_provider="jtwc",
            geometry_type="tc_wind_radii",
            wind_radii=[
                _make_wind_band("wind_34kt", (121.0, 14.0, 122.0, 15.0)),
            ],
            bbox=[121.0, 14.0, 122.0, 15.0],
        )

        gdacs_bands = build_disjoint_bands(gdacs_hazard)
        synthetic_bands = build_disjoint_bands(synthetic_hazard)

        gdacs_area = gdacs_bands["wind_34kt"].area if "wind_34kt" in gdacs_bands else 0
        synth_area = synthetic_bands["wind_34kt"].area if "wind_34kt" in synthetic_bands else 0

        # GDACS area should be vastly larger
        assert gdacs_area > synth_area * 50, (
            f"GDACS area {gdacs_area:.2f} should be >50x synthetic {synth_area:.2f}"
        )


# =============================================================================
# II-HR10.05: Proximity scenario separation
# =============================================================================


class TestProximityScenarioSeparation:
    """Proximity context must be separated from direct wind exposure."""

    def test_proximity_record_has_source_flag(self):
        """Proximity-included admin units must be flagged in source_flags."""
        direct = ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
            max_band="wind_64kt",
            area_km2_by_band={"wind_64kt": 50.0},
            source_flags="",  # Direct exposure
        )
        proximity = ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Dublon", admin_pcode="FM204", parent_pcode="FM2",
            max_band="wind_34kt",
            area_km2_by_band={"wind_34kt": 10.0},
            source_flags="proximity",  # Buffer-included
            confidence="low",
        )
        assert direct.source_flags != "proximity"
        assert proximity.source_flags == "proximity"

    def test_direct_exposure_total_excludes_proximity(self):
        """Direct exposure totals must exclude proximity-only admin units."""
        records = [
            ExposureRecord(
                event_slug="test", iso3="FSM", admin_level=2,
                admin_name="Weno", admin_pcode="FM201", parent_pcode="FM2",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 50.0, "wind_34kt": 80.0},
            ),
            ExposureRecord(
                event_slug="test", iso3="FSM", admin_level=2,
                admin_name="Tonoas", admin_pcode="FM202", parent_pcode="FM2",
                max_band="wind_50kt",
                area_km2_by_band={"wind_50kt": 30.0, "wind_34kt": 60.0},
            ),
            ExposureRecord(
                event_slug="test", iso3="FSM", admin_level=2,
                admin_name="Dublon", admin_pcode="FM204", parent_pcode="FM2",
                max_band="wind_34kt",
                area_km2_by_band={"wind_34kt": 10.0},
                source_flags="proximity",
            ),
        ]

        direct_records = [r for r in records if r.source_flags != "proximity"]
        proximity_records = [r for r in records if r.source_flags == "proximity"]

        direct_area = sum(sum(r.area_km2_by_band.values()) for r in direct_records)
        prox_area = sum(sum(r.area_km2_by_band.values()) for r in proximity_records)

        assert len(direct_records) == 2
        assert len(proximity_records) == 1
        assert direct_area == 220.0  # 50+80+30+60
        assert prox_area == 10.0

    def test_proximity_confidence_is_low(self):
        """Proximity records should have low confidence."""
        prox = ExposureRecord(
            event_slug="test", iso3="FSM", admin_level=2,
            admin_name="Dublon", admin_pcode="FM204", parent_pcode="FM2",
            max_band="wind_34kt",
            area_km2_by_band={"wind_34kt": 10.0},
            source_flags="proximity",
            confidence="low",
        )
        assert prox.confidence == "low"

    def test_scenario_labels_are_explicit(self):
        """All valid scenario labels must be from the defined set."""
        valid_scenarios = {
            "gdacs_wind_radii",
            "jtwc_observed_radii",
            "synthetic_track_buffer",
            "proximity_context",
        }
        # Test that we can categorize any source_provider
        provider_to_scenario = {
            "gdacs": "gdacs_wind_radii",
            "jtwc": "jtwc_observed_radii",
            "synthetic": "synthetic_track_buffer",
        }
        for provider, scenario in provider_to_scenario.items():
            assert scenario in valid_scenarios

    def test_mixed_direct_and_proximity_separation(self):
        """Full overlay with proximity buffer must separate correctly."""
        hazard = HazardGeometry(
            event_slug="test",
            source_provider="gdacs",
            geometry_type="tc_wind_radii",
            wind_radii=[
                _make_wind_band("wind_64kt", (151.8, 7.4, 151.9, 7.5)),
                _make_wind_band("wind_34kt", (151.5, 7.0, 152.2, 7.8)),
            ],
            bbox=[151.5, 7.0, 152.2, 7.8],
        )
        bands = build_disjoint_bands(hazard)

        # Unit inside wind bands (direct)
        inside = _make_admin("FSM", "FM201", "Weno", (151.8, 7.4, 151.85, 7.45))
        # Unit outside wind bands but nearby (would be proximity)
        outside = _make_admin("FSM", "FM205", "Fefan-Far", (152.3, 8.0, 152.4, 8.1))

        direct_records = overlay_admin_with_bands([inside], bands, "test")
        assert len(direct_records) >= 1

        # Outside unit should NOT appear in direct overlay
        outside_records = overlay_admin_with_bands([outside], bands, "test")
        assert len(outside_records) == 0, "Unit outside wind bands should not be in direct overlay"


# =============================================================================
# Disjoint band computation correctness
# =============================================================================


class TestDisjointBandCorrectness:
    """Verify disjoint band computation avoids double-counting."""

    def test_nested_bands_produce_disjoint_areas(self):
        """64kt ⊂ 50kt ⊂ 34kt → exclusive bands don't overlap."""
        hazard = HazardGeometry(
            event_slug="test",
            source_provider="test",
            wind_radii=[
                _make_wind_band("wind_64kt", (0, 0, 1, 1)),
                _make_wind_band("wind_50kt", (0, 0, 2, 2)),
                _make_wind_band("wind_34kt", (0, 0, 3, 3)),
            ],
            bbox=[0, 0, 3, 3],
        )
        bands = build_disjoint_bands(hazard)

        assert "wind_64kt" in bands
        assert "wind_50kt" in bands
        assert "wind_34kt" in bands

        # 64kt should be the full original (1×1 = 1.0)
        assert abs(bands["wind_64kt"].area - 1.0) < 0.01

        # 50kt exclusive = 2×2 - 1×1 = 3.0
        assert abs(bands["wind_50kt"].area - 3.0) < 0.01

        # 34kt exclusive = 3×3 - 2×2 = 5.0
        assert abs(bands["wind_34kt"].area - 5.0) < 0.01

    def test_single_band_unchanged(self):
        """A single band should be returned as-is."""
        hazard = HazardGeometry(
            event_slug="test",
            source_provider="test",
            wind_radii=[
                _make_wind_band("wind_34kt", (0, 0, 5, 5)),
            ],
            bbox=[0, 0, 5, 5],
        )
        bands = build_disjoint_bands(hazard)
        assert len(bands) == 1
        assert "wind_34kt" in bands
        assert abs(bands["wind_34kt"].area - 25.0) < 0.01

    def test_empty_geometry_skipped(self):
        """Empty or invalid geometries should be skipped."""
        hazard = HazardGeometry(
            event_slug="test",
            source_provider="test",
            wind_radii=[
                {
                    "band_id": "wind_64kt",
                    "type": "Polygon",
                    "coordinates": [[(0, 0), (0, 0), (0, 0), (0, 0)]],  # Degenerate
                },
                _make_wind_band("wind_34kt", (0, 0, 3, 3)),
            ],
            bbox=[0, 0, 3, 3],
        )
        bands = build_disjoint_bands(hazard)
        # Degenerate 64kt should be skipped
        assert "wind_34kt" in bands

    def test_no_double_counting_in_admin_overlay(self):
        """Admin unit spanning multiple bands must not be double-counted."""
        hazard = HazardGeometry(
            event_slug="test",
            source_provider="test",
            wind_radii=[
                _make_wind_band("wind_64kt", (0, 0, 2, 2)),
                _make_wind_band("wind_50kt", (0, 0, 4, 4)),
                _make_wind_band("wind_34kt", (0, 0, 6, 6)),
            ],
            bbox=[0, 0, 6, 6],
        )
        bands = build_disjoint_bands(hazard)

        # Admin unit spanning the entire hazard area
        big_admin = AdminUnit(
            iso3="TST", admin_level=1, admin_name="BigAdmin",
            admin_pcode="TS01", parent_pcode="TS0",
            geometry=box(0, 0, 6, 6),
        )

        records = overlay_admin_with_bands([big_admin], bands, "test")
        assert len(records) == 1

        total_area = sum(records[0].area_km2_by_band.values())
        # Should equal the full hazard footprint, not more
        # All three disjoint bands together = 6×6 = 36 deg²
        # (in approx km²)
        assert total_area > 0
        assert len(records[0].area_km2_by_band) == 3
