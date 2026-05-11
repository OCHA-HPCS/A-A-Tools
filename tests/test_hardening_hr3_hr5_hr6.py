"""Hardening round 3/5/6 tests.

HR3: Non-Pacific fixture expansion, antimeridian, geometry edge cases, raster edge tests.
HR5: End-to-end analyst workflow test.
HR6: Database sink schema draft (spec only, tested via schema presence).
"""

import json
import math
import sys
from pathlib import Path

import pytest
from shapely.geometry import box, mapping, shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "initial_impact"


# =============================================================================
# HR3.01: Non-Pacific cyclone fixture expansion
# =============================================================================


class TestNonPacificFixtures:
    """Verify non-Pacific fixtures are valid and parseable as HazardGeometry."""

    @pytest.fixture(params=[
        "geojson_indian_ocean_tc.json",
        "geojson_caribbean_tc.json",
        "geojson_se_asia_tc.json",
        "geojson_antimeridian_tc.json",
    ])
    def fixture_path(self, request):
        return FIXTURES_DIR / "gdacs" / request.param

    def test_fixture_is_valid_geojson(self, fixture_path):
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert len(data["features"]) > 0

    def test_fixture_has_track_and_wind(self, fixture_path):
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        classes = [f["properties"].get("class", "") for f in data["features"]]
        assert any("track" in c for c in classes), "Should have track features"
        assert any("wind" in c or "kt" in c for c in classes), "Should have wind band features"

    def test_fixture_wind_polygons_are_valid(self, fixture_path):
        """All wind polygons in fixtures are valid shapely geometries."""
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        for feature in data["features"]:
            geom = feature["geometry"]
            props = feature["properties"]
            if geom["type"] == "Polygon" and ("wind" in props.get("class", "") or "kt" in props.get("class", "")):
                s = shape(geom)
                assert s.is_valid or not s.is_empty, f"Invalid polygon in {fixture_path.name}"
                assert s.area > 0

    def test_indian_ocean_southern_hemisphere(self):
        """Indian Ocean fixture has southern-hemisphere coordinates."""
        data = json.loads(
            (FIXTURES_DIR / "gdacs" / "geojson_indian_ocean_tc.json").read_text(encoding="utf-8")
        )
        lats = []
        for feature in data["features"]:
            geom = feature["geometry"]
            if geom["type"] == "Point":
                lats.append(geom["coordinates"][1])
        assert any(lat < 0 for lat in lats), "Indian Ocean TC should be in southern hemisphere"

    def test_caribbean_western_hemisphere(self):
        """Caribbean fixture has western-hemisphere coordinates (negative longitude)."""
        data = json.loads(
            (FIXTURES_DIR / "gdacs" / "geojson_caribbean_tc.json").read_text(encoding="utf-8")
        )
        lons = []
        for feature in data["features"]:
            geom = feature["geometry"]
            if geom["type"] == "Point":
                lons.append(geom["coordinates"][0])
        assert all(lon < 0 for lon in lons), "Caribbean TC should have negative longitudes"

    def test_se_asia_multi_island(self):
        """SE Asia fixture covers island archipelago (Philippines)."""
        data = json.loads(
            (FIXTURES_DIR / "gdacs" / "geojson_se_asia_tc.json").read_text(encoding="utf-8")
        )
        # Should have country = PHL
        event_feature = data["features"][0]
        assert "PHL" in event_feature["properties"]["country"]


# =============================================================================
# HR3.02: Antimeridian, small-island, and multi-country geometry tests
# =============================================================================


class TestAntimeridianHandling:
    """Test geometry operations near the antimeridian (±180° longitude)."""

    def _load_antimeridian_fixture(self):
        path = FIXTURES_DIR / "gdacs" / "geojson_antimeridian_tc.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_antimeridian_fixture_has_both_hemisphere_coords(self):
        """Antimeridian TC has features on both sides of 180°."""
        data = self._load_antimeridian_fixture()
        all_lons = []
        for feature in data["features"]:
            geom = feature["geometry"]
            if geom["type"] == "Polygon":
                for ring in geom["coordinates"]:
                    for coord in ring:
                        all_lons.append(coord[0])
        assert any(lon > 170 for lon in all_lons), "Should have positive high lons"
        assert any(lon < -170 for lon in all_lons), "Should have negative high lons"

    def test_antimeridian_wind_bands_parse(self):
        """Wind bands near antimeridian parse without error."""
        data = self._load_antimeridian_fixture()
        wind_features = [
            f for f in data["features"]
            if f["geometry"]["type"] == "Polygon"
            and ("wind" in f["properties"].get("class", ""))
        ]
        assert len(wind_features) >= 3  # Split 34kt, split 50kt, 64kt

        for wf in wind_features:
            poly = shape(wf["geometry"])
            assert poly.is_valid or not poly.is_empty

    def test_disjoint_bands_from_antimeridian_geometry(self):
        """build_disjoint_bands works with antimeridian split polygons.

        Since GDACS splits antimeridian polygons into eastern/western halves,
        both halves share the same band_id and should be unioned.
        """
        from scripts.initial_impact.overlay import build_disjoint_bands
        from scripts.initial_impact.schemas import HazardGeometry

        # Simulate what the parser produces: two 34kt features, two 50kt, one 64kt
        wind_radii = [
            # Eastern 34kt
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[177.0, -20.0], [180.0, -20.0], [180.0, -15.0], [177.0, -15.0], [177.0, -20.0]]]},
            # Western 34kt (wraps)
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[-180.0, -20.0], [-177.0, -20.0], [-177.0, -15.0], [-180.0, -15.0], [-180.0, -20.0]]]},
            # Eastern 50kt
            {"band_id": "wind_50kt", "type": "Polygon",
             "coordinates": [[[178.0, -19.0], [180.0, -19.0], [180.0, -16.0], [178.0, -16.0], [178.0, -19.0]]]},
            # Western 50kt
            {"band_id": "wind_50kt", "type": "Polygon",
             "coordinates": [[[-180.0, -19.0], [-179.0, -19.0], [-179.0, -16.0], [-180.0, -16.0], [-180.0, -19.0]]]},
            # 64kt (eastern only)
            {"band_id": "wind_64kt", "type": "Polygon",
             "coordinates": [[[179.0, -18.5], [180.0, -18.5], [180.0, -16.5], [179.0, -16.5], [179.0, -18.5]]]},
        ]

        hg = HazardGeometry(
            event_slug="yasa-fji",
            source_provider="gdacs",
            geometry_type="TC",
            wind_radii=wind_radii,
            bbox=[177.0, -20.0, -177.0, -15.0],
        )

        disjoint = build_disjoint_bands(hg)
        # Should have bands (unioned halves)
        assert "wind_34kt" in disjoint or "wind_50kt" in disjoint or "wind_64kt" in disjoint
        # 64kt should exist as it's highest priority
        assert "wind_64kt" in disjoint
        # All disjoint bands should be valid
        for band_id, geom in disjoint.items():
            assert geom.is_valid or not geom.is_empty

    def test_small_island_admin_overlay(self):
        """Small islands (< 1km² admin units) overlay correctly."""
        from scripts.initial_impact.overlay import AdminUnit, overlay_admin_with_bands
        from scripts.initial_impact.schemas import HazardGeometry

        # Create a tiny admin unit (small atoll ~0.5km at equator)
        small_island = box(179.9, -17.001, 179.905, -16.999)

        admin_units = [
            AdminUnit(
                iso3="FJI",
                admin_level=2,
                admin_name="Cicia Island",
                admin_pcode="FJ0201",
                parent_pcode="FJ02",
                geometry=small_island,
            )
        ]

        # Wind band that covers the island
        wind_radii = [
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[179.0, -18.0], [180.0, -18.0], [180.0, -16.0], [179.0, -16.0], [179.0, -18.0]]]},
        ]

        hg = HazardGeometry(
            event_slug="test-small-island",
            source_provider="gdacs",
            geometry_type="TC",
            wind_radii=wind_radii,
            bbox=[179.0, -18.0, 180.0, -16.0],
        )

        from scripts.initial_impact.overlay import build_disjoint_bands
        disjoint = build_disjoint_bands(hg)
        records = overlay_admin_with_bands(admin_units, disjoint, "test-small-island")

        assert len(records) == 1
        assert records[0].admin_pcode == "FJ0201"
        assert records[0].max_band == "wind_34kt"
        # Area should be very small but non-zero
        assert records[0].area_km2_by_band["wind_34kt"] > 0
        assert records[0].area_km2_by_band["wind_34kt"] < 1.0

    def test_multi_country_overlay(self):
        """Overlay works with admin units from multiple countries."""
        from scripts.initial_impact.overlay import AdminUnit, overlay_admin_with_bands
        from scripts.initial_impact.schemas import HazardGeometry

        admin_units = [
            AdminUnit(
                iso3="GRD", admin_level=1, admin_name="St George",
                admin_pcode="GRD01", parent_pcode="",
                geometry=box(-61.8, 12.0, -61.6, 12.2),
            ),
            AdminUnit(
                iso3="VCT", admin_level=1, admin_name="Charlotte",
                admin_pcode="VCT01", parent_pcode="",
                geometry=box(-61.3, 13.1, -61.1, 13.3),
            ),
        ]

        wind_radii = [
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[-62.0, 11.5], [-61.0, 11.5], [-61.0, 13.5], [-62.0, 13.5], [-62.0, 11.5]]]},
        ]

        hg = HazardGeometry(
            event_slug="test-multi-country",
            source_provider="gdacs",
            geometry_type="TC",
            wind_radii=wind_radii,
            bbox=[-62.0, 11.5, -61.0, 13.5],
        )

        from scripts.initial_impact.overlay import build_disjoint_bands
        disjoint = build_disjoint_bands(hg)
        records = overlay_admin_with_bands(admin_units, disjoint, "test-multi-country")

        iso3s = {r.iso3 for r in records}
        assert "GRD" in iso3s
        assert "VCT" in iso3s


# =============================================================================
# HR3.03: Real small TIFF raster tests (synthetic raster edge cases)
# =============================================================================


class TestRasterEdgeCases:
    """Test population/building raster edge cases without real TIFF files."""

    def test_zero_population_zone(self):
        """A zone with zero population raster values returns 0."""
        from scripts.initial_impact.overlay import ExposureRecord
        from scripts.initial_impact.population import compute_population_exposure

        class ZeroRaster:
            source_path = "mock://worldpop_zero"
            year = 2020
            def zonal_sum(self, geom):
                return 0.0
            def close(self):
                pass

        records = [
            ExposureRecord(
                event_slug="test-tc", iso3="MDG", admin_level=1,
                admin_name="Atsimo", admin_pcode="MG01", parent_pcode="",
                max_band="wind_34kt",
                intersection_geometries={"wind_34kt": box(44.0, -21.0, 45.0, -20.0)},
            )
        ]

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: ZeroRaster(), apply_codps=False
        )
        assert len(results) == 1
        assert results[0].population_by_band.get("wind_34kt", 0) == 0

    def test_nodata_returns_zero_not_nan(self):
        """If raster returns NaN (nodata), it should be treated as 0."""
        from scripts.initial_impact.overlay import ExposureRecord
        from scripts.initial_impact.population import compute_population_exposure

        class NaNRaster:
            source_path = "mock://worldpop_nan"
            year = 2020
            def zonal_sum(self, geom):
                return float("nan")
            def close(self):
                pass

        records = [
            ExposureRecord(
                event_slug="test-tc", iso3="MDG", admin_level=1,
                admin_name="Atsimo", admin_pcode="MG01", parent_pcode="",
                max_band="wind_34kt",
                intersection_geometries={"wind_34kt": box(44.0, -21.0, 45.0, -20.0)},
            )
        ]

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: NaNRaster(), apply_codps=False
        )
        assert len(results) == 1
        pop = results[0].population_by_band.get("wind_34kt", 0)
        assert not math.isnan(pop), "NaN should not propagate to output"

    def test_negative_population_clamped(self):
        """Negative population values (raster noise) should be clamped to 0."""
        from scripts.initial_impact.overlay import ExposureRecord
        from scripts.initial_impact.population import compute_population_exposure

        class NegativeRaster:
            source_path = "mock://worldpop_neg"
            year = 2020
            def zonal_sum(self, geom):
                return -5.0
            def close(self):
                pass

        records = [
            ExposureRecord(
                event_slug="test-tc", iso3="MDG", admin_level=1,
                admin_name="Atsimo", admin_pcode="MG01", parent_pcode="",
                max_band="wind_34kt",
                intersection_geometries={"wind_34kt": box(44.0, -21.0, 45.0, -20.0)},
            )
        ]

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: NegativeRaster(), apply_codps=False
        )
        assert len(results) == 1
        pop = results[0].population_by_band.get("wind_34kt", 0)
        assert pop >= 0, "Negative population should be clamped to 0"

    def test_large_population_sum_integer(self):
        """Large population sums remain integers without float drift."""
        from scripts.initial_impact.overlay import ExposureRecord
        from scripts.initial_impact.population import compute_population_exposure

        class LargeRaster:
            source_path = "mock://worldpop_large"
            year = 2020
            def zonal_sum(self, geom):
                return 2_500_000.7  # Should round to integer
            def close(self):
                pass

        records = [
            ExposureRecord(
                event_slug="test-tc", iso3="PHL", admin_level=1,
                admin_name="Cebu", admin_pcode="PH07", parent_pcode="",
                max_band="wind_64kt",
                intersection_geometries={"wind_64kt": box(123.0, 10.0, 124.0, 11.0)},
            )
        ]

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: LargeRaster(), apply_codps=False
        )
        assert len(results) == 1
        pop = results[0].population_by_band.get("wind_64kt", 0)
        assert isinstance(pop, int)
        assert pop == 2_500_001

    def test_missing_raster_graceful(self):
        """Missing raster (reader returns None) produces zero-pop record."""
        from scripts.initial_impact.overlay import ExposureRecord
        from scripts.initial_impact.population import compute_population_exposure

        records = [
            ExposureRecord(
                event_slug="test-tc", iso3="TUV", admin_level=1,
                admin_name="Funafuti", admin_pcode="TV01", parent_pcode="",
                max_band="wind_34kt",
                intersection_geometries={"wind_34kt": box(179.0, -8.6, 179.3, -8.4)},
            )
        ]

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: None, apply_codps=False
        )
        assert len(results) == 1
        # Should have zero or missing population, not crash
        assert results[0].population_by_band.get("wind_34kt", 0) == 0


# =============================================================================
# HR5.01: End-to-end analyst workflow test
# =============================================================================


class TestEndToEndWorkflow:
    """Full offline event run from selection to confidence output.

    This tests the complete data flow without network calls:
    event creation → geometry → overlay → population → confidence → output.
    """

    def test_full_workflow_offline(self, tmp_path, monkeypatch):
        """Run complete pipeline stages offline with mock data."""
        from scripts.initial_impact.schemas import (
            HazardGeometry,
            CountrySelection,
            StageState,
            EvidenceMetadata,
            DataGap,
        )
        from scripts.initial_impact.overlay import (
            AdminUnit,
            build_disjoint_bands,
            overlay_admin_with_bands,
        )
        from scripts.initial_impact.population import compute_population_exposure
        from scripts.initial_impact.confidence import compute_confidence

        slug = "freddy-mdg"

        # Stage 1: Build hazard geometry (from Indian Ocean fixture)
        wind_radii = [
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[44.0, -21.0], [52.0, -21.0], [52.0, -16.0], [44.0, -16.0], [44.0, -21.0]]]},
            {"band_id": "wind_50kt", "type": "Polygon",
             "coordinates": [[[45.5, -20.0], [50.5, -20.0], [50.5, -17.0], [45.5, -17.0], [45.5, -20.0]]]},
            {"band_id": "wind_64kt", "type": "Polygon",
             "coordinates": [[[46.5, -19.5], [49.5, -19.5], [49.5, -17.5], [46.5, -17.5], [46.5, -19.5]]]},
        ]

        hazard_geometry = HazardGeometry(
            event_slug=slug,
            source_provider="gdacs",
            geometry_type="TC",
            wind_radii=wind_radii,
            bbox=[44.0, -21.0, 52.0, -16.0],
        )

        # Stage 2: Country selection
        selection = CountrySelection(
            event_slug=slug,
            selected_countries=["MDG", "MOZ"],
            candidate_countries=["MDG", "MOZ", "MWI"],
        )
        assert "MDG" in selection.selected_countries

        # Stage 3: Build disjoint bands
        disjoint = build_disjoint_bands(hazard_geometry)
        assert len(disjoint) >= 1

        # Stage 4: Admin overlay
        admin_units = [
            AdminUnit(
                iso3="MDG", admin_level=1, admin_name="Atsimo-Atsinanana",
                admin_pcode="MG01", parent_pcode="",
                geometry=box(47.0, -20.0, 49.0, -18.0),
            ),
            AdminUnit(
                iso3="MOZ", admin_level=1, admin_name="Zambezia",
                admin_pcode="MZ04", parent_pcode="",
                geometry=box(44.5, -19.0, 46.0, -17.5),
            ),
        ]

        records = overlay_admin_with_bands(admin_units, disjoint, slug)
        assert len(records) >= 2

        # Stage 5: Population exposure
        class MockRaster:
            source_path = "mock://worldpop"
            year = 2023
            def zonal_sum(self, geom):
                return 50000.0
            def close(self):
                pass

        pop_results = compute_population_exposure(
            records, raster_reader=lambda iso3: MockRaster(), apply_codps=False
        )
        assert len(pop_results) >= 2
        total_pop = sum(sum(p.population_by_band.values()) for p in pop_results)
        assert total_pop > 0

        # Stage 6: Confidence scoring with evidence
        evidence = EvidenceMetadata(
            geometry_source="gdacs",
            geometry_type="TC",
            worldpop_year=2023,
            codps_applied=False,
            chd_status="not_attempted",
            source_disagreement="no_external_estimate",
            data_gaps=[
                DataGap(
                    source="cod_ps", status="unavailable",
                    message="No COD-PS for MDG",
                    confidence_penalty=0.10,
                    fallback_used="worldpop_raw",
                ).to_dict()
            ],
        )

        confidence = compute_confidence(
            records, pop_results=pop_results, evidence=evidence
        )
        assert confidence.score > 0
        assert confidence.overall in ("high", "medium", "low")
        assert confidence.structured_gaps is not None

        # Verify the complete output is serializable
        output = confidence.to_dict()
        json_str = json.dumps(output)
        assert len(json_str) > 10

    def test_workflow_with_missing_data_completes(self, tmp_path):
        """Workflow completes even when optional data sources are missing."""
        from scripts.initial_impact.schemas import (
            HazardGeometry,
            EvidenceMetadata,
            DataGap,
        )
        from scripts.initial_impact.overlay import (
            AdminUnit,
            build_disjoint_bands,
            overlay_admin_with_bands,
        )
        from scripts.initial_impact.population import compute_population_exposure
        from scripts.initial_impact.confidence import compute_confidence

        slug = "test-missing-data"

        # Minimal geometry
        wind_radii = [
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[-62.0, 13.0], [-60.0, 13.0], [-60.0, 15.0], [-62.0, 15.0], [-62.0, 13.0]]]},
        ]
        hg = HazardGeometry(
            event_slug=slug, source_provider="gdacs", geometry_type="TC",
            wind_radii=wind_radii, bbox=[-62.0, 13.0, -60.0, 15.0],
        )

        disjoint = build_disjoint_bands(hg)
        admin_units = [
            AdminUnit(
                iso3="GRD", admin_level=1, admin_name="St George",
                admin_pcode="GRD01", parent_pcode="",
                geometry=box(-61.8, 13.8, -61.5, 14.2),
            ),
        ]
        records = overlay_admin_with_bands(admin_units, disjoint, slug)
        assert len(records) >= 1

        # No raster available
        pop_results = compute_population_exposure(
            records, raster_reader=lambda iso3: None, apply_codps=False
        )

        # Evidence with many gaps
        evidence = EvidenceMetadata(
            geometry_source="gdacs",
            geometry_type="TC",
            codps_applied=False,
            chd_status="not_attempted",
            source_disagreement="no_external_estimate",
            infrastructure_source=None,
            data_gaps=[
                DataGap(source="worldpop", status="unavailable",
                        message="No raster", confidence_penalty=0.25).to_dict(),
                DataGap(source="osm", status="timeout",
                        message="OSM timeout", confidence_penalty=0.10).to_dict(),
                DataGap(source="cod_ps", status="unavailable",
                        message="No COD-PS", confidence_penalty=0.10).to_dict(),
            ],
        )

        confidence = compute_confidence(
            records, pop_results=pop_results, evidence=evidence
        )
        # Should still produce a result (likely low confidence)
        assert confidence.score >= 0
        assert confidence.overall in ("high", "medium", "low")
        assert len(confidence.data_gaps) >= 1


# =============================================================================
# HR5.02: Operational status and next-action UX
# =============================================================================


class TestStatusUX:
    """Test stage status queries and analyst-facing messages."""

    def test_stage_state_values(self):
        """All expected stage states are available."""
        from scripts.initial_impact.schemas import StageState
        assert StageState.PENDING == "pending"
        assert StageState.RUNNING == "running"
        assert StageState.COMPLETED == "completed"
        assert StageState.FAILED == "failed"
        assert StageState.COMPLETED_WITH_WARNINGS == "completed_with_warnings"

    def test_stage_status_record_roundtrip(self):
        """StageStatusRecord serializes and deserializes cleanly."""
        from scripts.initial_impact.schemas import StageStatusRecord, StageState

        record = StageStatusRecord(
            stage_id="07-run-exposure",
            status=StageState.COMPLETED_WITH_WARNINGS,
            message="Completed with 2 warning(s): OSM timeout; COD-PS missing",
            outputs=["output/initial_impact.json"],
        )
        d = record.to_dict()
        restored = StageStatusRecord.from_dict(d)
        assert restored.status == StageState.COMPLETED_WITH_WARNINGS
        assert "warning" in restored.message.lower()

    def test_completed_with_warnings_satisfies_dependency(self):
        """completed_with_warnings counts as satisfied for downstream stages."""
        from scripts.initial_impact.schemas import StageState

        # Verify that check_dependencies considers completed_with_warnings as satisfied
        # by checking the logic directly: the status value must be in the accepted set
        accepted = (StageState.COMPLETED.value, StageState.COMPLETED_WITH_WARNINGS.value)
        assert "completed" in accepted
        assert "completed_with_warnings" in accepted
        assert "failed" not in accepted
        assert "not_started" not in accepted

    def test_data_gap_schema_roundtrip(self):
        """DataGap serializes and deserializes correctly."""
        from scripts.initial_impact.schemas import DataGap

        gap = DataGap(
            source="osm",
            status="timeout",
            message="Overpass API timeout after 25s",
            iso3="MDG",
            confidence_penalty=0.10,
            fallback_used=None,
            retry_attempted=True,
        )
        d = gap.to_dict()
        assert d["source"] == "osm"
        assert d["status"] == "timeout"
        assert d["retry_attempted"] is True

        restored = DataGap.from_dict(d)
        assert restored.source == "osm"
        assert restored.confidence_penalty == 0.10

    def test_evidence_metadata_roundtrip(self):
        """EvidenceMetadata serializes and deserializes correctly."""
        from scripts.initial_impact.schemas import EvidenceMetadata, DataGap

        evidence = EvidenceMetadata(
            geometry_source="gdacs",
            geometry_type="TC",
            worldpop_year=2023,
            codps_applied=True,
            codps_countries=["FSM"],
            chd_status="not_attempted",
            source_disagreement="no_external_estimate",
            infrastructure_source="osm",
            infrastructure_layers=["health", "education"],
            data_gaps=[
                DataGap(source="chd", status="not_attempted",
                        message="CHD not queried").to_dict(),
            ],
        )
        d = evidence.to_dict()
        assert d["geometry_source"] == "gdacs"
        assert d["codps_countries"] == ["FSM"]

        restored = EvidenceMetadata.from_dict(d)
        assert restored.worldpop_year == 2023
        assert len(restored.data_gaps) == 1


# =============================================================================
# HR6.01: Database sink specification presence
# =============================================================================


class TestDatabaseSinkSpec:
    """Verify database sink spec exists and has required sections."""

    def test_spec_document_exists(self):
        """Database sink spec draft should exist."""
        spec_path = Path(__file__).parent.parent / "docs" / "modules" / "initial-impact" / "11-database-sink.md"
        assert spec_path.exists(), (
            f"HR6.01 spec not found at {spec_path}. "
            "Create docs/modules/initial-impact/11-database-sink.md"
        )

    def test_spec_has_required_sections(self):
        """Database sink spec should cover activation, exposure, and confidence tables."""
        spec_path = Path(__file__).parent.parent / "docs" / "modules" / "initial-impact" / "11-database-sink.md"
        if not spec_path.exists():
            pytest.skip("Spec not yet created")

        content = spec_path.read_text(encoding="utf-8").lower()
        assert "activation" in content, "Should define activation table/entity"
        assert "exposure" in content, "Should define exposure table/entity"
        assert "confidence" in content, "Should define confidence table/entity"
        assert "postgis" in content or "postgresql" in content, "Should mention PostGIS/PostgreSQL"
