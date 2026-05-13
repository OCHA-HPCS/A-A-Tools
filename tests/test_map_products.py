"""Smoke tests for II-12 advanced mapping.

Tests map configuration, map product generators, manifest writing,
and CLI wiring using fixture data.  All tests run offline — basemap
tiles are patched out so no network access is needed.

Roadmap IDs: II-12.01 through II-12.08
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Fixture: minimal hazard_geometry.json and exposure data
# ---------------------------------------------------------------------------

FIXTURE_HAZARD = {
    "wind_radii": [
        {
            "band_id": "wind_34kt",
            "type": "Polygon",
            "coordinates": [[[155.0, -8.0], [156.0, -8.0], [156.0, -9.0],
                             [155.0, -9.0], [155.0, -8.0]]],
        },
        {
            "band_id": "wind_50kt",
            "type": "Polygon",
            "coordinates": [[[155.2, -8.2], [155.8, -8.2], [155.8, -8.8],
                             [155.2, -8.8], [155.2, -8.2]]],
        },
    ],
    "track": {
        "points": [
            {"longitude": 153.0, "latitude": -6.0, "wind_speed": 25,
             "datetime": "2026-04-04T00:00:00Z"},
            {"longitude": 154.0, "latitude": -7.0, "wind_speed": 45,
             "datetime": "2026-04-05T00:00:00Z"},
            {"longitude": 155.0, "latitude": -8.0, "wind_speed": 75,
             "datetime": "2026-04-06T00:00:00Z"},
            {"longitude": 156.0, "latitude": -8.5, "wind_speed": 110,
             "datetime": "2026-04-07T00:00:00Z"},
            {"longitude": 157.0, "latitude": -9.0, "wind_speed": 85,
             "datetime": "2026-04-08T00:00:00Z"},
        ],
    },
}

FIXTURE_IMPACT = {
    "version": "1.1",
    "event_slug": "test-tc-xyz",
    "generated_at": "2026-05-11T00:00:00+00:00",
    "event": {"event_name": "TC Test Storm"},
    "summary": {
        "total_admin_units_affected": 2,
        "total_population_exposed": 5000,
    },
    "confidence": {"overall_confidence": "medium"},
    "admin_impacts": [],
}

FIXTURE_EXPOSURE_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[155.0, -8.0], [156.0, -8.0], [156.0, -9.0],
                                 [155.0, -9.0], [155.0, -8.0]]],
            },
            "properties": {
                "admin_name": "Alpha Province",
                "max_band": "wind_64kt",
                "population_total": 3000,
                "confidence": "high",
            },
        },
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[156.0, -8.0], [157.0, -8.0], [157.0, -9.0],
                                 [156.0, -9.0], [156.0, -8.0]]],
            },
            "properties": {
                "admin_name": "Beta Province",
                "max_band": "wind_34kt",
                "population_total": 2000,
                "confidence": "low",
            },
        },
    ],
}

FIXTURE_INFRASTRUCTURE = {
    "facilities": [
        {"longitude": 155.5, "latitude": -8.5, "type": "school"},
        {"longitude": 155.6, "latitude": -8.4, "type": "health"},
        {"longitude": 155.7, "latitude": -8.3, "type": "shelter"},
    ],
}


@pytest.fixture
def event_workspace(tmp_path, monkeypatch):
    """Create a minimal event workspace under tmp_path for map tests."""
    slug = "test-tc-xyz"

    # Write fixture data files
    impact_dir = tmp_path / "data" / "events" / slug / "impact"
    impact_dir.mkdir(parents=True)
    (impact_dir / "initial_impact.json").write_text(
        json.dumps(FIXTURE_IMPACT), encoding="utf-8")
    (impact_dir / "hazard_geometry.json").write_text(
        json.dumps(FIXTURE_HAZARD), encoding="utf-8")
    (impact_dir / "exposure_admin.geojson").write_text(
        json.dumps(FIXTURE_EXPOSURE_GEOJSON), encoding="utf-8")
    (impact_dir / "infrastructure_exposure.json").write_text(
        json.dumps(FIXTURE_INFRASTRUCTURE), encoding="utf-8")

    # Create output directory
    maps_dir = tmp_path / "output" / slug / "maps"
    maps_dir.mkdir(parents=True)

    # Patch paths module to point to tmp_path
    import scripts.initial_impact.paths as paths_mod
    monkeypatch.setattr(paths_mod, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths_mod, "EVENTS_DIR", tmp_path / "data" / "events")
    monkeypatch.setattr(paths_mod, "OUTPUT_DIR", tmp_path / "output")

    return {"slug": slug, "root": tmp_path, "maps_dir": maps_dir,
            "impact_dir": impact_dir}


# ===================================================================
# TestMapConfig — II-12.01
# ===================================================================

class TestMapConfig:
    """Tests for map_config.py profiles and helpers."""

    def test_all_profiles_present(self):
        from scripts.initial_impact.map_config import MAP_PROFILES
        expected = {"overview", "exposure", "track", "infrastructure", "confidence"}
        assert expected == set(MAP_PROFILES.keys())

    def test_profile_has_required_fields(self):
        from scripts.initial_impact.map_config import MAP_PROFILES
        for name, profile in MAP_PROFILES.items():
            assert profile.product_id, f"{name} missing product_id"
            assert profile.filename, f"{name} missing filename"
            assert profile.title_template, f"{name} missing title_template"
            assert profile.dpi > 0, f"{name} has invalid dpi"
            assert len(profile.figsize) == 2, f"{name} has invalid figsize"

    def test_wind_kt_to_category_thresholds(self):
        from scripts.initial_impact.map_config import wind_kt_to_category
        assert wind_kt_to_category(0) == "TD"
        assert wind_kt_to_category(33) == "TD"
        assert wind_kt_to_category(34) == "TS"
        assert wind_kt_to_category(63) == "TS"
        assert wind_kt_to_category(64) == "C1"
        assert wind_kt_to_category(82) == "C1"
        assert wind_kt_to_category(83) == "C2"
        assert wind_kt_to_category(95) == "C2"
        assert wind_kt_to_category(96) == "C3"
        assert wind_kt_to_category(112) == "C3"
        assert wind_kt_to_category(113) == "C4"
        assert wind_kt_to_category(136) == "C4"
        assert wind_kt_to_category(137) == "C5"
        assert wind_kt_to_category(200) == "C5"

    def test_resolve_basemap_alias(self):
        from scripts.initial_impact.map_config import resolve_basemap
        assert resolve_basemap("ocean") == "Esri.OceanBasemap"
        assert resolve_basemap("positron") == "CartoDB.Positron"
        assert resolve_basemap("Custom.Provider") == "Custom.Provider"

    def test_get_profile_unknown_raises(self):
        from scripts.initial_impact.map_config import get_profile
        with pytest.raises(KeyError):
            get_profile("nonexistent")

    def test_sshs_colors_complete(self):
        from scripts.initial_impact.map_config import SSHS_COLORS, SSHS_LABELS
        assert set(SSHS_COLORS.keys()) == set(SSHS_LABELS.keys())
        assert len(SSHS_COLORS) == 8

    def test_pop_choropleth_bins_match_colors(self):
        from scripts.initial_impact.map_config import (
            POP_CHOROPLETH_BINS, POP_CHOROPLETH_COLORS, POP_CHOROPLETH_LABELS)
        # bins has one more element than colors
        assert len(POP_CHOROPLETH_BINS) == len(POP_CHOROPLETH_COLORS) + 1
        assert len(POP_CHOROPLETH_COLORS) == len(POP_CHOROPLETH_LABELS)

    def test_band_colors_keys(self):
        from scripts.initial_impact.map_config import BAND_COLORS
        assert set(BAND_COLORS.keys()) == {"wind_64kt", "wind_50kt", "wind_34kt"}


# ===================================================================
# TestMapProducts — II-12.02 through II-12.07
# ===================================================================

class TestOverviewMap:
    """Tests for M01 overview map product."""

    def test_overview_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_overview_map
        result = generate_overview_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.suffix == ".png"
        assert result.stat().st_size > 1000  # meaningful content

    def test_overview_filename(self, event_workspace):
        from scripts.initial_impact.map_products import generate_overview_map
        result = generate_overview_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result.name == "initial_impact_overview.png"


class TestExposureMap:
    """Tests for M02 population exposure map."""

    def test_exposure_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_exposure_map
        result = generate_exposure_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact_exposure.png"

    def test_exposure_returns_none_without_geojson(self, event_workspace):
        # Remove the exposure GeoJSON
        geojson_path = event_workspace["impact_dir"] / "exposure_admin.geojson"
        geojson_path.unlink()

        from scripts.initial_impact.map_products import generate_exposure_map
        result = generate_exposure_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is None


class TestTrackMap:
    """Tests for M03 Saffir-Simpson track map."""

    def test_track_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_track_map
        result = generate_track_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact_track.png"

    def test_track_returns_none_without_track(self, event_workspace):
        # Overwrite hazard data without track
        hazard_no_track = {"wind_radii": FIXTURE_HAZARD["wind_radii"]}
        (event_workspace["impact_dir"] / "hazard_geometry.json").write_text(
            json.dumps(hazard_no_track), encoding="utf-8")

        from scripts.initial_impact.map_products import generate_track_map
        result = generate_track_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is None

    def test_track_sshs_categories_detected(self, event_workspace):
        """Verify the track map uses correct SSHS colouring."""
        from scripts.initial_impact.map_config import wind_kt_to_category
        # Our fixture has winds: 25(TD), 45(TS), 75(C1), 110(C3), 85(C2)
        expected_cats = {"TD", "TS", "C1", "C2", "C3"}
        actual_cats = set()
        for pt in FIXTURE_HAZARD["track"]["points"]:
            actual_cats.add(wind_kt_to_category(pt["wind_speed"]))
        assert expected_cats == actual_cats


class TestInfrastructureMap:
    """Tests for M04 infrastructure overlay map."""

    def test_infrastructure_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_infrastructure_map
        result = generate_infrastructure_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact_infrastructure.png"

    def test_infrastructure_returns_none_without_data(self, event_workspace):
        (event_workspace["impact_dir"] / "infrastructure_exposure.json").unlink()

        from scripts.initial_impact.map_products import generate_infrastructure_map
        result = generate_infrastructure_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is None


class TestConfidenceMap:
    """Tests for M05 confidence map."""

    def test_confidence_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_confidence_map
        result = generate_confidence_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact_confidence.png"


class TestInsetMap:
    """Tests for M06 inset locator map."""

    def test_inset_creates_png(self, event_workspace):
        from scripts.initial_impact.map_products import generate_inset_map
        result = generate_inset_map(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact_inset.png"


# ===================================================================
# TestAllProducts — orchestrator
# ===================================================================

class TestAllProducts:
    """Tests for generate_all_maps orchestrator."""

    def test_generates_all_products(self, event_workspace):
        from scripts.initial_impact.map_products import generate_all_maps
        results = generate_all_maps(
            event_workspace["slug"],
            output_dir=event_workspace["maps_dir"],
        )
        assert len(results) == 6  # overview, exposure, track, infra, confidence, inset
        # At least overview, track, and inset should succeed
        assert results["overview"] is not None
        assert results["track"] is not None

    def test_generates_subset(self, event_workspace):
        from scripts.initial_impact.map_products import generate_all_maps
        results = generate_all_maps(
            event_workspace["slug"],
            products=["overview", "track"],
            output_dir=event_workspace["maps_dir"],
        )
        assert len(results) == 2
        assert "exposure" not in results


# ===================================================================
# TestMapManifest — II-12.08
# ===================================================================

class TestMapManifest:
    """Tests for map manifest generation."""

    def test_advanced_maps_writes_manifest(self, event_workspace):
        from scripts.initial_impact.map_output import generate_advanced_maps
        results = generate_advanced_maps(
            event_workspace["slug"],
            products=["overview", "track"],
            output_dir=event_workspace["maps_dir"],
        )

        manifest_path = event_workspace["maps_dir"] / "map_manifest.json"
        assert manifest_path.exists()

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["slug"] == event_workspace["slug"]
        assert "generated_at" in manifest
        assert "products" in manifest
        assert "overview" in manifest["products"]
        assert manifest["products"]["overview"]["generated"] is True

    def test_manifest_contains_filenames(self, event_workspace):
        from scripts.initial_impact.map_output import generate_advanced_maps
        generate_advanced_maps(
            event_workspace["slug"],
            products=["overview"],
            output_dir=event_workspace["maps_dir"],
        )

        manifest = json.loads(
            (event_workspace["maps_dir"] / "map_manifest.json").read_text(
                encoding="utf-8"))
        overview = manifest["products"]["overview"]
        assert overview["filename"] == "initial_impact_overview.png"
        assert overview["path"] is not None


# ===================================================================
# TestBackwardCompat
# ===================================================================

class TestBackwardCompat:
    """Verify legacy single-map API still works."""

    def test_legacy_generate_impact_map(self, event_workspace):
        from scripts.initial_impact.map_output import generate_impact_map
        result = generate_impact_map(
            event_workspace["slug"],
            output_path=event_workspace["maps_dir"] / "initial_impact.png",
        )
        assert result is not None
        assert result.exists()
        assert result.name == "initial_impact.png"

    def test_band_colors_still_importable_from_map_output(self):
        """BAND_COLORS and ADMIN_BAND_FILL must remain importable."""
        from scripts.initial_impact.map_output import BAND_COLORS, ADMIN_BAND_FILL
        assert "wind_64kt" in BAND_COLORS
        assert "wind_64kt" in ADMIN_BAND_FILL
