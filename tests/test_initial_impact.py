"""Comprehensive tests for the initial-impact module.

Tests behavior through CLI entry points and downstream outputs rather than
private implementation details. Uses fixtures; no network access required.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

# Ensure project root is on path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.initial_impact import paths
from scripts.initial_impact.cli import main as cli_main
from scripts.initial_impact.providers.gdacs import (
    GDACSEventFinder,
    GDACSHazardProvider,
    _parse_api_event_detail,
    _parse_api_event_list,
    _parse_geojson_geometry,
    _parse_rss_items,
)
from scripts.initial_impact.providers.reliefweb import (
    ReliefWebEventFinder,
    ReliefWebProductDiscovery,
    _parse_disaster_response,
    _parse_report_response,
)
from scripts.initial_impact.registry import (
    load_candidates,
    merge_record_into_candidates,
    save_candidates,
)
from scripts.initial_impact.schemas import (
    ActivationLevel,
    ActivationRecord,
    CountrySelection,
    EventCandidate,
    HazardGeometry,
    MergeConfidence,
    ProviderRecord,
    SelectedEvent,
    SourceRecord,
    StageState,
    StageStatusRecord,
    generate_candidate_id,
    validate_record,
    write_schema_json,
    read_schema_json,
)
from scripts.initial_impact.stages import (
    STAGES,
    check_activation_level,
    check_dependencies,
    get_stage,
    load_stage_statuses,
    save_stage_statuses,
    update_stage_status,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "initial_impact"


# =============================================================================
# Fixture helpers
# =============================================================================


@pytest.fixture
def tmp_project(tmp_path, monkeypatch):
    """Create a temporary project root for isolated tests."""
    monkeypatch.setattr(paths, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "CONFIG_DIR", tmp_path / "config")
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(paths, "EVENTS_DIR", tmp_path / "data" / "events")
    monkeypatch.setattr(paths, "REGISTRY_DIR", tmp_path / "data" / "events" / "_registry")
    monkeypatch.setattr(paths, "SDR_DIR", tmp_path / "data" / "sdr")
    monkeypatch.setattr(paths, "BASELINE_DIR", tmp_path / "data" / "baseline")
    return tmp_path


@pytest.fixture
def gdacs_rss_xml():
    """Load GDACS RSS fixture."""
    return (FIXTURES_DIR / "gdacs" / "rss_tc_sample.xml").read_text(encoding="utf-8")


@pytest.fixture
def gdacs_geojson():
    """Load GDACS GeoJSON fixture."""
    return json.loads(
        (FIXTURES_DIR / "gdacs" / "geojson_1001270_16.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def reliefweb_disasters_response():
    """Load ReliefWeb disasters fixture."""
    return json.loads(
        (FIXTURES_DIR / "reliefweb" / "disasters_tc_response.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def reliefweb_reports_response():
    """Load ReliefWeb reports fixture."""
    return json.loads(
        (FIXTURES_DIR / "reliefweb" / "reports_sinlaku_response.json").read_text(encoding="utf-8")
    )


# =============================================================================
# II-00: Schemas, paths, and validation
# =============================================================================


class TestSchemas:
    """Test core schema serialization and validation."""

    def test_provider_record_roundtrip(self):
        record = ProviderRecord(
            provider_name="gdacs",
            provider_event_id="1001270",
            event_name="Tropical Cyclone SINLAKU-26",
            hazard_type="TC",
            iso3_list=["FSM", "GUM"],
            event_date="2026-04-09",
            glide="TC-2026-000050-FSM",
            gdacs_event_id=1001270,
            gdacs_episode_id=16,
        )
        d = record.to_dict()
        restored = ProviderRecord.from_dict(d)
        assert restored.provider_name == "gdacs"
        assert restored.gdacs_event_id == 1001270
        assert restored.iso3_list == ["FSM", "GUM"]

    def test_event_candidate_roundtrip(self):
        candidate = EventCandidate(
            candidate_id="CAND-TEST123",
            event_name="Typhoon Sinlaku",
            hazard_type="TC",
            iso3_list=["FSM"],
            glide="TC-2026-000050-FSM",
        )
        d = candidate.to_dict()
        restored = EventCandidate.from_dict(d)
        assert restored.candidate_id == "CAND-TEST123"
        assert restored.glide == "TC-2026-000050-FSM"

    def test_activation_record_roundtrip(self):
        record = ActivationRecord(
            event_slug="sinlaku-fsm",
            activation_level="A1",
            status="active",
            activated_at="2026-04-10T12:00:00+00:00",
            enabled_stages=["03-download-sdr", "04-fetch-geometry"],
        )
        d = record.to_dict()
        assert d["activation_level"] == "A1"
        restored = ActivationRecord.from_dict(d)
        assert restored.event_slug == "sinlaku-fsm"
        assert "03-download-sdr" in restored.enabled_stages

    def test_stage_status_roundtrip(self):
        record = StageStatusRecord(
            stage_id="04-fetch-geometry",
            status="completed",
            message="Geometry fetched",
            outputs=["data/events/sinlaku-fsm/impact/hazard_geometry.json"],
        )
        d = record.to_dict()
        restored = StageStatusRecord.from_dict(d)
        assert restored.stage_id == "04-fetch-geometry"
        assert restored.status == "completed"

    def test_validate_record_valid(self):
        data = {
            "candidate_id": "CAND-123",
            "event_name": "Test Event",
            "hazard_type": "TC",
        }
        errors = validate_record(data, "EventCandidate")
        assert errors == []

    def test_validate_record_missing_fields(self):
        data = {"candidate_id": "CAND-123"}
        errors = validate_record(data, "EventCandidate")
        assert len(errors) == 2  # missing event_name and hazard_type

    def test_validate_activation_invalid_level(self):
        data = {
            "event_slug": "test",
            "activation_level": "X9",
            "status": "active",
        }
        errors = validate_record(data, "ActivationRecord")
        assert any("Invalid activation_level" in e for e in errors)

    def test_generate_candidate_id_unique(self):
        ids = {generate_candidate_id() for _ in range(100)}
        assert len(ids) == 100

    def test_selected_event_roundtrip(self):
        event = SelectedEvent(
            slug="sinlaku-fsm",
            candidate_id="CAND-ABC",
            event_name="Sinlaku",
            hazard_type="TC",
            gdacs_event_id=1001270,
            gdacs_episode_id=16,
        )
        d = event.to_dict()
        restored = SelectedEvent.from_dict(d)
        assert restored.slug == "sinlaku-fsm"
        assert restored.gdacs_event_id == 1001270

    def test_hazard_geometry_roundtrip(self):
        geom = HazardGeometry(
            event_slug="sinlaku-fsm",
            source_provider="gdacs",
            geometry_type="TC",
            track_points=[{"coordinates": [151.85, 7.45]}],
            wind_radii=[{"type": "Polygon", "coordinates": []}],
            bbox=[148.5, 6.0, 153.5, 9.0],
        )
        d = geom.to_dict()
        restored = HazardGeometry.from_dict(d)
        assert restored.bbox == [148.5, 6.0, 153.5, 9.0]
        assert len(restored.track_points) == 1


class TestPaths:
    """Test path generation and workspace creation."""

    def test_event_dir_structure(self, tmp_project):
        slug = "test-event"
        dirs = paths.ensure_event_workspace(slug)
        assert dirs["event"].exists()
        assert dirs["identity"].exists()
        assert dirs["impact"].exists()
        assert dirs["sources"].exists()
        assert dirs["extracted_text"].exists()
        assert dirs["sdr"].exists()
        assert dirs["maps"].exists()

    def test_registry_path(self, tmp_project):
        paths.ensure_registry()
        assert paths.registry_path().exists()

    def test_baseline_path(self, tmp_project):
        paths.ensure_baseline("FSM")
        assert paths.baseline_dir("FSM").exists()
        assert paths.baseline_dir("fsm") == paths.BASELINE_DIR / "FSM"

    def test_all_path_helpers_return_path(self):
        """All path helpers should return Path objects."""
        slug = "test"
        iso3 = "FSM"
        assert isinstance(paths.event_dir(slug), Path)
        assert isinstance(paths.event_identity_dir(slug), Path)
        assert isinstance(paths.event_details_file(slug), Path)
        assert isinstance(paths.activation_file(slug), Path)
        assert isinstance(paths.stage_status_file(slug), Path)
        assert isinstance(paths.event_impact_dir(slug), Path)
        assert isinstance(paths.source_index_file(slug), Path)
        assert isinstance(paths.sdr_dir(slug), Path)
        assert isinstance(paths.baseline_dir(iso3), Path)
        assert isinstance(paths.hazard_geometry_file(slug), Path)
        assert isinstance(paths.country_selection_file(slug), Path)


# =============================================================================
# II-01: GDACS provider parsing
# =============================================================================


class TestGDACSProvider:
    """Test GDACS RSS and GeoJSON parsing with fixtures."""

    def test_parse_rss_finds_tc_events(self, gdacs_rss_xml):
        records = _parse_rss_items(gdacs_rss_xml, "TC")
        assert len(records) == 2

    def test_parse_rss_sinlaku_fields(self, gdacs_rss_xml):
        records = _parse_rss_items(gdacs_rss_xml, "TC")
        sinlaku = next(r for r in records if "SINLAKU" in r.event_name)
        assert sinlaku.gdacs_event_id == 1001270
        assert sinlaku.gdacs_episode_id == 16
        assert sinlaku.glide == "TC-2026-000050-FSM"
        assert "FSM" in sinlaku.iso3_list
        assert sinlaku.alert_level == "Red"
        assert sinlaku.latitude == 7.45
        assert sinlaku.longitude == 151.85
        assert sinlaku.event_date == "2026-04-09"

    def test_parse_rss_maila_fields(self, gdacs_rss_xml):
        records = _parse_rss_items(gdacs_rss_xml, "TC")
        maila = next(r for r in records if "MAILA" in r.event_name)
        assert maila.gdacs_event_id == 1001285
        assert maila.glide == "TC-2026-000065-SLB"
        assert "SLB" in maila.iso3_list

    def test_parse_rss_filters_by_hazard(self, gdacs_rss_xml):
        eq_records = _parse_rss_items(gdacs_rss_xml, "EQ")
        assert len(eq_records) == 0

    def test_parse_geojson_geometry(self, gdacs_geojson):
        geom = _parse_geojson_geometry(gdacs_geojson, "sinlaku-fsm", "http://test.url")
        assert geom.event_slug == "sinlaku-fsm"
        assert geom.source_provider == "gdacs"
        assert len(geom.track_points) >= 2  # Point + LineString
        assert len(geom.wind_radii) == 3  # 34kt, 50kt, 64kt
        assert len(geom.cones) == 1
        assert len(geom.bbox) == 4
        assert geom.bbox[0] < geom.bbox[2]  # min_lon < max_lon
        assert geom.bbox[1] < geom.bbox[3]  # min_lat < max_lat

    def test_geojson_wind_radii_classified(self, gdacs_geojson):
        geom = _parse_geojson_geometry(gdacs_geojson, "test", "http://test")
        for wr in geom.wind_radii:
            props = wr.get("properties", {})
            assert "wind" in props.get("class", "").lower() or "kt" in props.get("class", "").lower()

    def test_gdacs_finder_uses_http_getter(self, gdacs_rss_xml):
        """GDACSEventFinder uses injected HTTP getter."""
        finder = GDACSEventFinder(http_getter=lambda url: gdacs_rss_xml)
        candidates = finder.find_new_events("TC")
        assert len(candidates) == 2
        assert any("SINLAKU" in c.event_name for c in candidates)

    def test_gdacs_finder_by_id_geojson(self, gdacs_geojson):
        """find_event_by_id uses GeoJSON endpoint."""
        finder = GDACSEventFinder(
            http_getter=lambda url: json.dumps(gdacs_geojson)
        )
        candidate = finder.find_event_by_id(
            "1001270", metadata={"event_type": "TC", "episode_id": 16}
        )
        assert candidate is not None
        assert candidate.gdacs_event_id == 1001270
        assert "SINLAKU" in candidate.event_name

    def test_gdacs_hazard_provider(self, gdacs_geojson):
        """GDACSHazardProvider returns HazardGeometry."""
        provider = GDACSHazardProvider(
            http_getter=lambda url: json.dumps(gdacs_geojson)
        )
        event = SelectedEvent(
            slug="sinlaku-fsm",
            candidate_id="CAND-X",
            event_name="Sinlaku",
            hazard_type="TC",
            gdacs_event_id=1001270,
            gdacs_episode_id=16,
        )
        geom = provider.fetch_hazard_details(event)
        assert geom is not None
        assert geom.event_slug == "sinlaku-fsm"
        assert len(geom.wind_radii) == 3


# =============================================================================
# II-01: GDACS REST API parsing
# =============================================================================


class TestGDACSRestAPI:
    """Test GDACS REST API event list/detail parsing."""

    @pytest.fixture
    def api_event_list_response(self):
        """Mock GDACS REST API /Events/geteventlist/search response."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [151.85, 7.45],
                    },
                    "properties": {
                        "eventtype": "TC",
                        "eventid": 1001270,
                        "episodeid": 16,
                        "eventname": "SINLAKU-26",
                        "country": "FSM",
                        "alertlevel": "Red",
                        "severity": 4.5,
                        "glide": "TC-2026-000050-FSM",
                        "fromdate": "2026-04-09T00:00:00Z",
                        "todate": "2026-04-15T00:00:00Z",
                    },
                },
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [160.0, -9.5],
                    },
                    "properties": {
                        "eventtype": "TC",
                        "eventid": 1001285,
                        "episodeid": 8,
                        "eventname": "MAILA-26",
                        "country": "SLB",
                        "alertlevel": "Orange",
                        "severity": 3.2,
                        "glide": "TC-2026-000065-SLB",
                        "fromdate": "2026-04-20T00:00:00Z",
                    },
                },
            ],
        }

    @pytest.fixture
    def api_event_detail_response(self):
        """Mock GDACS REST API /Events/geteventdata response."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [151.85, 7.45],
                    },
                    "properties": {
                        "eventtype": "TC",
                        "eventid": 1001270,
                        "episodeid": 16,
                        "eventname": "SINLAKU-26",
                        "country": "FSM",
                        "alertlevel": "Red",
                        "severity": 4.5,
                        "glide": "TC-2026-000050-FSM",
                        "fromdate": "2026-04-09T00:00:00Z",
                    },
                }
            ],
        }

    def test_parse_api_event_list_basic(self, api_event_list_response):
        """Parses FeatureCollection into EventCandidates."""
        candidates = _parse_api_event_list(api_event_list_response, "TC")
        assert len(candidates) == 2

    def test_parse_api_event_list_fields(self, api_event_list_response):
        """Fields extracted correctly from API response."""
        candidates = _parse_api_event_list(api_event_list_response, "TC")
        sinlaku = next(c for c in candidates if "SINLAKU" in c.event_name)
        assert sinlaku.gdacs_event_id == 1001270
        assert sinlaku.gdacs_episode_id == 16
        assert sinlaku.alert_level == "Red"
        assert sinlaku.latitude == 7.45
        assert sinlaku.longitude == 151.85
        assert sinlaku.glide == "TC-2026-000050-FSM"
        assert "FSM" in sinlaku.iso3_list
        assert sinlaku.event_date == "2026-04-09"

    def test_parse_api_event_list_filters_hazard(self, api_event_list_response):
        """Filtering by hazard type excludes non-matching events."""
        candidates = _parse_api_event_list(api_event_list_response, "EQ")
        assert len(candidates) == 0

    def test_parse_api_event_list_empty(self):
        """Empty/no features returns empty list."""
        assert _parse_api_event_list({"features": []}, "TC") == []
        assert _parse_api_event_list({}, "TC") == []
        assert _parse_api_event_list(None, "TC") == []

    def test_parse_api_event_detail(self, api_event_detail_response):
        """Parses event detail into an EventCandidate."""
        candidate = _parse_api_event_detail(api_event_detail_response, "1001270", "TC")
        assert candidate is not None
        assert candidate.gdacs_event_id == 1001270
        assert candidate.event_name == "SINLAKU-26"
        assert candidate.alert_level == "Red"
        assert candidate.latitude == 7.45
        assert candidate.longitude == 151.85

    def test_parse_api_event_detail_empty(self):
        """Returns None for empty/invalid data."""
        assert _parse_api_event_detail(None, "123", "TC") is None
        assert _parse_api_event_detail({}, "123", "TC") is None

    def test_finder_api_primary_path(self, api_event_list_response):
        """When API returns data, RSS is not called."""
        call_log = []

        def mock_http(url):
            call_log.append(url)
            if "geteventlist/search" in url:
                return json.dumps(api_event_list_response)
            raise RuntimeError("Should not reach RSS")

        finder = GDACSEventFinder(http_getter=mock_http)
        candidates = finder.find_new_events("TC")
        assert len(candidates) == 2
        assert any("geteventlist/search" in u for u in call_log)
        assert not any("rss" in u.lower() for u in call_log)

    def test_finder_falls_back_to_rss(self, gdacs_rss_xml):
        """When API fails, falls back to RSS."""
        call_count = {"api": 0, "rss": 0}

        def mock_http(url):
            if "geteventlist/search" in url:
                call_count["api"] += 1
                raise ConnectionError("API down")
            call_count["rss"] += 1
            return gdacs_rss_xml

        finder = GDACSEventFinder(http_getter=mock_http)
        candidates = finder.find_new_events("TC")
        assert call_count["api"] == 1
        assert call_count["rss"] == 1
        assert len(candidates) == 2

    def test_find_event_by_id_api_primary(self, api_event_detail_response):
        """find_event_by_id uses REST API as primary."""
        call_log = []

        def mock_http(url):
            call_log.append(url)
            if "geteventdata" in url:
                return json.dumps(api_event_detail_response)
            raise RuntimeError("Should not reach fallback")

        finder = GDACSEventFinder(http_getter=mock_http)
        candidate = finder.find_event_by_id("1001270", metadata={"event_type": "TC"})
        assert candidate is not None
        assert candidate.gdacs_event_id == 1001270
        assert any("geteventdata" in u for u in call_log)

    def test_get_episode_data(self):
        """get_episode_data calls correct endpoint."""
        episode_data = {"properties": {"episodeid": 16, "wind": 120}}

        def mock_http(url):
            assert "getepisodedata" in url
            assert "eventtype=TC" in url
            assert "eventid=1001270" in url
            assert "episodeid=16" in url
            return json.dumps(episode_data)

        finder = GDACSEventFinder(http_getter=mock_http)
        result = finder.get_episode_data(1001270, 16, "TC")
        assert result == episode_data

    def test_get_geometry_calls_polygons_api(self):
        """get_geometry calls Polygons API with correct params."""
        geojson = {"type": "FeatureCollection", "features": []}

        def mock_http(url):
            assert "Polygons/getgeometry" in url
            assert "eventtype=TC" in url
            assert "eventid=1001270" in url
            assert "episodeid=16" in url
            return json.dumps(geojson)

        finder = GDACSEventFinder(http_getter=mock_http)
        result = finder.get_geometry(1001270, 16, "TC")
        assert result == geojson


# =============================================================================
# II-01: ReliefWeb provider parsing
# =============================================================================


class TestReliefWebProvider:
    """Test ReliefWeb disaster and report parsing with fixtures."""

    def test_parse_disasters_response(self, reliefweb_disasters_response):
        candidates = _parse_disaster_response(reliefweb_disasters_response)
        assert len(candidates) == 2

    def test_parse_disasters_sinlaku(self, reliefweb_disasters_response):
        candidates = _parse_disaster_response(reliefweb_disasters_response)
        sinlaku = next(c for c in candidates if "Sinlaku" in c.event_name)
        assert sinlaku.glide == "TC-2026-000050-FSM"
        assert sinlaku.reliefweb_disaster_id == "58901"
        assert "FSM" in sinlaku.iso3_list
        assert sinlaku.hazard_type == "TC"

    def test_parse_reports_response(self, reliefweb_reports_response):
        records = _parse_report_response(reliefweb_reports_response, "sinlaku-fsm")
        assert len(records) == 3

    def test_parse_reports_fields(self, reliefweb_reports_response):
        records = _parse_report_response(reliefweb_reports_response, "sinlaku-fsm")
        sitrep = next(r for r in records if "Situation Report" in r.title)
        assert sitrep.source_type == "reliefweb"
        assert sitrep.publisher == "OCHA"
        assert "FSM" in sitrep.geography
        assert sitrep.url.endswith(".pdf")
        assert sitrep.file_type == "pdf"

    def test_reliefweb_finder_uses_http_poster(self, reliefweb_disasters_response):
        finder = ReliefWebEventFinder(
            http_poster=lambda endpoint, payload: reliefweb_disasters_response
        )
        candidates = finder.find_new_events("TC")
        assert len(candidates) == 2

    def test_reliefweb_product_discovery(self, reliefweb_reports_response):
        discovery = ReliefWebProductDiscovery(
            http_poster=lambda endpoint, payload: reliefweb_reports_response
        )
        event = SelectedEvent(
            slug="sinlaku-fsm",
            candidate_id="CAND-X",
            event_name="Sinlaku",
            hazard_type="TC",
            reliefweb_disaster_id="58901",
        )
        sources = discovery.discover_products(event)
        assert len(sources) == 3
        assert all(s.event_slug == "sinlaku-fsm" for s in sources)


# =============================================================================
# II-01: Candidate merge and provenance
# =============================================================================


class TestCandidateMerge:
    """Test candidate merge logic preserves provenance."""

    def test_new_record_creates_candidate(self):
        candidates = []
        record = ProviderRecord(
            provider_name="gdacs",
            provider_event_id="1001270",
            event_name="SINLAKU-26",
            hazard_type="TC",
            gdacs_event_id=1001270,
            glide="TC-2026-000050-FSM",
        )
        candidates, matched = merge_record_into_candidates(candidates, record)
        assert len(candidates) == 1
        assert matched.gdacs_event_id == 1001270
        assert len(matched.provider_records) == 1

    def test_glide_match_merges(self):
        candidates = [
            EventCandidate(
                candidate_id="CAND-EXISTING",
                event_name="Sinlaku",
                hazard_type="TC",
                glide="TC-2026-000050-FSM",
                provider_records=[{"provider_name": "gdacs"}],
            )
        ]
        record = ProviderRecord(
            provider_name="reliefweb",
            provider_event_id="58901",
            event_name="Typhoon Sinlaku - Apr 2026",
            hazard_type="TC",
            glide="TC-2026-000050-FSM",
            reliefweb_disaster_id="58901",
        )
        candidates, matched = merge_record_into_candidates(candidates, record)
        assert len(candidates) == 1  # No new candidate
        assert matched.candidate_id == "CAND-EXISTING"
        assert len(matched.provider_records) == 2
        assert matched.merge_confidence == MergeConfidence.EXACT_GLIDE.value
        assert matched.reliefweb_disaster_id == "58901"

    def test_gdacs_id_match_merges(self):
        candidates = [
            EventCandidate(
                candidate_id="CAND-A",
                event_name="SINLAKU-26",
                hazard_type="TC",
                gdacs_event_id=1001270,
                provider_records=[],
            )
        ]
        record = ProviderRecord(
            provider_name="gdacs",
            provider_event_id="1001270",
            event_name="SINLAKU updated",
            hazard_type="TC",
            gdacs_event_id=1001270,
            iso3_list=["FSM"],
        )
        candidates, matched = merge_record_into_candidates(candidates, record)
        assert len(candidates) == 1
        assert matched.merge_confidence == MergeConfidence.EXACT_GDACS_ID.value
        assert "FSM" in matched.iso3_list

    def test_no_match_creates_new(self):
        candidates = [
            EventCandidate(
                candidate_id="CAND-OTHER",
                event_name="Different Event",
                hazard_type="EQ",
                provider_records=[],
            )
        ]
        record = ProviderRecord(
            provider_name="gdacs",
            provider_event_id="9999",
            event_name="Brand New TC",
            hazard_type="TC",
        )
        candidates, matched = merge_record_into_candidates(candidates, record)
        assert len(candidates) == 2
        assert matched.candidate_id != "CAND-OTHER"

    def test_merge_preserves_all_provider_records(self):
        """After merging multiple records, all are preserved."""
        candidates = []
        r1 = ProviderRecord(
            provider_name="gdacs",
            provider_event_id="1001270",
            event_name="SINLAKU",
            hazard_type="TC",
            glide="TC-2026-000050-FSM",
            gdacs_event_id=1001270,
        )
        r2 = ProviderRecord(
            provider_name="reliefweb",
            provider_event_id="58901",
            event_name="Typhoon Sinlaku",
            hazard_type="TC",
            glide="TC-2026-000050-FSM",
            reliefweb_disaster_id="58901",
            iso3_list=["FSM", "GUM"],
        )
        candidates, _ = merge_record_into_candidates(candidates, r1)
        candidates, merged = merge_record_into_candidates(candidates, r2)
        assert len(candidates) == 1
        assert len(merged.provider_records) == 2
        assert merged.reliefweb_disaster_id == "58901"
        assert "GUM" in merged.iso3_list


# =============================================================================
# II-01: Registry persistence
# =============================================================================


class TestRegistry:
    """Test candidate registry read/write."""

    def test_save_and_load_candidates(self, tmp_project):
        candidates = [
            EventCandidate(
                candidate_id="CAND-001",
                event_name="Test TC",
                hazard_type="TC",
                iso3_list=["FSM"],
            )
        ]
        save_candidates(candidates)
        loaded = load_candidates()
        assert len(loaded) == 1
        assert loaded[0].candidate_id == "CAND-001"

    def test_empty_registry(self, tmp_project):
        loaded = load_candidates()
        assert loaded == []


# =============================================================================
# II-02: Stage runner
# =============================================================================


class TestStageRunner:
    """Test stage definitions, status tracking, and dependency checks."""

    def test_all_stages_have_ids(self):
        ids = [s.stage_id for s in STAGES]
        assert len(ids) == len(set(ids))  # All unique

    def test_get_stage_by_id(self):
        stage = get_stage("04-fetch-geometry")
        assert stage is not None
        assert stage.name == "Fetch Hazard Geometry"
        assert "02-activate-cell" in stage.dependencies

    def test_get_stage_unknown(self):
        assert get_stage("99-unknown") is None

    def test_stage_status_persistence(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        update_stage_status(slug, "01-select-event", StageState.COMPLETED, "Done")
        statuses = load_stage_statuses(slug)
        assert "01-select-event" in statuses
        assert statuses["01-select-event"].status == "completed"

    def test_check_dependencies_satisfied(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        # Mark dependency as completed
        update_stage_status(slug, "02-activate-cell", StageState.COMPLETED)

        # Stage 03 depends on 02
        missing = check_dependencies(slug, "03-download-sdr")
        assert missing == []

    def test_check_dependencies_unsatisfied(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        missing = check_dependencies(slug, "03-download-sdr")
        assert "02-activate-cell" in missing

    def test_check_activation_level_before_activation(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        # Pre-activation stages are allowed
        assert check_activation_level(slug, "00-discover") is True
        assert check_activation_level(slug, "01-select-event") is True

        # Post-activation stages are not allowed without activation
        assert check_activation_level(slug, "03-download-sdr") is False

    def test_check_activation_level_after_activation(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        # Write activation record
        activation = ActivationRecord(
            event_slug=slug,
            activation_level="A1",
            status="active",
        )
        write_schema_json(activation, paths.activation_file(slug))

        # A1 stage should be allowed
        assert check_activation_level(slug, "04-fetch-geometry") is True

    def test_update_stage_running_sets_started_at(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        record = update_stage_status(slug, "04-fetch-geometry", StageState.RUNNING)
        assert record.started_at is not None
        assert record.status == "running"

    def test_update_stage_failed_sets_error(self, tmp_project):
        slug = "test-event"
        paths.ensure_event_workspace(slug)

        record = update_stage_status(
            slug, "04-fetch-geometry", StageState.FAILED,
            error="Network timeout"
        )
        assert record.error == "Network timeout"
        assert record.completed_at is not None


# =============================================================================
# II-02: CLI end-to-end workflows
# =============================================================================


class TestCLIWorkflow:
    """Test the full analyst workflow through CLI entry points."""

    def test_list_stages(self, capsys):
        result = cli_main(["list-stages"])
        assert result == 0
        output = capsys.readouterr().out
        assert "00-discover" in output
        assert "09-status" in output

    def test_discover_dry_run(self, capsys):
        result = cli_main(["discover-events", "--hazard", "TC", "--dry-run"])
        assert result == 0
        output = capsys.readouterr().out
        assert "Would discover TC events" in output

    def test_full_workflow_select_and_activate(self, tmp_project, gdacs_rss_xml, capsys):
        """Full workflow: discover -> select -> activate."""
        # 1. Discover events (with mocked GDACS)
        finder = GDACSEventFinder(http_getter=lambda url: gdacs_rss_xml)
        candidates = finder.find_new_events("TC")
        save_candidates(candidates)

        loaded = load_candidates()
        assert len(loaded) >= 1
        sinlaku = next(c for c in loaded if "SINLAKU" in c.event_name)

        # 2. Select event
        result = cli_main(["select-event", "--candidate-id", sinlaku.candidate_id, "--slug", "sinlaku-fsm"])
        assert result == 0

        # Verify workspace created
        assert paths.event_dir("sinlaku-fsm").exists()
        assert paths.event_details_file("sinlaku-fsm").exists()
        assert paths.source_index_file("sinlaku-fsm").exists()

        # Verify event details content
        details = read_schema_json(paths.event_details_file("sinlaku-fsm"))
        assert details["slug"] == "sinlaku-fsm"
        assert details["hazard_type"] == "TC"

        # 3. Activate cell
        result = cli_main(["activate-cell", "sinlaku-fsm", "--level", "A1"])
        assert result == 0

        # Verify activation
        act_data = read_schema_json(paths.activation_file("sinlaku-fsm"))
        assert act_data["activation_level"] == "A1"
        assert act_data["status"] == "active"
        assert "04-fetch-geometry" in act_data["enabled_stages"]

    def test_activate_invalid_level(self, tmp_project, capsys):
        """Activation with invalid level fails."""
        paths.ensure_event_workspace("test-event")
        # Create minimal event details
        write_schema_json(
            SelectedEvent(slug="test-event", candidate_id="X", event_name="T", hazard_type="TC"),
            paths.event_details_file("test-event"),
        )
        result = cli_main(["activate-cell", "test-event", "--level", "X9"])
        assert result == 1
        assert "Invalid level" in capsys.readouterr().err

    def test_activate_without_select_fails(self, tmp_project, capsys):
        """Activation without prior event selection fails."""
        result = cli_main(["activate-cell", "nonexistent", "--level", "A1"])
        assert result == 1
        assert "not found" in capsys.readouterr().err

    def test_select_countries(self, tmp_project, capsys):
        """Country selection writes correct output."""
        # Setup: create workspace and activate
        slug = "test-event"
        paths.ensure_event_workspace(slug)
        write_schema_json(
            SelectedEvent(slug=slug, candidate_id="X", event_name="T", hazard_type="TC"),
            paths.event_details_file(slug),
        )
        write_schema_json(
            ActivationRecord(event_slug=slug, activation_level="A1", status="active",
                             enabled_stages=[s.stage_id for s in STAGES]),
            paths.activation_file(slug),
        )
        # Mark prerequisite stages
        update_stage_status(slug, "02-activate-cell", StageState.COMPLETED)
        update_stage_status(slug, "04-fetch-geometry", StageState.COMPLETED)

        result = cli_main(["select-countries", slug, "--iso3", "FSM,GUM", "--admin-level", "ADM2"])
        assert result == 0

        sel_data = read_schema_json(paths.country_selection_file(slug))
        assert sel_data["selected_countries"] == ["FSM", "GUM"]
        assert sel_data["admin_levels"]["FSM"] == "ADM2"

    def test_status_command(self, tmp_project, capsys):
        """Status command shows event info."""
        slug = "test-event"
        paths.ensure_event_workspace(slug)
        write_schema_json(
            ActivationRecord(event_slug=slug, activation_level="A1", status="active"),
            paths.activation_file(slug),
        )
        update_stage_status(slug, "01-select-event", StageState.COMPLETED)

        result = cli_main(["status", slug])
        assert result == 0
        output = capsys.readouterr().out
        assert "A1" in output
        assert "completed" in output

    def test_status_nonexistent_event(self, tmp_project, capsys):
        result = cli_main(["status", "no-such-event"])
        assert result == 1
        assert "not found" in capsys.readouterr().err

    def test_prepare_baseline_precache(self, tmp_project, capsys):
        """Prepare-baseline in pre-cache mode creates directories."""
        result = cli_main(["prepare-baseline", "--iso3", "FSM,GUM"])
        assert result == 0
        assert paths.baseline_dir("FSM").exists()
        assert paths.baseline_dir("GUM").exists()

    def test_check_baseline_no_selection(self, tmp_project, capsys):
        """Check-baseline without country selection fails."""
        result = cli_main(["check-baseline", "--event", "no-event"])
        assert result == 1

    def test_no_command_shows_help(self, capsys):
        result = cli_main([])
        assert result == 1


# =============================================================================
# II-03: Source index
# =============================================================================


class TestSourceIndex:
    """Test source index write/append behavior."""

    def test_source_record_roundtrip(self):
        record = SourceRecord(
            source_id="rw-report-4200001",
            event_slug="sinlaku-fsm",
            source_type="reliefweb",
            title="Situation Report No. 1",
            publisher="OCHA",
            url="https://reliefweb.int/attachments/sitrep1.pdf",
            file_type="pdf",
            geography=["FSM"],
        )
        d = record.to_dict()
        restored = SourceRecord.from_dict(d)
        assert restored.source_id == "rw-report-4200001"
        assert restored.source_type == "reliefweb"

    def test_source_index_initialized_on_select(self, tmp_project, gdacs_rss_xml):
        """Source index is created when event is selected."""
        finder = GDACSEventFinder(http_getter=lambda url: gdacs_rss_xml)
        candidates = finder.find_new_events("TC")
        save_candidates(candidates)

        sinlaku = next(c for c in load_candidates() if "SINLAKU" in c.event_name)
        cli_main(["select-event", "--candidate-id", sinlaku.candidate_id, "--slug", "sinlaku-fsm"])

        idx_path = paths.source_index_file("sinlaku-fsm")
        assert idx_path.exists()
        data = read_schema_json(idx_path)
        assert data["event_slug"] == "sinlaku-fsm"
        assert "sources" in data


# =============================================================================
# Baseline registry
# =============================================================================


class TestBaselineRegistry:
    """Test baseline dataset registration."""

    def test_register_and_load(self, tmp_project):
        from scripts.initial_impact.baseline.registry import (
            check_baseline_status,
            load_baseline_index,
            register_dataset,
        )

        register_dataset(
            iso3="FSM",
            dataset_id="cod-ab-fsm",
            dataset_type="cod-ab",
            status="available",
            source_url="https://data.humdata.org/dataset/fsm-cod-ab",
        )

        index = load_baseline_index("FSM")
        assert index.iso3 == "FSM"
        assert len(index.datasets) == 1
        assert index.datasets[0]["dataset_type"] == "cod-ab"

        status = check_baseline_status("FSM")
        assert status["cod-ab"] == "available"

    def test_register_updates_existing(self, tmp_project):
        from scripts.initial_impact.baseline.registry import (
            load_baseline_index,
            register_dataset,
        )

        register_dataset("FSM", "cod-ab-fsm", "cod-ab", status="downloading")
        register_dataset("FSM", "cod-ab-fsm", "cod-ab", status="available")

        index = load_baseline_index("FSM")
        assert len(index.datasets) == 1
        assert index.datasets[0]["status"] == "available"


# =============================================================================
# Sprint 2: II-03.02 SDR Download
# =============================================================================


class TestSDRDownload:
    """Test SDR document download and source index management."""

    def test_download_sdr_documents(self, tmp_project):
        from scripts.initial_impact.sdr import download_sdr_documents

        sources = [
            SourceRecord(
                source_id="rw-report-001",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Sitrep 1",
                url="https://example.com/sitrep1.pdf",
                published_at="2026-04-12",
            ),
            SourceRecord(
                source_id="rw-report-002",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Flash Update",
                url="https://example.com/flash1.pdf",
                published_at="2026-04-10",
            ),
        ]

        fake_pdf = b"%PDF-1.4 fake content"

        def mock_getter(url):
            return fake_pdf

        updated, downloaded, skipped, failed = download_sdr_documents(
            "sinlaku-fsm", sources, http_getter=mock_getter
        )

        assert downloaded == 2
        assert skipped == 0
        assert failed == 0
        assert len(updated) == 2
        for s in updated:
            assert s.local_path is not None
            assert s.checksum is not None
            assert s.retrieved_at is not None
            assert Path(s.local_path).exists()

    def test_download_skips_existing(self, tmp_project):
        from scripts.initial_impact.sdr import download_sdr_documents

        # Pre-create the file
        sdr_path = paths.sdr_dir("sinlaku-fsm")
        sdr_path.mkdir(parents=True, exist_ok=True)
        (sdr_path / "2026-04-12_Sitrep_1.pdf").write_bytes(b"existing")

        sources = [
            SourceRecord(
                source_id="rw-report-001",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Sitrep 1",
                url="https://example.com/sitrep1.pdf",
                published_at="2026-04-12",
            ),
        ]

        updated, downloaded, skipped, failed = download_sdr_documents(
            "sinlaku-fsm", sources, http_getter=lambda u: b"data"
        )

        assert downloaded == 0
        assert skipped == 1

    def test_download_handles_failure(self, tmp_project):
        from scripts.initial_impact.sdr import download_sdr_documents

        sources = [
            SourceRecord(
                source_id="rw-report-001",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Broken Report",
                url="https://example.com/broken.pdf",
            ),
        ]

        def failing_getter(url):
            raise ConnectionError("Network error")

        updated, downloaded, skipped, failed = download_sdr_documents(
            "sinlaku-fsm", sources, http_getter=failing_getter
        )

        assert downloaded == 0
        assert failed == 1

    def test_write_sdr_manifest(self, tmp_project):
        from scripts.initial_impact.sdr import write_sdr_manifest
        from scripts.initial_impact.schemas import _read_json

        sources = [
            SourceRecord(
                source_id="rw-001",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Test Report",
            ),
        ]

        manifest_path = write_sdr_manifest("sinlaku-fsm", sources)
        assert manifest_path.exists()

        data = _read_json(manifest_path)
        assert data["schema_version"] == "1.0"
        assert data["event_slug"] == "sinlaku-fsm"
        assert data["report_count"] == 1
        assert len(data["reports"]) == 1

    def test_append_to_source_index_deduplicates(self, tmp_project):
        from scripts.initial_impact.sdr import append_to_source_index
        from scripts.initial_impact.schemas import _read_json

        sources = [
            SourceRecord(
                source_id="rw-001",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Report A",
            ),
            SourceRecord(
                source_id="rw-002",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Report B",
            ),
        ]

        # First append
        idx_path = append_to_source_index("sinlaku-fsm", sources)
        data = _read_json(idx_path)
        assert len(data["sources"]) == 2

        # Second append with overlap
        sources2 = [
            SourceRecord(
                source_id="rw-002",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Report B duplicate",
            ),
            SourceRecord(
                source_id="rw-003",
                event_slug="sinlaku-fsm",
                source_type="reliefweb",
                title="Report C",
            ),
        ]
        append_to_source_index("sinlaku-fsm", sources2)
        data = _read_json(idx_path)
        assert len(data["sources"]) == 3  # no duplicate rw-002

    def test_sdr_download_cli_workflow(self, tmp_project, reliefweb_reports_response):
        """Test download-sdr CLI command with mocked HTTP."""
        # Set up event workspace
        _setup_activated_event(tmp_project, "sinlaku-fsm")

        fake_pdf = b"%PDF-1.4 fake report content"
        call_log = []

        def mock_poster(endpoint, payload):
            return reliefweb_reports_response

        def mock_getter(url):
            call_log.append(url)
            return fake_pdf

        with patch(
            "scripts.initial_impact.providers.reliefweb.ReliefWebProductDiscovery.__init__",
            lambda self: setattr(self, "_http_post", mock_poster),
        ), patch(
            "scripts.initial_impact.sdr._default_download",
            mock_getter,
        ):
            result = cli_main(["download-sdr", "sinlaku-fsm"])

        assert result == 0

        # Verify manifest was written
        manifest = paths.sdr_manifest_file("sinlaku-fsm")
        assert manifest.exists()

        # Verify source index updated
        idx = paths.source_index_file("sinlaku-fsm")
        assert idx.exists()

        # Verify files downloaded
        sdr = paths.sdr_dir("sinlaku-fsm")
        assert sdr.exists()
        pdf_files = list(sdr.glob("*.pdf"))
        assert len(pdf_files) > 0


# =============================================================================
# Sprint 2: II-04.01 / II-04.02 GDACS Hazard Products & KML Parser
# =============================================================================


class TestGDACSHazardProducts:
    """Test GDACS product download and KML geometry parsing."""

    def test_download_gdacs_products(self, tmp_project):
        from scripts.initial_impact.hazard import download_gdacs_products

        def mock_getter(url):
            if "geojson" in url:
                return b'{"type": "FeatureCollection", "features": []}'
            elif "kml" in url:
                return b"<kml>test</kml>"
            elif "cap" in url:
                return b'{"identifier": "test"}'
            else:
                return b'{"event_data": "test"}'

        sources = download_gdacs_products(
            slug="sinlaku-fsm",
            event_id=1001270,
            episode_id=16,
            event_type="TC",
            http_getter=mock_getter,
        )

        assert len(sources) == 4
        for s in sources:
            assert s.source_type == "gdacs"
            assert s.local_path is not None
            assert Path(s.local_path).exists()

        # Check source IDs
        source_ids = {s.source_id for s in sources}
        assert "gdacs-geojson-1001270-16" in source_ids
        assert "gdacs-kml-1001270-16" in source_ids
        assert "gdacs-cap-1001270-16" in source_ids
        assert "gdacs-event_data-1001270-16" in source_ids

    def test_download_handles_partial_failure(self, tmp_project):
        from scripts.initial_impact.hazard import download_gdacs_products

        call_count = 0

        def mock_getter(url):
            nonlocal call_count
            call_count += 1
            if "kml" in url:
                raise ConnectionError("KML download failed")
            return b"data"

        sources = download_gdacs_products(
            slug="sinlaku-fsm",
            event_id=1001270,
            episode_id=16,
            http_getter=mock_getter,
        )

        # Should get 3 out of 4 (KML fails)
        assert len(sources) == 3
        assert all(s.source_id != "gdacs-kml-1001270-16" for s in sources)


class TestKMLParser:
    """Test KML geometry parsing and classification."""

    @pytest.fixture
    def kml_text(self):
        return (FIXTURES_DIR / "gdacs" / "kml_1001270_16.kml").read_text(encoding="utf-8")

    def test_parse_kml_features(self, kml_text):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml(kml_text)

        # We expect: 2 track_points + 1 track_segment + 3 wind_fields + 1 cone + 1 alert_envelope
        # The degenerate polygon should be filtered
        feature_types = [f["feature_type"] for f in features]
        assert feature_types.count("track_point") == 2
        assert feature_types.count("track_segment") == 1
        assert feature_types.count("wind_field") == 3
        assert feature_types.count("cone") == 1
        assert feature_types.count("alert_envelope") == 1

    def test_wind_bands_classified(self, kml_text):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml(kml_text)
        wind_fields = [f for f in features if f["feature_type"] == "wind_field"]

        band_ids = {f.get("band_id") for f in wind_fields}
        assert "wind_34kt" in band_ids
        assert "wind_50kt" in band_ids
        assert "wind_64kt" in band_ids

    def test_degenerate_polygon_filtered(self, kml_text):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml(kml_text)
        names = [f.get("name", "") for f in features]
        assert "Degenerate" not in names

    def test_closed_linestring_becomes_polygon(self, kml_text):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml(kml_text)
        wind34 = [f for f in features if f.get("band_id") == "wind_34kt"]
        assert len(wind34) == 1
        assert wind34[0]["geometry"]["type"] == "Polygon"

    def test_track_point_geometry(self, kml_text):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml(kml_text)
        points = [f for f in features if f["feature_type"] == "track_point"]
        assert len(points) == 2
        assert points[0]["geometry"]["type"] == "Point"
        # First point: 148.5, 7.8
        coords = points[0]["geometry"]["coordinates"]
        assert abs(coords[0] - 148.5) < 0.01
        assert abs(coords[1] - 7.8) < 0.01

    def test_kml_to_hazard_geometry(self, kml_text):
        from scripts.initial_impact.hazard import kml_features_to_hazard_geometry, parse_kml

        features = parse_kml(kml_text)
        geometry = kml_features_to_hazard_geometry(features, "sinlaku-fsm")

        assert geometry.event_slug == "sinlaku-fsm"
        assert geometry.source_provider == "gdacs"
        assert len(geometry.wind_radii) == 3
        assert len(geometry.cones) == 1
        assert len(geometry.alert_polygons) == 1
        assert len(geometry.bbox) == 4

    def test_parse_invalid_kml(self):
        from scripts.initial_impact.hazard import parse_kml

        features = parse_kml("not valid kml at all")
        assert features == []


# =============================================================================
# Sprint 2: II-05.01 ADM0 Country Detection
# =============================================================================


class TestCountryDetection:
    """Test ADM0 candidate country detection from bounding box."""

    def test_detect_fsm_from_bbox(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        # Bbox covering Chuuk/Yap area of FSM
        bbox = [147.0, 6.0, 152.0, 10.0]
        results = detect_countries_from_bbox(bbox)

        iso3_list = [r["iso3"] for r in results]
        assert "FSM" in iso3_list

    def test_detect_multiple_countries(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        # Large bbox covering FSM, PLW, MHL area
        bbox = [130.0, 0.0, 172.0, 15.0]
        results = detect_countries_from_bbox(bbox)

        iso3_list = [r["iso3"] for r in results]
        assert "FSM" in iso3_list
        assert "PLW" in iso3_list
        assert "MHL" in iso3_list
        assert "MNP" in iso3_list

    def test_metadata_hints_added(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        bbox = [147.0, 6.0, 152.0, 10.0]
        results = detect_countries_from_bbox(bbox, extra_iso3=["GUM"])

        iso3_list = [r["iso3"] for r in results]
        assert "GUM" in iso3_list

        # GUM should have event_metadata reason
        gum = [r for r in results if r["iso3"] == "GUM"][0]
        assert "event_metadata" in gum["reasons"]

    def test_metadata_enriches_bbox_match(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        # FSM is in the bbox AND in extra_iso3
        bbox = [147.0, 6.0, 152.0, 10.0]
        results = detect_countries_from_bbox(bbox, extra_iso3=["FSM"])

        fsm = [r for r in results if r["iso3"] == "FSM"][0]
        assert "bbox_intersection" in fsm["reasons"]
        assert "event_metadata" in fsm["reasons"]

    def test_empty_bbox_uses_metadata_only(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        results = detect_countries_from_bbox([], extra_iso3=["FSM", "GUM"])
        assert len(results) == 2
        assert all(r["overlap_type"] == "metadata_hint" for r in results)

    def test_no_intersection(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        # Middle of Atlantic, far from any country in our table
        bbox = [-40.0, 30.0, -35.0, 35.0]
        results = detect_countries_from_bbox(bbox)
        assert len(results) == 0

    def test_overlap_classification(self):
        from scripts.initial_impact.country_detect import detect_countries_from_bbox

        # Very large bbox that contains small island nations
        bbox = [130.0, -1.0, 170.0, 20.0]
        results = detect_countries_from_bbox(bbox)

        # PLW should be fully contained by this bbox
        plw = [r for r in results if r["iso3"] == "PLW"]
        assert len(plw) == 1
        assert plw[0]["overlap_type"] == "country_contained"

    def test_country_detection_in_select_countries_cli(self, tmp_project):
        """Test that select-countries CLI enriches candidates from bbox."""
        _setup_activated_event(tmp_project, "sinlaku-fsm")

        # Mark prerequisite stages as completed
        update_stage_status("sinlaku-fsm", "03-download-sdr", StageState.COMPLETED, message="Done")
        update_stage_status("sinlaku-fsm", "04-fetch-geometry", StageState.COMPLETED, message="Done")

        # Create hazard geometry with bbox
        geom = HazardGeometry(
            event_slug="sinlaku-fsm",
            source_provider="gdacs",
            geometry_type="TC",
            bbox=[145.0, 5.0, 155.0, 12.0],
        )
        write_schema_json(geom, paths.hazard_geometry_file("sinlaku-fsm"))

        result = cli_main(["select-countries", "sinlaku-fsm", "--iso3", "FSM"])
        assert result == 0

        # Read selection and check candidates include auto-detected countries
        from scripts.initial_impact.schemas import _read_json
        sel_data = _read_json(paths.country_selection_file("sinlaku-fsm"))
        selection = CountrySelection.from_dict(sel_data)

        assert "FSM" in selection.selected_countries
        # Candidate countries should include auto-detected ones
        assert len(selection.candidate_countries) >= 1
        # Selection reasons should exist
        assert "FSM" in selection.selection_reasons


# =============================================================================
# Sprint 2: II-06.02 HDX Search Helper
# =============================================================================


class TestHDXSearch:
    """Test HDX dataset search functionality."""

    @pytest.fixture
    def hdx_search_response(self):
        return json.loads(
            (FIXTURES_DIR / "hdx" / "cod_ab_fsm_search.json").read_text(encoding="utf-8")
        )

    def test_search_cod_ab(self, hdx_search_response):
        from scripts.initial_impact.providers.hdx import search_cod_ab

        def mock_getter(url):
            assert "cod-ab-fsm" in url.lower()
            return json.dumps(hdx_search_response)

        datasets = search_cod_ab("FSM", http_getter=mock_getter)

        assert len(datasets) == 1
        ds = datasets[0]
        assert ds["name"] == "cod-ab-fsm"
        assert "OCHA" in ds["organization"]
        assert ds["cod_level"] == "standard"
        assert len(ds["resources"]) == 3

    def test_find_best_resource_prefers_gpkg(self, hdx_search_response):
        from scripts.initial_impact.providers.hdx import find_best_resource, search_cod_ab

        def mock_getter(url):
            return json.dumps(hdx_search_response)

        datasets = search_cod_ab("FSM", http_getter=mock_getter)
        resources = datasets[0]["resources"]

        best = find_best_resource(resources)
        assert best is not None
        assert best["format"] == "gpkg"

    def test_find_best_resource_falls_back(self):
        from scripts.initial_impact.providers.hdx import find_best_resource

        resources = [
            {"format": "csv", "download_url": "https://example.com/data.csv"},
            {"format": "geojson", "download_url": "https://example.com/data.geojson"},
        ]

        best = find_best_resource(resources)
        assert best is not None
        assert best["format"] == "geojson"

    def test_find_best_resource_empty(self):
        from scripts.initial_impact.providers.hdx import find_best_resource

        assert find_best_resource([]) is None

    def test_search_handles_http_error(self):
        from scripts.initial_impact.providers.hdx import search_cod_ab

        def failing_getter(url):
            raise ConnectionError("Network error")

        datasets = search_cod_ab("FSM", http_getter=failing_getter)
        assert datasets == []


# =============================================================================
# Sprint 2: II-06.03 COD-AB Baseline Adapter
# =============================================================================


class TestCODABAdapter:
    """Test COD-AB download and baseline registration."""

    def test_download_cod_ab(self, tmp_project):
        from scripts.initial_impact.baseline.cod_ab import download_cod_ab

        fake_gpkg = b"SQLite format 3\x00fake gpkg content"

        def mock_getter(url):
            return fake_gpkg

        result = download_cod_ab(
            "FSM",
            "https://data.humdata.org/download/fsm.gpkg",
            resource_format="gpkg",
            http_getter=mock_getter,
        )

        assert result is not None
        assert result.exists()
        assert result.name == "cod-ab-fsm.gpkg"

        # Verify baseline registration
        from scripts.initial_impact.baseline.registry import load_baseline_index

        index = load_baseline_index("FSM")
        assert len(index.datasets) == 1
        ds = index.datasets[0]
        assert ds["dataset_id"] == "cod-ab-fsm"
        assert ds["dataset_type"] == "cod-ab"
        assert ds["status"] == "downloaded"
        assert ds["checksum"] is not None

    def test_download_cod_ab_failure(self, tmp_project):
        from scripts.initial_impact.baseline.cod_ab import download_cod_ab

        def failing_getter(url):
            raise ConnectionError("Download failed")

        result = download_cod_ab(
            "FSM",
            "https://data.humdata.org/download/fsm.gpkg",
            http_getter=failing_getter,
        )

        assert result is None

        # Verify failure was registered
        from scripts.initial_impact.baseline.registry import load_baseline_index

        index = load_baseline_index("FSM")
        assert len(index.datasets) == 1
        assert index.datasets[0]["status"] == "failed"

    def test_normalize_cod_ab_metadata(self, tmp_project):
        from scripts.initial_impact.baseline.cod_ab import normalize_cod_ab_metadata

        ds_info = {"name": "cod-ab-fsm", "title": "FSM Boundaries", "url": "https://example.com", "organization": "OCHA"}
        res_info = {"id": "res-001", "format": "gpkg", "download_url": "https://example.com/dl"}

        meta = normalize_cod_ab_metadata("FSM", ds_info, res_info)
        assert meta["iso3"] == "FSM"
        assert meta["dataset_name"] == "cod-ab-fsm"
        assert meta["resource_format"] == "gpkg"
        assert meta["retrieved_at"] is not None

    def test_write_cod_ab_metadata(self, tmp_project):
        from scripts.initial_impact.baseline.cod_ab import write_cod_ab_metadata
        from scripts.initial_impact.schemas import _read_json

        meta = {"iso3": "FSM", "dataset_name": "cod-ab-fsm"}
        meta_path = write_cod_ab_metadata("FSM", meta)

        assert meta_path.exists()
        data = _read_json(meta_path)
        assert data["iso3"] == "FSM"

    def test_detect_admin_fields(self):
        from scripts.initial_impact.baseline.cod_ab import detect_admin_fields

        fields = ["ADM0_EN", "ADM0_PCODE", "ADM1_EN", "ADM1_PCODE", "ADM2_EN", "ADM2_PCODE", "Shape_Area"]

        result = detect_admin_fields(fields, admin_level=1)
        assert result["admin_name"] == "ADM1_EN"
        assert result["admin_pcode"] == "ADM1_PCODE"
        assert result["parent_pcode"] == "ADM0_PCODE"

    def test_detect_admin_fields_level2(self):
        from scripts.initial_impact.baseline.cod_ab import detect_admin_fields

        fields = ["ADM1_PCODE", "ADM2_EN", "ADM2_PCODE", "Shape_Area"]

        result = detect_admin_fields(fields, admin_level=2)
        assert result["admin_name"] == "ADM2_EN"
        assert result["admin_pcode"] == "ADM2_PCODE"
        assert result["parent_pcode"] == "ADM1_PCODE"

    def test_shp_format_becomes_zip(self, tmp_project):
        from scripts.initial_impact.baseline.cod_ab import download_cod_ab

        fake_zip = b"PK\x03\x04fake zip"

        result = download_cod_ab(
            "FSM",
            "https://data.humdata.org/download/fsm.zip",
            resource_format="shp",
            http_getter=lambda u: fake_zip,
        )

        assert result is not None
        assert result.name == "cod-ab-fsm.zip"


# =============================================================================
# Helper: set up an activated event workspace for CLI tests
# =============================================================================


def _setup_activated_event(project_root, slug, level="A1"):
    """Set up a fully activated event workspace for testing."""
    dirs = paths.ensure_event_workspace(slug)

    selected = SelectedEvent(
        slug=slug,
        candidate_id="CAND-TEST123",
        event_name="Tropical Cyclone SINLAKU-26",
        hazard_type="TC",
        iso3_list=["FSM", "GUM"],
        event_date="2026-04-09",
        glide="TC-2026-000050-FSM",
        gdacs_event_id=1001270,
        gdacs_episode_id=16,
        reliefweb_disaster_id="tc-2026-000050-fsm",
        selected_at="2026-04-10T12:00:00+00:00",
    )
    write_schema_json(selected, paths.event_details_file(slug))

    from scripts.initial_impact.schemas import _write_json
    idx_path = paths.source_index_file(slug)
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json({"schema_version": "1.0", "event_slug": slug, "sources": []}, idx_path)

    activation = ActivationRecord(
        event_slug=slug,
        activation_level=level,
        status="active",
        activated_at="2026-04-10T12:00:00+00:00",
        enabled_stages=[s.stage_id for s in STAGES if level in s.activation_levels],
    )
    write_schema_json(activation, paths.activation_file(slug))

    # Mark prerequisite stages as completed
    update_stage_status(slug, "01-select-event", StageState.COMPLETED, message="Selected")
    update_stage_status(slug, "02-activate-cell", StageState.COMPLETED, message="Activated")


# =============================================================================
# Sprint 3: II-06.04 Hazard/Admin Overlay
# =============================================================================


class TestDisjointBands:
    """Test disjoint band construction from overlapping wind radii."""

    def _make_hazard_geometry(self, wind_radii):
        """Helper to build a HazardGeometry with given wind_radii."""
        return HazardGeometry(
            event_slug="test-event",
            source_provider="gdacs",
            geometry_type="TC",
            wind_radii=wind_radii,
            bbox=[147.0, 6.0, 150.0, 10.0],
        )

    def test_build_disjoint_bands_three_nested(self):
        from scripts.initial_impact.overlay import build_disjoint_bands

        # Three nested concentric boxes: 64kt ⊂ 50kt ⊂ 34kt
        wind_radii = [
            {
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [[[147, 6], [150, 6], [150, 10], [147, 10], [147, 6]]],
            },
            {
                "band_id": "wind_50kt",
                "type": "Polygon",
                "coordinates": [[[147.5, 7], [149.5, 7], [149.5, 9], [147.5, 9], [147.5, 7]]],
            },
            {
                "band_id": "wind_64kt",
                "type": "Polygon",
                "coordinates": [[[148, 7.5], [149, 7.5], [149, 8.5], [148, 8.5], [148, 7.5]]],
            },
        ]

        hg = self._make_hazard_geometry(wind_radii)
        disjoint = build_disjoint_bands(hg)

        assert "wind_64kt" in disjoint
        assert "wind_50kt" in disjoint
        assert "wind_34kt" in disjoint

        # 64kt should be the original polygon
        assert not disjoint["wind_64kt"].is_empty

        # 50kt exclusive should NOT contain the 64kt area
        assert not disjoint["wind_50kt"].intersects(disjoint["wind_64kt"]) or \
               disjoint["wind_50kt"].intersection(disjoint["wind_64kt"]).area < 1e-10

        # 34kt exclusive should NOT contain the 50kt or 64kt areas
        from shapely.ops import unary_union
        inner = unary_union([disjoint["wind_64kt"], disjoint["wind_50kt"]])
        overlap = disjoint["wind_34kt"].intersection(inner).area
        assert overlap < 1e-10

    def test_build_disjoint_single_band(self):
        from scripts.initial_impact.overlay import build_disjoint_bands

        wind_radii = [
            {
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [[[147, 6], [150, 6], [150, 10], [147, 10], [147, 6]]],
            },
        ]

        hg = self._make_hazard_geometry(wind_radii)
        disjoint = build_disjoint_bands(hg)

        assert len(disjoint) == 1
        assert "wind_34kt" in disjoint

    def test_build_disjoint_empty_geometry(self):
        from scripts.initial_impact.overlay import build_disjoint_bands

        hg = self._make_hazard_geometry([])
        disjoint = build_disjoint_bands(hg)
        assert disjoint == {}

    def test_build_disjoint_merges_multiple_same_band(self):
        from scripts.initial_impact.overlay import build_disjoint_bands

        # Two separate 34kt polygons
        wind_radii = [
            {
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [[[147, 6], [148, 6], [148, 7], [147, 7], [147, 6]]],
            },
            {
                "band_id": "wind_34kt",
                "type": "Polygon",
                "coordinates": [[[149, 8], [150, 8], [150, 9], [149, 9], [149, 8]]],
            },
        ]

        hg = self._make_hazard_geometry(wind_radii)
        disjoint = build_disjoint_bands(hg)

        assert "wind_34kt" in disjoint
        # Should be a MultiPolygon or union of the two
        assert disjoint["wind_34kt"].area > 0


class TestAdminOverlay:
    """Test admin unit / hazard band intersection."""

    def test_overlay_admin_with_bands(self):
        from shapely.geometry import box
        from scripts.initial_impact.overlay import (
            AdminUnit,
            overlay_admin_with_bands,
        )

        # Create a simple admin unit that partially overlaps the 34kt band
        admin = AdminUnit(
            iso3="FSM",
            admin_level=1,
            admin_name="Chuuk",
            admin_pcode="FSM001",
            parent_pcode="FSM",
            geometry=box(148.0, 7.0, 149.0, 8.0),
        )

        bands = {
            "wind_64kt": box(148.2, 7.2, 148.8, 7.8),
            "wind_50kt": box(148.0, 7.0, 149.0, 8.0).difference(box(148.2, 7.2, 148.8, 7.8)),
            "wind_34kt": box(147.0, 6.0, 150.0, 9.0).difference(box(148.0, 7.0, 149.0, 8.0)),
        }

        records = overlay_admin_with_bands([admin], bands, "sinlaku-fsm")

        assert len(records) == 1
        rec = records[0]
        assert rec.iso3 == "FSM"
        assert rec.admin_pcode == "FSM001"
        assert rec.max_band == "wind_64kt"
        assert "wind_64kt" in rec.area_km2_by_band
        assert "wind_50kt" in rec.area_km2_by_band
        assert all(v > 0 for v in rec.area_km2_by_band.values())

    def test_overlay_no_intersection(self):
        from shapely.geometry import box
        from scripts.initial_impact.overlay import AdminUnit, overlay_admin_with_bands

        # Admin unit far from any band
        admin = AdminUnit(
            iso3="AUS",
            admin_level=1,
            admin_name="Sydney",
            admin_pcode="AUS001",
            parent_pcode="AUS",
            geometry=box(150.0, -34.0, 151.0, -33.0),
        )

        bands = {"wind_34kt": box(147.0, 6.0, 150.0, 9.0)}

        records = overlay_admin_with_bands([admin], bands, "test-event")
        assert len(records) == 0

    def test_overlay_multiple_admin_units(self):
        from shapely.geometry import box
        from scripts.initial_impact.overlay import AdminUnit, overlay_admin_with_bands

        admins = [
            AdminUnit("FSM", 1, "Chuuk", "FSM001", "FSM", box(148.0, 7.0, 149.0, 8.0)),
            AdminUnit("FSM", 1, "Yap", "FSM002", "FSM", box(137.0, 9.0, 138.0, 10.0)),
            AdminUnit("FSM", 1, "Pohnpei", "FSM003", "FSM", box(158.0, 6.5, 159.0, 7.5)),
        ]

        bands = {"wind_34kt": box(147.0, 6.0, 150.0, 9.0)}

        records = overlay_admin_with_bands(admins, bands, "sinlaku-fsm")
        # Only Chuuk overlaps
        assert len(records) == 1
        assert records[0].admin_pcode == "FSM001"


class TestExposureOutput:
    """Test CSV and GeoJSON exposure output writing."""

    def test_write_exposure_csv(self, tmp_project):
        from scripts.initial_impact.overlay import ExposureRecord, write_exposure_csv

        records = [
            ExposureRecord(
                event_slug="sinlaku-fsm",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FSM001",
                parent_pcode="FSM",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 120.5, "wind_50kt": 340.2, "wind_34kt": 890.1},
            ),
            ExposureRecord(
                event_slug="sinlaku-fsm",
                iso3="FSM",
                admin_level=1,
                admin_name="Yap",
                admin_pcode="FSM002",
                parent_pcode="FSM",
                max_band="wind_34kt",
                area_km2_by_band={"wind_34kt": 200.0},
            ),
        ]

        csv_path = write_exposure_csv(records, "sinlaku-fsm")
        assert csv_path.exists()

        import csv as csv_mod
        with open(csv_path, encoding="utf-8") as f:
            reader = csv_mod.DictReader(f)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["admin_pcode"] == "FSM001"
        assert float(rows[0]["area_km2_wind_64kt"]) == 120.5
        assert float(rows[0]["area_km2_total"]) == pytest.approx(1350.8, abs=0.1)
        assert rows[1]["max_band"] == "wind_34kt"
        assert float(rows[1]["area_km2_wind_64kt"]) == 0.0

    def test_write_exposure_geojson(self, tmp_project):
        from shapely.geometry import box
        from scripts.initial_impact.overlay import ExposureRecord, write_exposure_geojson

        records = [
            ExposureRecord(
                event_slug="sinlaku-fsm",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FSM001",
                parent_pcode="FSM",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 120.5},
                intersection_geometries={"wind_64kt": box(148.2, 7.2, 148.8, 7.8)},
            ),
        ]

        geojson_path = write_exposure_geojson(records, "sinlaku-fsm")
        assert geojson_path.exists()

        data = _read_json_helper(geojson_path)
        assert data["type"] == "FeatureCollection"
        assert len(data["features"]) == 1
        feat = data["features"][0]
        assert feat["properties"]["admin_pcode"] == "FSM001"
        assert feat["properties"]["max_band"] == "wind_64kt"
        assert feat["geometry"]["type"] in ("Polygon", "MultiPolygon")

    def test_area_approximation(self):
        from shapely.geometry import box
        from scripts.initial_impact.overlay import _approx_area_km2

        # 1° x 1° box at equator ≈ 12,365 km² (111.32 × 111.32)
        geom = box(0, 0, 1, 1)
        area = _approx_area_km2(geom)
        assert 12000 < area < 12500

        # 1° x 1° box at 60°N ≈ 6,183 km² (111.32 × 55.66)
        geom = box(0, 59.5, 1, 60.5)
        area = _approx_area_km2(geom)
        assert 5500 < area < 6500

    def test_no_double_counting_end_to_end(self, tmp_project):
        """End-to-end test: verify disjoint bands don't double-count area."""
        from shapely.geometry import box
        from scripts.initial_impact.overlay import (
            AdminUnit,
            build_disjoint_bands,
            overlay_admin_with_bands,
            write_exposure_csv,
        )

        # Admin unit fully contained by all three bands
        admin = AdminUnit(
            iso3="FSM", admin_level=1, admin_name="Chuuk",
            admin_pcode="FSM001", parent_pcode="FSM",
            geometry=box(148.0, 7.0, 149.0, 8.0),
        )

        wind_radii = [
            {"band_id": "wind_34kt", "type": "Polygon",
             "coordinates": [[[146, 5], [151, 5], [151, 10], [146, 10], [146, 5]]]},
            {"band_id": "wind_50kt", "type": "Polygon",
             "coordinates": [[[147, 6], [150, 6], [150, 9], [147, 9], [147, 6]]]},
            {"band_id": "wind_64kt", "type": "Polygon",
             "coordinates": [[[147.5, 6.5], [149.5, 6.5], [149.5, 8.5], [147.5, 8.5], [147.5, 6.5]]]},
        ]
        hg = HazardGeometry(
            event_slug="sinlaku-fsm", source_provider="gdacs",
            geometry_type="TC", wind_radii=wind_radii,
        )

        disjoint = build_disjoint_bands(hg)
        records = overlay_admin_with_bands([admin], disjoint, "sinlaku-fsm")

        assert len(records) == 1
        rec = records[0]

        # Sum of exclusive band areas should equal total admin area exposed
        total_exclusive = sum(rec.area_km2_by_band.values())
        from scripts.initial_impact.overlay import _approx_area_km2
        admin_area = _approx_area_km2(admin.geometry)

        # Total exclusive should be very close to admin area (admin is fully inside 34kt)
        assert abs(total_exclusive - admin_area) / admin_area < 0.01

        csv_path = write_exposure_csv(records, "sinlaku-fsm")
        assert csv_path.exists()


# =============================================================================
# Sprint 3: II-07.01 WorldPop Baseline Adapter
# =============================================================================


class TestWorldPopAdapter:
    """Test WorldPop download and baseline registration."""

    def test_build_worldpop_url(self):
        from scripts.initial_impact.baseline.worldpop import build_worldpop_url

        url = build_worldpop_url("FSM", year=2020, constrained=True)
        assert "FSM" in url
        assert "fsm" in url
        assert "2020" in url
        assert "constrained" in url.lower() or "Constrained" in url

    def test_build_worldpop_url_unconstrained(self):
        from scripts.initial_impact.baseline.worldpop import build_worldpop_url

        url = build_worldpop_url("FSM", year=2020, constrained=False)
        assert "FSM" in url
        assert "fsm" in url
        assert "Constrained" not in url

    def test_download_worldpop(self, tmp_project):
        from scripts.initial_impact.baseline.worldpop import download_worldpop

        fake_tif = b"GeoTIFF fake raster data"

        def mock_getter(url):
            return fake_tif

        result = download_worldpop("FSM", year=2020, http_getter=mock_getter)

        assert result is not None
        assert result.exists()
        assert "fsm" in result.name
        assert result.suffix == ".tif"

        # Verify baseline registration
        from scripts.initial_impact.baseline.registry import load_baseline_index

        index = load_baseline_index("FSM")
        wp_datasets = [d for d in index.datasets if d.get("dataset_type") == "worldpop"]
        assert len(wp_datasets) == 1
        assert wp_datasets[0]["status"] == "available"
        assert wp_datasets[0]["checksum"] is not None

    def test_download_worldpop_skips_existing(self, tmp_project):
        from scripts.initial_impact.baseline.worldpop import download_worldpop
        from scripts.initial_impact.paths import worldpop_raw_dir

        # Pre-create the file with new naming convention (includes resolution)
        raw_dir = worldpop_raw_dir("FSM")
        raw_dir.mkdir(parents=True, exist_ok=True)
        existing = raw_dir / "fsm_ppp_2020_constrained_100m.tif"
        existing.write_bytes(b"existing raster")

        call_log = []
        def mock_getter(url):
            call_log.append(url)
            return b"new data"

        result = download_worldpop("FSM", year=2020, http_getter=mock_getter)

        assert result is not None
        assert result.exists()
        assert len(call_log) == 0  # Should not have downloaded

    def test_download_worldpop_fallback_unconstrained(self, tmp_project):
        from scripts.initial_impact.baseline.worldpop import download_worldpop

        call_log = []

        def mock_getter(url):
            call_log.append(url)
            if "constrained" in url.lower() or "Constrained" in url:
                raise ConnectionError("Constrained not available")
            return b"unconstrained raster data"

        # FSM is SIDS: fallback chain is 100m→1km→unconstrained = 3 attempts
        result = download_worldpop("FSM", year=2020, http_getter=mock_getter)

        assert result is not None
        assert result.exists()
        assert "unconstrained" in result.name
        assert len(call_log) == 3  # 100m constrained, 1km constrained, unconstrained

    def test_download_worldpop_total_failure(self, tmp_project):
        from scripts.initial_impact.baseline.worldpop import download_worldpop

        def failing_getter(url):
            raise ConnectionError("Network error")

        result = download_worldpop("FSM", year=2020, http_getter=failing_getter)

        assert result is None

        # Verify failure was registered
        from scripts.initial_impact.baseline.registry import load_baseline_index

        index = load_baseline_index("FSM")
        wp_datasets = [d for d in index.datasets if d.get("dataset_type") == "worldpop"]
        assert len(wp_datasets) == 1
        assert wp_datasets[0]["status"] == "failed"

    def test_get_worldpop_metadata(self):
        from scripts.initial_impact.baseline.worldpop import get_worldpop_metadata

        meta = get_worldpop_metadata("FSM", year=2020)
        assert meta["iso3"] == "FSM"
        assert meta["year"] == 2020
        assert meta["resolution"] == "100m"
        assert meta["crs"] == "EPSG:4326"
        assert meta["nodata_value"] == -99999


# =============================================================================
# Sprint 3: Paths
# =============================================================================


class TestSprint3Paths:
    """Test new path helpers added in Sprint 3."""

    def test_exposure_admin_csv_path(self, tmp_project):
        from scripts.initial_impact.paths import exposure_admin_csv
        p = exposure_admin_csv("sinlaku-fsm")
        assert p.name == "exposure_admin.csv"
        assert "impact" in str(p)

    def test_exposure_admin_geojson_path(self, tmp_project):
        from scripts.initial_impact.paths import exposure_admin_geojson
        p = exposure_admin_geojson("sinlaku-fsm")
        assert p.name == "exposure_admin.geojson"

    def test_worldpop_dir_paths(self, tmp_project):
        from scripts.initial_impact.paths import worldpop_dir, worldpop_raw_dir, worldpop_processed_dir
        assert "worldpop" in str(worldpop_dir("FSM"))
        assert "raw" in str(worldpop_raw_dir("FSM"))
        assert "processed" in str(worldpop_processed_dir("FSM"))


# =============================================================================
# Helper: read JSON (used by new tests)
# =============================================================================


def _read_json_helper(path):
    """Read JSON helper for tests."""
    import json
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# =============================================================================
# SPRINT 4 TESTS: II-07.02, II-08.01, II-08.02, II-08.03, II-09.01
# =============================================================================


class TestPopulationExposure:
    """Tests for II-07.02: Population zonal statistics."""

    def _make_records(self):
        """Helper: create sample ExposureRecords with intersection geometries."""
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box

        # Admin unit covering 1 degree square
        admin_geom_64 = box(150.0, 7.0, 150.5, 7.5)
        admin_geom_50 = box(150.5, 7.0, 151.0, 7.5)
        admin_geom_34 = box(151.0, 7.0, 152.0, 7.5)

        return [
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FM01",
                parent_pcode="",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 100.0, "wind_50kt": 200.0, "wind_34kt": 300.0},
                intersection_geometries={
                    "wind_64kt": admin_geom_64,
                    "wind_50kt": admin_geom_50,
                    "wind_34kt": admin_geom_34,
                },
            ),
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Yap",
                admin_pcode="FM02",
                parent_pcode="",
                max_band="wind_34kt",
                area_km2_by_band={"wind_34kt": 150.0},
                intersection_geometries={
                    "wind_34kt": box(152.0, 7.0, 153.0, 7.5),
                },
            ),
        ]

    def test_compute_population_with_mock_reader(self):
        """Population exposure with mock raster returns expected values."""
        from scripts.initial_impact.population import (
            compute_population_exposure,
            MockRasterReader,
        )

        records = self._make_records()
        mock = MockRasterReader(density=1000.0, source_path="test.tif", year=2020)

        results = compute_population_exposure(
            records, raster_reader=lambda iso3: mock
        )

        assert len(results) == 2
        # First record has all three bands
        r1 = results[0]
        assert r1.admin_pcode == "FM01"
        assert r1.iso3 == "FSM"
        assert "wind_64kt" in r1.population_by_band
        assert "wind_50kt" in r1.population_by_band
        assert "wind_34kt" in r1.population_by_band
        # All populations should be positive
        assert all(v > 0 for v in r1.population_by_band.values())
        # Cumulative should be increasing
        assert r1.population_cumulative["wind_34kt"] >= r1.population_cumulative.get("wind_50kt", 0)
        assert r1.raster_source == "test.tif"
        assert r1.raster_year == 2020

    def test_compute_population_no_raster(self):
        """Population exposure with no raster returns empty results."""
        from scripts.initial_impact.population import compute_population_exposure

        records = self._make_records()
        results = compute_population_exposure(
            records, raster_reader=lambda iso3: None
        )

        assert len(results) == 2
        assert results[0].population_by_band == {}
        assert results[1].population_by_band == {}

    def test_cumulative_calculation(self):
        """Cumulative population sums bands correctly."""
        from scripts.initial_impact.population import (
            compute_population_exposure,
            MockRasterReader,
        )

        records = self._make_records()[:1]  # Just first record
        mock = MockRasterReader(density=10000.0)

        results = compute_population_exposure(records, raster_reader=lambda iso3: mock)

        r = results[0]
        # Cumulative 64kt = just 64kt exclusive
        assert r.population_cumulative["wind_64kt"] == r.population_by_band["wind_64kt"]
        # Cumulative 50kt = 64kt + 50kt
        assert r.population_cumulative["wind_50kt"] == (
            r.population_by_band["wind_64kt"] + r.population_by_band["wind_50kt"]
        )
        # Cumulative 34kt = 64kt + 50kt + 34kt
        assert r.population_cumulative["wind_34kt"] == (
            r.population_by_band["wind_64kt"]
            + r.population_by_band["wind_50kt"]
            + r.population_by_band["wind_34kt"]
        )

    def test_merge_population_into_exposure(self):
        """merge_population_into_exposure produces correct merged rows."""
        from scripts.initial_impact.population import (
            PopulationExposure,
            merge_population_into_exposure,
        )

        records = self._make_records()
        pop_results = [
            PopulationExposure(
                admin_pcode="FM01",
                admin_name="Chuuk",
                iso3="FSM",
                population_by_band={"wind_64kt": 500, "wind_50kt": 1000, "wind_34kt": 2000},
                population_cumulative={"wind_64kt": 500, "wind_50kt": 1500, "wind_34kt": 3500},
                raster_source="worldpop.tif",
                raster_year=2020,
            ),
            PopulationExposure(
                admin_pcode="FM02",
                admin_name="Yap",
                iso3="FSM",
                population_by_band={"wind_34kt": 800},
                population_cumulative={"wind_34kt": 800},
                raster_source="worldpop.tif",
                raster_year=2020,
            ),
        ]

        merged = merge_population_into_exposure(records, pop_results)
        assert len(merged) == 2
        assert merged[0]["population_wind_64kt_exclusive"] == 500
        assert merged[0]["population_wind_50kt_exclusive"] == 1000
        assert merged[0]["population_wind_34kt_exclusive"] == 2000
        assert merged[0]["population_source"] == "worldpop.tif"
        assert merged[1]["population_wind_34kt_exclusive"] == 800


class TestCODPS:
    """Tests for II-08.01: COD-PS adapter."""

    def test_classify_resource_health(self):
        from scripts.initial_impact.baseline.cod_ps import classify_resource
        res = {"name": "Health Facilities FSM", "description": "hospitals and clinics"}
        assert classify_resource(res) == "health"

    def test_classify_resource_education(self):
        from scripts.initial_impact.baseline.cod_ps import classify_resource
        res = {"name": "schools_fsm", "description": "education facilities"}
        assert classify_resource(res) == "education"

    def test_classify_resource_transportation(self):
        from scripts.initial_impact.baseline.cod_ps import classify_resource
        res = {"name": "road_network", "description": "transport infrastructure and airports"}
        assert classify_resource(res) == "transportation"

    def test_classify_resource_unknown(self):
        from scripts.initial_impact.baseline.cod_ps import classify_resource
        res = {"name": "boundaries", "description": "admin boundaries"}
        assert classify_resource(res) is None

    def test_search_cod_ps_with_mock(self):
        """search_cod_ps uses HTTP getter and parses response."""
        from scripts.initial_impact.baseline.cod_ps import search_cod_ps

        mock_response = json.dumps({
            "result": {
                "count": 1,
                "results": [
                    {"name": "cod-ps-fsm", "title": "FSM COD-PS Operational Dataset", "id": "abc123"}
                ]
            }
        })

        results = search_cod_ps("FSM", http_getter=lambda url: mock_response)
        assert len(results) >= 1
        assert results[0]["name"] == "cod-ps-fsm"

    def test_download_cod_ps_with_mock(self, tmp_project):
        """download_cod_ps downloads resources to local directory."""
        from scripts.initial_impact.baseline.cod_ps import download_cod_ps

        resources = [
            {"name": "health_facilities", "download_url": "http://example.com/hf.csv", "format": "csv"},
        ]

        results = download_cod_ps(
            "FSM",
            resources,
            http_getter=lambda url: b"id,name\n1,Hospital A\n",
        )

        assert len(results) == 1
        assert results[0]["status"] == "downloaded"
        assert results[0]["layer"] == "health"
        assert Path(results[0]["local_path"]).exists()


class TestOSMOverpass:
    """Tests for II-08.02: OSM Overpass adapter."""

    def test_query_overpass_success(self):
        """query_overpass returns parsed JSON for valid response."""
        from scripts.initial_impact.baseline.osm import query_overpass

        mock_response = json.dumps({
            "elements": [
                {"type": "node", "id": 1, "lat": 7.5, "lon": 151.8, "tags": {"amenity": "hospital", "name": "Chuuk Hospital"}},
                {"type": "node", "id": 2, "lat": 7.4, "lon": 151.7, "tags": {"amenity": "clinic", "name": "Clinic A"}},
            ]
        })

        result = query_overpass(
            bbox=(7.0, 151.0, 8.0, 152.0),
            layer="health",
            http_poster=lambda q: mock_response,
        )

        assert "elements" in result
        assert len(result["elements"]) == 2

    def test_query_overpass_invalid_layer(self):
        """query_overpass raises ValueError for unknown layer."""
        from scripts.initial_impact.baseline.osm import query_overpass

        with pytest.raises(ValueError, match="Unknown layer"):
            query_overpass((7, 151, 8, 152), "invalid_layer")

    def test_query_all_layers_caching(self, tmp_project):
        """query_all_layers caches results for reuse."""
        from scripts.initial_impact.baseline.osm import query_all_layers

        call_count = [0]

        def mock_poster(query):
            call_count[0] += 1
            return json.dumps({"elements": [{"type": "node", "id": call_count[0], "lat": 7.5, "lon": 151.5, "tags": {}}]})

        slug = "test-tc"
        # Ensure event sources dir exists
        paths.event_sources_dir(slug).mkdir(parents=True, exist_ok=True)

        results = query_all_layers(
            bbox=(7.0, 151.0, 8.0, 152.0),
            slug=slug,
            layers=["health", "education"],
            http_poster=mock_poster,
        )
        assert "health" in results
        assert "education" in results
        first_call_count = call_count[0]

        # Second call should use cache
        results2 = query_all_layers(
            bbox=(7.0, 151.0, 8.0, 152.0),
            slug=slug,
            layers=["health", "education"],
            http_poster=mock_poster,
        )
        assert call_count[0] == first_call_count  # No additional HTTP calls

    def test_extract_features_nodes(self):
        """extract_features converts node elements correctly."""
        from scripts.initial_impact.baseline.osm import extract_features

        elements = [
            {"type": "node", "id": 1, "lat": 7.5, "lon": 151.8, "tags": {"name": "Hospital A"}},
            {"type": "node", "id": 2, "lat": 7.4, "lon": 151.7, "tags": {"name": "Clinic B"}},
        ]

        features = extract_features(elements, "health")
        assert len(features) == 2
        assert features[0]["osm_id"] == 1
        assert features[0]["layer"] == "health"
        assert features[0]["lat"] == 7.5
        assert features[0]["lon"] == 151.8

    def test_extract_features_deduplication(self):
        """extract_features deduplicates elements by id+type."""
        from scripts.initial_impact.baseline.osm import extract_features

        elements = [
            {"type": "node", "id": 1, "lat": 7.5, "lon": 151.8, "tags": {}},
            {"type": "node", "id": 1, "lat": 7.5, "lon": 151.8, "tags": {}},
        ]

        features = extract_features(elements, "health")
        assert len(features) == 1

    def test_bbox_from_hazard_geometry(self):
        """bbox_from_hazard_geometry extracts correct bbox."""
        from scripts.initial_impact.baseline.osm import bbox_from_hazard_geometry

        geom = {
            "wind_radii": [
                {
                    "band_id": "wind_34kt",
                    "type": "Polygon",
                    "coordinates": [[[150.0, 7.0], [153.0, 7.0], [153.0, 9.0], [150.0, 9.0], [150.0, 7.0]]],
                }
            ]
        }

        bbox = bbox_from_hazard_geometry(geom)
        # (south, west, north, east)
        assert bbox[0] == pytest.approx(7.0)   # south
        assert bbox[1] == pytest.approx(150.0) # west
        assert bbox[2] == pytest.approx(9.0)   # north
        assert bbox[3] == pytest.approx(153.0) # east


class TestInfrastructureExposure:
    """Tests for II-08.03: Infrastructure exposure."""

    def test_compute_infra_exposure_points(self):
        """compute_infra_exposure counts point features in bands."""
        from scripts.initial_impact.infrastructure import (
            compute_infra_exposure,
            InfraFeature,
        )
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box

        band_geom = box(150.0, 7.0, 151.0, 8.0)

        records = [
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FM01",
                parent_pcode="",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 100.0},
                intersection_geometries={"wind_64kt": band_geom},
            ),
        ]

        features = [
            InfraFeature(layer="health", name="Hospital A", lat=7.5, lon=150.5),
            InfraFeature(layer="health", name="Hospital B", lat=7.3, lon=150.8),
            InfraFeature(layer="education", name="School A", lat=7.6, lon=150.2),
            InfraFeature(layer="health", name="Outside", lat=10.0, lon=160.0),  # Outside
        ]

        results = compute_infra_exposure(records, features)
        assert len(results) == 1
        r = results[0]
        assert r.facilities_by_band["wind_64kt"]["health"] == 2
        assert r.facilities_by_band["wind_64kt"]["education"] == 1
        assert r.total_facilities["health"] == 2
        assert r.total_facilities["education"] == 1

    def test_compute_infra_exposure_roads(self):
        """compute_infra_exposure computes road km for line features."""
        from scripts.initial_impact.infrastructure import (
            compute_infra_exposure,
            InfraFeature,
        )
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box, LineString

        band_geom = box(150.0, 7.0, 151.0, 8.0)
        road_line = LineString([(150.0, 7.5), (151.0, 7.5)])  # 1 degree E-W

        records = [
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FM01",
                parent_pcode="",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 100.0},
                intersection_geometries={"wind_64kt": band_geom},
            ),
        ]

        features = [
            InfraFeature(layer="roads", name="Main Road", geometry=road_line),
        ]

        results = compute_infra_exposure(records, features)
        assert results[0].road_km_by_band.get("wind_64kt", 0) > 0
        assert results[0].total_road_km > 0

    def test_features_from_osm_elements(self):
        """features_from_osm_elements converts Overpass data to InfraFeatures."""
        from scripts.initial_impact.infrastructure import features_from_osm_elements

        elements_by_layer = {
            "health": [
                {"type": "node", "id": 1, "lat": 7.5, "lon": 151.0, "tags": {"name": "Hospital"}},
            ],
            "roads": [
                {"type": "way", "id": 100, "tags": {"name": "Main Rd"},
                 "geometry": [{"lat": 7.0, "lon": 150.0}, {"lat": 7.5, "lon": 150.5}]},
            ],
        }

        features = features_from_osm_elements(elements_by_layer)
        assert len(features) == 2
        health_feats = [f for f in features if f.layer == "health"]
        road_feats = [f for f in features if f.layer == "roads"]
        assert len(health_feats) == 1
        assert health_feats[0].lat == 7.5
        assert len(road_feats) == 1
        assert road_feats[0].geometry is not None


class TestImpactWriter:
    """Tests for II-09.01: Initial impact result writer."""

    def _make_exposure_records(self):
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box

        return [
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FM01",
                parent_pcode="",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 100.0, "wind_50kt": 200.0},
                intersection_geometries={"wind_64kt": box(150, 7, 151, 8)},
            ),
        ]

    def test_write_initial_impact_basic(self, tmp_project):
        """write_initial_impact creates valid JSON output."""
        from scripts.initial_impact.impact_writer import write_initial_impact

        records = self._make_exposure_records()
        path = write_initial_impact("test-tc", records)

        assert path.exists()
        data = _read_json_helper(path)
        assert data["version"] == "1.1"
        assert data["event_slug"] == "test-tc"
        assert len(data["admin_impacts"]) == 1
        assert data["summary"]["total_admin_units_affected"] == 1
        assert data["summary"]["total_area_km2"] == 300.0

    def test_write_initial_impact_with_population(self, tmp_project):
        """write_initial_impact includes population data when provided."""
        from scripts.initial_impact.impact_writer import write_initial_impact
        from scripts.initial_impact.population import PopulationExposure

        records = self._make_exposure_records()
        pop = [PopulationExposure(
            admin_pcode="FM01",
            admin_name="Chuuk",
            iso3="FSM",
            population_by_band={"wind_64kt": 5000, "wind_50kt": 10000},
            population_cumulative={"wind_64kt": 5000, "wind_50kt": 15000},
            raster_source="worldpop.tif",
            raster_year=2020,
        )]

        path = write_initial_impact("test-tc", records, pop_results=pop)
        data = _read_json_helper(path)

        impact = data["admin_impacts"][0]
        assert impact["population_exclusive"]["wind_64kt"] == 5000
        assert impact["population_cumulative"]["wind_50kt"] == 15000
        assert data["summary"]["total_population_exposed"] == 15000

    def test_write_initial_impact_with_infrastructure(self, tmp_project):
        """write_initial_impact includes infrastructure data."""
        from scripts.initial_impact.impact_writer import write_initial_impact
        from scripts.initial_impact.infrastructure import InfraExposure

        records = self._make_exposure_records()
        infra = [InfraExposure(
            admin_pcode="FM01",
            admin_name="Chuuk",
            iso3="FSM",
            total_facilities={"health": 5, "education": 10},
            total_road_km=25.5,
        )]

        path = write_initial_impact("test-tc", records, infra_results=infra)
        data = _read_json_helper(path)

        impact = data["admin_impacts"][0]
        assert impact["infrastructure"]["health_facilities"] == 5
        assert impact["infrastructure"]["education_facilities"] == 10
        assert impact["infrastructure"]["road_km"] == 25.5
        assert data["summary"]["total_health_facilities"] == 5

    def test_write_full_exposure_csv(self, tmp_project):
        """write_full_exposure_csv creates CSV with all columns."""
        from scripts.initial_impact.impact_writer import write_full_exposure_csv
        from scripts.initial_impact.population import PopulationExposure
        from scripts.initial_impact.infrastructure import InfraExposure
        import csv

        records = self._make_exposure_records()
        pop = [PopulationExposure(
            admin_pcode="FM01", admin_name="Chuuk", iso3="FSM",
            population_by_band={"wind_64kt": 500},
            population_cumulative={"wind_64kt": 500},
        )]
        infra = [InfraExposure(
            admin_pcode="FM01", admin_name="Chuuk", iso3="FSM",
            total_facilities={"health": 3},
            total_road_km=10.0,
        )]

        path = write_full_exposure_csv("test-tc", records, pop_results=pop, infra_results=infra)
        assert path.exists()

        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 1
        assert rows[0]["admin_pcode"] == "FM01"
        assert int(rows[0]["population_wind_64kt_exclusive"]) == 500
        assert int(rows[0]["health_facilities"]) == 3


class TestCLIRunExposure:
    """Tests for CLI run-exposure command."""

    def test_run_exposure_no_overlay(self, tmp_project):
        """run-exposure fails gracefully if overlay hasn't run."""
        # Ensure event dir exists but no exposure CSV
        event_dir = paths.event_dir("test-tc")
        event_dir.mkdir(parents=True, exist_ok=True)

        result = cli_main(["run-exposure", "test-tc"])
        assert result == 1

    def test_run_exposure_with_mock_data(self, tmp_project):
        """run-exposure succeeds with mock overlay + population data."""
        from scripts.initial_impact.schemas import HazardGeometry, _write_json
        from scripts.initial_impact.overlay import (
            write_exposure_csv,
            ExposureRecord,
        )
        from shapely.geometry import box

        slug = "test-tc"

        # Set up hazard geometry
        geom_path = paths.hazard_geometry_file(slug)
        geom_path.parent.mkdir(parents=True, exist_ok=True)
        geom_data = {
            "event_id": "gdacs-tc-1234",
            "event_slug": slug,
            "source_provider": "gdacs",
            "hazard_type": "TC",
            "wind_radii": [
                {
                    "band_id": "wind_64kt",
                    "type": "Polygon",
                    "coordinates": [[[150.0, 7.0], [151.0, 7.0], [151.0, 8.0], [150.0, 8.0], [150.0, 7.0]]],
                },
                {
                    "band_id": "wind_50kt",
                    "type": "Polygon",
                    "coordinates": [[[149.5, 6.5], [151.5, 6.5], [151.5, 8.5], [149.5, 8.5], [149.5, 6.5]]],
                },
            ],
            "track": {"points": []},
        }
        _write_json(geom_data, geom_path)

        # Set up country selection
        sel_path = paths.country_selection_file(slug)
        sel_path.parent.mkdir(parents=True, exist_ok=True)
        _write_json({"event_slug": slug, "selected_countries": ["FSM"]}, sel_path)

        # Write a simple admin boundary GeoJSON
        cod_ab_dir = paths.baseline_dir("FSM") / "cod-ab"
        cod_ab_dir.mkdir(parents=True, exist_ok=True)
        admin_geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ADM1_PCODE": "FM01", "ADM1_EN": "Chuuk", "ISO3": "FSM"},
                    "geometry": {"type": "Polygon", "coordinates": [[[149.5, 6.5], [151.5, 6.5], [151.5, 8.5], [149.5, 8.5], [149.5, 6.5]]]},
                }
            ],
        }
        _write_json(admin_geojson, cod_ab_dir / "admin1.geojson")

        # Write exposure CSV (overlay output)
        exposure_csv = paths.exposure_admin_csv(slug)
        exposure_csv.parent.mkdir(parents=True, exist_ok=True)
        exposure_csv.write_text("event_slug,iso3\ntest-tc,FSM\n", encoding="utf-8")

        # Run with --skip-infrastructure (avoid network calls)
        result = cli_main(["run-exposure", slug, "--skip-infrastructure"])
        assert result == 0

        # Check outputs
        impact_path = paths.event_impact_dir(slug) / "initial_impact.json"
        assert impact_path.exists()
        csv_path = paths.event_impact_dir(slug) / "exposure_full.csv"
        assert csv_path.exists()


# =============================================================================
# SPRINT 6 TESTS: II-09.02, II-09.04, II-10.01
# =============================================================================


class TestConfidenceScoring:
    """Tests for II-09.02: Confidence scoring."""

    def _make_exposure_records(self):
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box

        return [
            ExposureRecord(
                event_slug="test-tc",
                iso3="FSM",
                admin_level=1,
                admin_name="Chuuk",
                admin_pcode="FM01",
                parent_pcode="",
                max_band="wind_64kt",
                area_km2_by_band={"wind_64kt": 100.0, "wind_50kt": 200.0},
                intersection_geometries={"wind_64kt": box(150, 7, 151, 8)},
            ),
        ]

    def test_high_confidence_all_data(self):
        """Full data with observed geometry yields high confidence."""
        from scripts.initial_impact.confidence import compute_confidence
        from scripts.initial_impact.population import PopulationExposure
        from scripts.initial_impact.infrastructure import InfraExposure

        records = self._make_exposure_records()
        pop = [PopulationExposure(
            admin_pcode="FM01", admin_name="Chuuk", iso3="FSM",
            population_by_band={"wind_64kt": 5000, "wind_50kt": 10000},
            population_cumulative={"wind_64kt": 5000, "wind_50kt": 15000},
            raster_source="worldpop_2024.tif", raster_year=2024,
        )]
        infra = [InfraExposure(
            admin_pcode="FM01", admin_name="Chuuk", iso3="FSM",
            total_facilities={"health": 5, "education": 10, "airports": 1},
            total_road_km=25.5,
        )]

        result = compute_confidence(
            records, pop_results=pop, infra_results=infra,
            geometry_mode="observed", has_codps=True,
        )

        assert result.overall == "high"
        assert result.score >= 0.80
        assert len(result.data_gaps) == 0

    def test_low_confidence_no_data(self):
        """No population or infrastructure yields low confidence."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        result = compute_confidence(records)

        assert result.overall == "low"
        assert result.score < 0.45
        assert any("population" in g.lower() for g in result.data_gaps)
        assert any("infrastructure" in g.lower() for g in result.data_gaps)

    def test_medium_confidence_partial(self):
        """Population but no infrastructure yields medium confidence."""
        from scripts.initial_impact.confidence import compute_confidence
        from scripts.initial_impact.population import PopulationExposure

        records = self._make_exposure_records()
        pop = [PopulationExposure(
            admin_pcode="FM01", admin_name="Chuuk", iso3="FSM",
            population_by_band={"wind_64kt": 5000},
            population_cumulative={"wind_64kt": 5000},
            raster_source="worldpop.tif", raster_year=2022,
        )]

        result = compute_confidence(
            records, pop_results=pop,
            geometry_mode="best_track", has_codps=True,
        )

        assert result.overall == "medium"
        assert 0.45 <= result.score < 0.80

    def test_forecast_geometry_gap(self):
        """Forecast geometry flags a data gap."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        result = compute_confidence(records, geometry_mode="forecast")

        assert any("forecast" in g.lower() for g in result.data_gaps)

    def test_source_disagreement_low(self):
        """Ratio near 1.0 yields low source disagreement."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        result = compute_confidence(records, comparison_ratio=1.05)

        assert result.source_disagreement == "low"

    def test_source_disagreement_high(self):
        """Extreme ratio yields high source disagreement."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        result = compute_confidence(records, comparison_ratio=5.0)

        assert result.source_disagreement == "high"
        assert any("disagreement" in g.lower() for g in result.data_gaps)

    def test_to_dict(self):
        """ConfidenceResult.to_dict produces valid structure."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        result = compute_confidence(records, geometry_mode="observed")
        d = result.to_dict()

        assert "overall_confidence" in d
        assert "confidence_score" in d
        assert "factors" in d
        assert "data_gaps" in d
        assert "source_disagreement" in d
        assert isinstance(d["confidence_score"], float)

    def test_sids_codps_gap(self):
        """SIDS countries without COD-PS flag a data gap."""
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()  # iso3="FSM"
        result = compute_confidence(records, has_codps=False)

        assert any("COD-PS" in g for g in result.data_gaps)

    def test_impact_writer_with_confidence(self, tmp_project):
        """write_initial_impact includes confidence when provided."""
        from scripts.initial_impact.impact_writer import write_initial_impact
        from scripts.initial_impact.confidence import compute_confidence

        records = self._make_exposure_records()
        confidence = compute_confidence(records, geometry_mode="observed")

        path = write_initial_impact(
            "test-tc", records,
            confidence_result=confidence.to_dict(),
        )

        data = _read_json_helper(path)
        assert "confidence" in data
        assert data["confidence"]["overall_confidence"] == confidence.overall
        assert data["version"] == "1.1"


class TestGDACSCompare:
    """Tests for II-09.04: GDACS comparison adapter."""

    def test_compare_with_mock_gdacs(self):
        """compare_with_gdacs computes correct comparison metrics."""
        from scripts.initial_impact.gdacs_compare import compare_with_gdacs

        mock_event = json.dumps({
            "properties": {
                "population": {"value": 50000},
                "affectedcountries": [{"iso3": "FSM"}],
                "impacts": [],
            }
        })

        comp = compare_with_gdacs(
            slug="test-tc",
            gdacs_event_id=1234,
            aa_pop_total=45000,
            aa_pop_by_band={"wind_64kt": 10000, "wind_50kt": 35000},
            http_getter=lambda url: mock_event,
        )

        assert comp.gdacs_population_total == 50000
        assert comp.aa_population_total == 45000
        assert comp.ratio_aa_to_gdacs == pytest.approx(0.9, abs=0.01)
        assert comp.absolute_difference == -5000
        assert comp.relative_difference_pct == pytest.approx(-10.0, abs=0.1)

    def test_compare_gdacs_zero_population(self):
        """Handles GDACS returning zero population gracefully."""
        from scripts.initial_impact.gdacs_compare import compare_with_gdacs

        mock_event = json.dumps({
            "properties": {
                "population": 0,
                "impacts": [],
            }
        })

        comp = compare_with_gdacs(
            slug="test-tc",
            gdacs_event_id=1234,
            aa_pop_total=10000,
            http_getter=lambda url: mock_event,
        )

        assert comp.gdacs_population_total == 0
        assert comp.ratio_aa_to_gdacs == 0.0
        assert any("cannot compute ratio" in w.lower() for w in comp.warnings)

    def test_compare_gdacs_fetch_failure(self):
        """Handles GDACS API failure gracefully."""
        from scripts.initial_impact.gdacs_compare import compare_with_gdacs

        def failing_getter(url):
            raise ConnectionError("Network error")

        comp = compare_with_gdacs(
            slug="test-tc",
            gdacs_event_id=9999,
            aa_pop_total=10000,
            http_getter=failing_getter,
        )

        assert comp.gdacs_population_total == 0
        assert any("failed" in w.lower() for w in comp.warnings)

    def test_write_comparison(self, tmp_project):
        """write_comparison produces valid JSON file."""
        from scripts.initial_impact.gdacs_compare import (
            GDACSComparison, write_comparison,
        )

        comp = GDACSComparison(
            event_slug="test-tc",
            gdacs_event_id=1234,
            aa_population_total=45000,
            gdacs_population_total=50000,
            ratio_aa_to_gdacs=0.9,
            absolute_difference=-5000,
            relative_difference_pct=-10.0,
            compared_at="2025-01-01T00:00:00+00:00",
        )

        path = write_comparison("test-tc", comp)
        assert path.exists()

        data = _read_json_helper(path)
        assert data["event_slug"] == "test-tc"
        assert data["aa_cell"]["population_total"] == 45000
        assert data["gdacs"]["population_total"] == 50000
        assert data["comparison"]["ratio_aa_to_gdacs"] == 0.9

    def test_to_dict(self):
        """GDACSComparison.to_dict produces correct structure."""
        from scripts.initial_impact.gdacs_compare import GDACSComparison

        comp = GDACSComparison(
            event_slug="test-tc",
            gdacs_event_id=1234,
            aa_population_total=10000,
            aa_pop_by_band={"wind_64kt": 3000, "wind_50kt": 7000},
            aa_pop_by_country={"FSM": 10000},
            gdacs_population_total=12000,
            ratio_aa_to_gdacs=0.833,
        )

        d = comp.to_dict()
        assert d["aa_cell"]["population_by_band"]["wind_64kt"] == 3000
        assert d["aa_cell"]["population_by_country"]["FSM"] == 10000
        assert d["comparison"]["ratio_aa_to_gdacs"] == 0.833


class TestHistoricalCollector:
    """Tests for II-10.01: Historical TC collector."""

    def _make_mock_event_list(self):
        return json.dumps({
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "eventid": 1001,
                        "episodeid": 16,
                        "name": "TC Test",
                        "eventtype": "TC",
                        "country": "Federated States of Micronesia",
                        "iso3": "FSM",
                        "alertlevel": "Orange",
                        "severity": {"value": 120},
                        "fromdate": "2024-01-01",
                        "todate": "2024-01-05",
                        "population": {"value": 25000},
                    },
                    "geometry": {"type": "Point", "coordinates": [151.5, 7.5]},
                },
            ],
        })

    def _make_mock_event_data(self):
        return json.dumps({
            "properties": {
                "population": {"value": 25000},
                "impacts": [],
            },
        })

    def _make_mock_getter(self):
        event_list = self._make_mock_event_list()
        event_data = self._make_mock_event_data()
        geometry = json.dumps({"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [151, 7]}}]})

        def getter(url):
            if "geteventlist" in url:
                return event_list
            elif "geteventdata" in url:
                return event_data
            elif "getepisodedata" in url:
                return event_data
            elif "getgeometry" in url or "geojson" in url:
                return geometry
            else:
                raise Exception(f"Unexpected URL: {url}")

        return getter

    def test_collect_events(self, tmp_path):
        """collect_historical_events fetches and stores events."""
        from scripts.initial_impact.historical import collect_historical_events

        getter = self._make_mock_getter()
        results = collect_historical_events(
            from_date="2024-01-01",
            to_date="2024-12-31",
            output_dir=tmp_path / "historical",
            http_getter=getter,
            delay=0,
        )

        assert len(results) == 1
        assert results[0]["event_id"] == 1001
        assert results[0]["status"] == "collected"
        assert results[0]["has_geometry"] is True

        # Check index file
        index_path = tmp_path / "historical" / "historical_events.json"
        assert index_path.exists()
        index = _read_json_helper(index_path)
        assert index["total_events"] == 1

    def test_collect_events_writes_event_files(self, tmp_path):
        """collect_historical_events creates per-event directories."""
        from scripts.initial_impact.historical import collect_historical_events

        getter = self._make_mock_getter()
        collect_historical_events(
            from_date="2024-01-01",
            to_date="2024-12-31",
            output_dir=tmp_path / "historical",
            http_getter=getter,
            delay=0,
        )

        event_dir = tmp_path / "historical" / "1001"
        assert event_dir.exists()
        assert (event_dir / "event.json").exists()
        assert (event_dir / "geometry.geojson").exists()

    def test_pacific_filter(self):
        """_filter_pacific correctly filters by bbox."""
        from scripts.initial_impact.historical import _filter_pacific

        events = [
            {"latitude": 7.5, "longitude": 151.5, "event_id": 1},  # Pacific
            {"latitude": 35.0, "longitude": -80.0, "event_id": 2},  # Atlantic
            {"latitude": 7.5, "longitude": -170.0, "event_id": 3},  # Pacific (neg lon)
        ]

        filtered = _filter_pacific(events)
        ids = {e["event_id"] for e in filtered}
        assert 1 in ids
        assert 2 not in ids
        assert 3 in ids  # -170 + 360 = 190, within 120-230

    def test_collect_with_api_failure(self, tmp_path):
        """collect_historical_events returns empty list on API failure."""
        from scripts.initial_impact.historical import collect_historical_events

        def failing_getter(url):
            raise ConnectionError("Network error")

        results = collect_historical_events(
            from_date="2024-01-01",
            to_date="2024-12-31",
            output_dir=tmp_path / "historical",
            http_getter=failing_getter,
            delay=0,
        )

        assert results == []

    def test_event_list_parsing(self):
        """_fetch_event_list parses GDACS response correctly."""
        from scripts.initial_impact.historical import _fetch_event_list

        mock = self._make_mock_event_list()
        events = _fetch_event_list("2024-01-01", "2024-12-31", lambda url: mock)

        assert len(events) == 1
        assert events[0]["event_id"] == 1001
        assert events[0]["episode_id"] == 16
        assert events[0]["event_name"] == "TC Test"


# =============================================================================
# SPRINT 7 TESTS: II-07.03, II-09.03, II-10.03
# =============================================================================


class TestBuildingExposure:
    """Tests for II-07.03: Building count exposure."""

    def _make_exposure_record(self, pcode="AD01", iso3="FSM", band="wind_64kt"):
        from scripts.initial_impact.overlay import ExposureRecord
        from shapely.geometry import box

        geom = box(151.0, 7.0, 152.0, 8.0)
        return ExposureRecord(
            event_slug="test-event",
            iso3=iso3,
            admin_level=1,
            admin_name="Test Admin",
            admin_pcode=pcode,
            parent_pcode="",
            max_band=band,
            area_km2_by_band={band: 100.0},
            intersection_geometries={band: geom},
            source_flags="test",
            confidence="medium",
        )

    def test_compute_with_mock_raster(self):
        """compute_building_exposure returns per-band building counts."""
        from scripts.initial_impact.buildings import (
            BuildingExposure,
            compute_building_exposure,
        )

        class MockRaster:
            source_path = "mock://buildings"
            def zonal_sum(self, geom):
                return 500.0
            def close(self):
                pass

        records = [self._make_exposure_record()]
        results = compute_building_exposure(records, raster_reader=lambda iso3: MockRaster())

        assert len(results) == 1
        assert results[0].admin_pcode == "AD01"
        assert results[0].buildings_by_band["wind_64kt"] == 500
        assert results[0].buildings_total == 500

    def test_compute_no_raster(self):
        """compute_building_exposure gracefully handles missing raster."""
        from scripts.initial_impact.buildings import compute_building_exposure

        records = [self._make_exposure_record()]
        results = compute_building_exposure(records, raster_reader=lambda iso3: None)

        assert len(results) == 1
        assert results[0].buildings_total == 0
        assert results[0].buildings_by_band == {}

    def test_compute_multiple_iso3(self):
        """compute_building_exposure groups by ISO3."""
        from scripts.initial_impact.buildings import compute_building_exposure

        class MockRaster:
            source_path = "mock://buildings"
            def zonal_sum(self, geom):
                return 100.0
            def close(self):
                pass

        records = [
            self._make_exposure_record(pcode="AD01", iso3="FSM"),
            self._make_exposure_record(pcode="AD02", iso3="MHL"),
        ]
        results = compute_building_exposure(records, raster_reader=lambda iso3: MockRaster())

        assert len(results) == 2
        iso3s = {r.iso3 for r in results}
        assert iso3s == {"FSM", "MHL"}

    def test_build_url(self):
        """build_buildings_url produces correct WorldPop URL."""
        from scripts.initial_impact.buildings import build_buildings_url

        url = build_buildings_url("FSM")
        assert "FSM" in url
        assert "fsm" in url
        assert "buildings_count_PIB" in url

    def test_dataclass_fields(self):
        """BuildingExposure has expected fields and defaults."""
        from scripts.initial_impact.buildings import BuildingExposure

        b = BuildingExposure(admin_pcode="P1", admin_name="Test", iso3="FSM")
        assert b.buildings_total == 0
        assert b.buildings_by_band == {}
        assert b.raster_source == ""

    def test_writer_includes_buildings(self, tmp_project):
        """write_initial_impact includes building data in output JSON."""
        from scripts.initial_impact.buildings import BuildingExposure
        from scripts.initial_impact.impact_writer import write_initial_impact

        records = [self._make_exposure_record()]
        building_results = [
            BuildingExposure(
                admin_pcode="AD01",
                admin_name="Test Admin",
                iso3="FSM",
                buildings_by_band={"wind_64kt": 250},
                buildings_total=250,
                raster_source="mock://buildings",
            )
        ]

        path = write_initial_impact(
            "test-event", records, building_results=building_results,
        )

        data = _read_json_helper(path)
        assert data["summary"]["total_buildings_exposed"] == 250

        admin = data["admin_impacts"][0]
        assert admin["buildings_total"] == 250
        assert admin["buildings_by_band"]["wind_64kt"] == 250

    def test_csv_includes_buildings(self, tmp_project):
        """write_full_exposure_csv includes building columns."""
        import csv
        from scripts.initial_impact.buildings import BuildingExposure
        from scripts.initial_impact.impact_writer import write_full_exposure_csv

        records = [self._make_exposure_record()]
        building_results = [
            BuildingExposure(
                admin_pcode="AD01",
                admin_name="Test Admin",
                iso3="FSM",
                buildings_by_band={"wind_64kt": 300},
                buildings_total=300,
                raster_source="mock://buildings",
            )
        ]

        path = write_full_exposure_csv(
            "test-event", records, building_results=building_results,
        )

        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 1
        assert rows[0]["buildings_wind_64kt"] == "300"
        assert rows[0]["buildings_total"] == "300"


class TestMapOutput:
    """Tests for II-09.03: Map output generation."""

    def test_generate_map_no_data(self, tmp_project):
        """generate_impact_map returns None when no impact data exists."""
        from scripts.initial_impact.map_output import generate_impact_map

        result = generate_impact_map("nonexistent-event")
        assert result is None

    def test_generate_map_with_data(self, tmp_project):
        """generate_impact_map produces PNG from impact data."""
        try:
            import matplotlib
        except ImportError:
            pytest.skip("matplotlib not installed")

        from scripts.initial_impact.map_output import generate_impact_map

        impact_data = {
            "version": "1.1",
            "event": {"event_name": "TC Test Storm"},
            "generated_at": "2025-01-01T00:00:00Z",
            "summary": {
                "total_admin_units_affected": 1,
                "total_population_exposed": 5000,
            },
            "confidence": {"overall_confidence": "medium"},
            "admin_impacts": [
                {
                    "admin_pcode": "AD01",
                    "admin_name": "Test",
                    "max_band": "wind_64kt",
                    "population_total": 5000,
                }
            ],
        }

        out_path = tmp_project / "test_map.png"
        result = generate_impact_map(
            "test-event",
            impact_data=impact_data,
            hazard_data=None,
            output_path=out_path,
        )

        assert result is not None
        assert result.exists()
        assert result.suffix == ".png"

    def test_generate_map_with_wind_radii(self, tmp_project):
        """generate_impact_map renders wind radii from hazard data."""
        try:
            import matplotlib
            from shapely.geometry import box
        except ImportError:
            pytest.skip("matplotlib or shapely not installed")

        from scripts.initial_impact.map_output import generate_impact_map

        impact_data = {
            "version": "1.1",
            "event": {"event_name": "TC Test"},
            "generated_at": "2025-01-01T00:00:00Z",
            "summary": {"total_admin_units_affected": 0, "total_population_exposed": 0},
            "confidence": {},
            "admin_impacts": [],
        }

        hazard_data = {
            "wind_radii": [
                {
                    "band_id": "wind_64kt",
                    "type": "Polygon",
                    "coordinates": [[[151, 7], [152, 7], [152, 8], [151, 8], [151, 7]]],
                }
            ],
            "track": {
                "points": [
                    {"longitude": 151.0, "latitude": 7.0},
                    {"longitude": 152.0, "latitude": 8.0},
                ]
            },
        }

        out_path = tmp_project / "map_with_radii.png"
        result = generate_impact_map(
            "test-event",
            impact_data=impact_data,
            hazard_data=hazard_data,
            output_path=out_path,
            title="Test Map Title",
        )

        assert result is not None
        assert result.exists()

    def test_band_colors_defined(self):
        """BAND_COLORS has entries for all three wind bands."""
        from scripts.initial_impact.map_output import BAND_COLORS

        assert "wind_64kt" in BAND_COLORS
        assert "wind_50kt" in BAND_COLORS
        assert "wind_34kt" in BAND_COLORS

    def test_cli_make_map_command_exists(self):
        """CLI make-map subcommand is registered."""
        from scripts.initial_impact.cli import main as cli_main

        # --help should mention make-map
        with pytest.raises(SystemExit) as exc_info:
            cli_main(["make-map", "--help"])
        assert exc_info.value.code == 0


class TestCalibration:
    """Tests for II-10.03: Confidence calibration."""

    def test_compute_calibration_no_data(self, tmp_path):
        """compute_calibration returns defaults when no historical data."""
        from scripts.initial_impact.calibration import compute_calibration

        result = compute_calibration(historical_dir=tmp_path)
        assert result.calibration_factor == 1.0
        assert result.event_count == 0

    def test_compute_calibration_insufficient_data(self, tmp_path):
        """compute_calibration with < 3 events uses factor 1.0."""
        from scripts.initial_impact.calibration import compute_calibration

        # Create historical index with 2 events
        hist_dir = tmp_path / "historical"
        hist_dir.mkdir()

        events = []
        for i, ratio in enumerate([1.2, 0.9]):
            event_id = str(1000 + i)
            event_dir = hist_dir / event_id
            event_dir.mkdir()

            comp = {"ratio_aa_to_gdacs": ratio}
            with open(event_dir / "source_comparison.json", "w") as f:
                json.dump(comp, f)

            events.append({"event_id": int(event_id), "status": "collected"})

        index = {"events": events, "total_events": len(events)}
        with open(hist_dir / "historical_events.json", "w") as f:
            json.dump(index, f)

        result = compute_calibration(historical_dir=hist_dir)
        assert result.calibration_factor == 1.0
        assert result.event_count == 2

    def test_compute_calibration_sufficient_data(self, tmp_path):
        """compute_calibration with >= 3 events computes factor."""
        from scripts.initial_impact.calibration import compute_calibration

        hist_dir = tmp_path / "historical"
        hist_dir.mkdir()

        ratios = [1.5, 1.2, 1.8]  # A&A overestimates
        events = []
        for i, ratio in enumerate(ratios):
            event_id = str(1000 + i)
            event_dir = hist_dir / event_id
            event_dir.mkdir()

            comp = {"ratio_aa_to_gdacs": ratio}
            with open(event_dir / "source_comparison.json", "w") as f:
                json.dump(comp, f)

            events.append({"event_id": int(event_id), "status": "collected"})

        index = {"events": events, "total_events": len(events)}
        with open(hist_dir / "historical_events.json", "w") as f:
            json.dump(index, f)

        result = compute_calibration(historical_dir=hist_dir)
        assert result.event_count == 3
        assert result.calibration_factor < 1.0  # Should shrink since ratio > 1
        assert result.geometric_mean_ratio > 1.0

    def test_geometric_mean(self):
        """_geometric_mean computes correctly."""
        from scripts.initial_impact.calibration import _geometric_mean
        import math

        assert _geometric_mean([1.0, 1.0, 1.0]) == pytest.approx(1.0)
        assert _geometric_mean([2.0, 8.0]) == pytest.approx(4.0)
        assert _geometric_mean([]) == 1.0

    def test_write_and_load_calibration(self, tmp_path):
        """write_calibration and load_calibration round-trip."""
        from scripts.initial_impact.calibration import (
            CalibrationResult,
            write_calibration,
            load_calibration,
        )

        original = CalibrationResult(
            calibration_factor=0.75,
            geometric_mean_ratio=1.333,
            event_count=5,
            ratios=[1.2, 1.4, 1.5, 1.1, 1.6],
            note="Test calibration",
            category_factors={"sids": 0.8},
            generated_at="2025-01-01T00:00:00Z",
        )

        path = write_calibration(original, output_dir=tmp_path)
        assert path.exists()

        loaded = load_calibration(calibration_dir=tmp_path)
        assert loaded is not None
        assert loaded.calibration_factor == 0.75
        assert loaded.event_count == 5
        assert loaded.category_factors["sids"] == 0.8

    def test_apply_calibration_to_confidence(self):
        """apply_calibration_to_confidence adjusts score based on factor."""
        from scripts.initial_impact.calibration import apply_calibration_to_confidence

        # Perfect calibration — no change
        assert apply_calibration_to_confidence(0.8, 1.0) == 0.8

        # Factor < 1 (bias present) — should reduce confidence
        adjusted = apply_calibration_to_confidence(0.8, 0.6)
        assert adjusted < 0.8

        # Factor far from 1 — larger penalty
        adjusted_far = apply_calibration_to_confidence(0.8, 0.5)
        adjusted_close = apply_calibration_to_confidence(0.8, 0.9)
        assert adjusted_far < adjusted_close

    def test_to_dict(self):
        """CalibrationResult.to_dict produces expected structure."""
        from scripts.initial_impact.calibration import CalibrationResult

        result = CalibrationResult(
            calibration_factor=0.667,
            geometric_mean_ratio=1.5,
            event_count=4,
            ratios=[1.2, 1.5, 1.8, 1.4],
        )
        d = result.to_dict()
        assert d["calibration_factor"] == 0.667
        assert d["event_count"] == 4
        assert len(d["ratios"]) == 4

    def test_cli_calibrate_command_exists(self):
        """CLI calibrate subcommand is registered."""
        from scripts.initial_impact.cli import main as cli_main

        with pytest.raises(SystemExit) as exc_info:
            cli_main(["calibrate", "--help"])
        assert exc_info.value.code == 0

    def test_sids_category_factor(self, tmp_path):
        """compute_calibration produces SIDS-specific factor when enough data."""
        from scripts.initial_impact.calibration import compute_calibration

        hist_dir = tmp_path / "historical"
        hist_dir.mkdir()

        # 4 SIDS events
        events = []
        for i, ratio in enumerate([1.3, 1.5, 1.4, 1.6]):
            event_id = str(1000 + i)
            event_dir = hist_dir / event_id
            event_dir.mkdir()

            comp = {"ratio_aa_to_gdacs": ratio}
            with open(event_dir / "source_comparison.json", "w") as f:
                json.dump(comp, f)

            events.append({
                "event_id": int(event_id),
                "status": "collected",
                "countries": ["FSM"],  # SIDS
            })

        index = {"events": events, "total_events": len(events)}
        with open(hist_dir / "historical_events.json", "w") as f:
            json.dump(index, f)

        result = compute_calibration(historical_dir=hist_dir)
        assert "sids" in result.category_factors
        assert result.category_factors["sids"] < 1.0


# ─── Sprint 8: CHD Adapter ──────────────────────────────────────────────


class TestCHDAdapter:
    """Tests for the OCHA CHD exposure adapter."""

    def test_parse_record(self):
        from scripts.initial_impact.providers.chd import _parse_record

        item = {
            "event_id": "1000123",
            "episode_id": "1",
            "sid": "WP012024",
            "atcf_id": "WP01",
            "storm_id": "2024001",
            "name": "MAILA",
            "season": "2024",
            "from_date": "2024-01-15",
            "iso3": "FSM",
            "country_name": "Micronesia",
            "adm1_name": "Chuuk",
            "fips_admin": "FM02",
            "gmi_admin": "FM-TRK",
            "pop_34kt_adam": "5000",
            "pop_50kt_adam": "2000",
            "pop_64kt_adam": "500",
            "pop_34kt_gdacs": "4500",
            "pop_50kt_gdacs": "1800",
            "pop_64kt_gdacs": "400",
            "pop_34kt_chd": "4800",
            "pop_50kt_chd": "1900",
            "pop_64kt_chd": "450",
        }
        rec = _parse_record(item)
        assert rec.event_id == 1000123
        assert rec.name == "MAILA"
        assert rec.iso3 == "FSM"
        assert rec.pop_34kt_adam == 5000
        assert rec.pop_64kt_gdacs == 400
        assert rec.has_adam is True
        assert rec.has_gdacs is True
        assert rec.has_chd is True
        assert rec.max_population == 5000

    def test_parse_record_with_nulls(self):
        from scripts.initial_impact.providers.chd import _parse_record

        item = {
            "event_id": "1000123",
            "episode_id": "1",
            "sid": "",
            "atcf_id": "",
            "storm_id": "",
            "name": "TEST",
            "season": "2024",
            "from_date": "2024-06-01",
            "iso3": "PHL",
            "country_name": "Philippines",
            "adm1_name": "",
            "fips_admin": "",
            "gmi_admin": "",
            "pop_34kt_adam": None,
            "pop_50kt_adam": None,
            "pop_64kt_adam": None,
            "pop_34kt_gdacs": "1000",
            "pop_50kt_gdacs": None,
            "pop_64kt_gdacs": None,
            "pop_34kt_chd": None,
            "pop_50kt_chd": None,
            "pop_64kt_chd": None,
        }
        rec = _parse_record(item)
        assert rec.has_adam is False
        assert rec.has_gdacs is True
        assert rec.has_chd is False
        assert rec.pop_34kt_gdacs == 1000
        assert rec.pop_50kt_gdacs is None

    def test_lookup_storm_filters(self):
        from scripts.initial_impact.providers.chd import (
            CHDExposureRecord,
            lookup_storm,
        )

        records = [
            CHDExposureRecord(
                event_id=100, episode_id=1, sid="WP01", atcf_id="",
                storm_id="", name="ALPHA", season=2024,
                from_date="2024-01-01", iso3="FSM", country_name="Micronesia",
            ),
            CHDExposureRecord(
                event_id=200, episode_id=2, sid="WP02", atcf_id="",
                storm_id="", name="BETA", season=2024,
                from_date="2024-02-01", iso3="PHL", country_name="Philippines",
            ),
        ]

        # Filter by event_id
        result = lookup_storm(
            event_id=100, sid=None, name=None, season=None, iso3=None,
            records=records, http_getter=None,
        )
        assert len(result) == 1
        assert result[0].name == "ALPHA"

        # Filter by name
        result = lookup_storm(
            event_id=None, sid=None, name="BETA", season=None, iso3=None,
            records=records, http_getter=None,
        )
        assert len(result) == 1
        assert result[0].iso3 == "PHL"

    def test_storm_summary(self):
        from scripts.initial_impact.providers.chd import CHDExposureRecord, CHDStormSummary

        records = [
            CHDExposureRecord(
                event_id=100, episode_id=1, sid="WP01", atcf_id="",
                storm_id="", name="ALPHA", season=2024,
                from_date="2024-01-01", iso3="FSM", country_name="Micronesia",
                pop_34kt_adam=5000, pop_34kt_gdacs=4500,
            ),
            CHDExposureRecord(
                event_id=100, episode_id=1, sid="WP01", atcf_id="",
                storm_id="", name="ALPHA", season=2024,
                from_date="2024-01-01", iso3="PHL", country_name="Philippines",
                pop_34kt_chd=10000,
            ),
        ]

        summary = CHDStormSummary(country_records=records, admin1_records=[])
        assert len(summary.countries_affected) == 2
        assert "adam" in summary.sources_available
        assert "gdacs" in summary.sources_available
        assert "chd" in summary.sources_available

    def test_write_chd_comparison(self, tmp_path):
        from scripts.initial_impact.providers.chd import CHDExposureRecord, CHDStormSummary, write_chd_comparison

        records = [
            CHDExposureRecord(
                event_id=100, episode_id=1, sid="WP01", atcf_id="",
                storm_id="", name="ALPHA", season=2024,
                from_date="2024-01-01", iso3="FSM", country_name="Micronesia",
                pop_34kt_adam=5000,
            ),
        ]
        summary = CHDStormSummary(country_records=records, admin1_records=[])
        out = write_chd_comparison("test-storm", summary, output_dir=tmp_path)
        assert out.exists()
        data = json.loads(out.read_text())
        assert data["source"] == "ocha_chd_harmonisation_dashboard"
        assert len(data["countries_affected"]) == 1


# ─── Sprint 8: IBTrACS Adapter ──────────────────────────────────────────


class TestIBTrACSAdapter:
    """Tests for the IBTrACS historical best-track adapter."""

    SAMPLE_CSV = """SID,SEASON,NUMBER,BASIN,SUBBASIN,NAME,ISO_TIME,NATURE,LAT,LON,WMO_WIND,WMO_PRES,USA_WIND,USA_SSHS,DIST2LAND,LANDFALL,USA_ATCF_ID
,,,,,,,,,,,,,,,
WP012024,2024,01,WP, ,MAILA,2024-01-15 00:00:00,TS,10.5,140.2,45,990,50,-1,200,0,WP012024
WP012024,2024,01,WP, ,MAILA,2024-01-15 06:00:00,TS,11.0,139.5,55,985,60,0,150,0,WP012024
WP012024,2024,01,WP, ,MAILA,2024-01-15 12:00:00,TY,11.5,138.8,75,970,80,1,100,1,WP012024
WP022024,2024,02,WP, ,BETA,2024-02-01 00:00:00,TS,8.0,150.0,35,1000,40,-1,300,0,WP022024
"""

    def test_parse_csv(self):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        assert len(storms) == 2

        maila = storms[0]
        assert maila.sid == "WP012024"
        assert maila.name == "MAILA"
        assert maila.season == 2024
        assert maila.basin == "WP"
        assert len(maila.track) == 3

    def test_storm_properties(self):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        maila = storms[0]
        assert maila.max_wind_kt == 75.0  # wmo_wind max
        assert maila.min_pressure_mb == 970.0
        assert maila.max_sshs_category == 1
        assert maila.made_landfall is True
        assert maila.start_date == "2024-01-15 00:00:00"
        assert maila.end_date == "2024-01-15 12:00:00"

    def test_track_as_geojson(self):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        maila = storms[0]
        geojson = maila.track_as_geojson
        assert geojson["type"] == "LineString"
        assert len(geojson["coordinates"]) == 3
        assert geojson["coordinates"][0] == [140.2, 10.5]

    def test_filter_by_name(self):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        filtered = [s for s in storms if s.name.upper() == "BETA"]
        assert len(filtered) == 1
        assert filtered[0].sid == "WP022024"

    def test_write_ibtracs_data(self, tmp_path):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv, write_ibtracs_data

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        out = write_ibtracs_data("test-storm", storms[0], output_dir=tmp_path)
        assert out.exists()
        data = json.loads(out.read_text())
        assert data["source"] == "ibtracs_v04r01"
        assert data["sid"] == "WP012024"
        assert len(data["track"]) == 3

    def test_storm_to_dict(self):
        from scripts.initial_impact.providers.ibtracs import _parse_ibtracs_csv

        storms = _parse_ibtracs_csv(self.SAMPLE_CSV)
        d = storms[0].to_dict()
        assert d["sid"] == "WP012024"
        assert d["name"] == "MAILA"
        assert "track" in d
        assert d["track_points"] == 3


# ─── Sprint 8: JTWC/ATCF Provider ──────────────────────────────────────


class TestJTWCProvider:
    """Tests for the JTWC/ATCF provider module."""

    # Sample ATCF b-deck data (simplified)
    SAMPLE_ATCF = """\
WP, 01, 2024011500,   , BEST,   0, 105N, 1402E,  45,  990, TS,  34, NEQ,  100,   80,   60,   70,
WP, 01, 2024011500,   , BEST,   0, 105N, 1402E,  45,  990, TS,  50, NEQ,   50,   40,   30,   35,
WP, 01, 2024011506,   , BEST,   0, 110N, 1395E,  55,  985, TS,  34, NEQ,  120,  100,   80,   90,
WP, 01, 2024011512,   , BEST,   0, 115N, 1388E,  75,  970, TY,  34, NEQ,  150,  130,  100,  110,
WP, 01, 2024011512,   , BEST,   0, 115N, 1388E,  75,  970, TY,  50, NEQ,   80,   70,   50,   60,
WP, 01, 2024011512,   , BEST,   0, 115N, 1388E,  75,  970, TY,  64, NEQ,   40,   35,   25,   30,
"""

    def test_parse_atcf_basic(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        assert storm is not None
        assert storm.basin == "WP"
        assert storm.cyclone_number == 1
        assert storm.year == 2024
        assert storm.atcf_id == "WP012024"

    def test_parse_atcf_track_points(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        # 3 unique datetime+tau combos (the multiple radii lines merge)
        assert len(storm.track) == 3

        # First point
        p0 = storm.track[0]
        assert p0.latitude == 10.5
        assert p0.longitude == 140.2
        assert p0.max_wind_kt == 45.0
        assert p0.min_pressure_mb == 990.0
        assert p0.development_level == "TS"

    def test_parse_atcf_wind_radii(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")

        # First point has 34kt and 50kt radii
        p0 = storm.track[0]
        assert p0.wind_radii_34kt["NE"] == 100
        assert p0.wind_radii_34kt["SW"] == 60
        assert p0.wind_radii_50kt["NE"] == 50

        # Last point has all three thresholds
        p2 = storm.track[2]
        assert p2.wind_radii_64kt["NE"] == 40
        assert p2.wind_radii_64kt["NW"] == 30

    def test_storm_properties(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        assert storm.max_wind_kt == 75.0
        assert storm.min_pressure_mb == 970.0
        assert storm.has_wind_radii is True

    def test_analysis_points(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        analysis = storm.analysis_points()
        assert len(analysis) == 3  # all tau=0
        assert all(p.forecast_hour == 0 for p in analysis)

    def test_parse_atcf_coord(self):
        from scripts.initial_impact.providers.jtwc import _parse_atcf_coord

        assert _parse_atcf_coord("105N", "NS") == 10.5
        assert _parse_atcf_coord("1402E", "EW") == 140.2
        assert _parse_atcf_coord("105S", "NS") == -10.5
        assert _parse_atcf_coord("1402W", "EW") == -140.2
        assert _parse_atcf_coord("", "NS") == 0.0

    def test_radii_to_polygon(self):
        from scripts.initial_impact.providers.jtwc import _radii_to_polygon

        radii = {"NE": 100, "SE": 80, "SW": 60, "NW": 70}
        poly = _radii_to_polygon(10.0, 140.0, radii)
        assert poly is not None
        assert len(poly) == 1  # outer ring
        ring = poly[0]
        # Ring should be closed
        assert ring[0] == ring[-1]
        # Should have 4 quadrants * 10 segments + 1 closing = 41 points
        assert len(ring) == 41

    def test_radii_to_polygon_empty(self):
        from scripts.initial_impact.providers.jtwc import _radii_to_polygon

        result = _radii_to_polygon(10.0, 140.0, {})
        assert result is None

        result = _radii_to_polygon(10.0, 140.0, {"NE": 0, "SE": 0, "SW": 0, "NW": 0})
        assert result is None

    def test_storm_to_dict(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        d = storm.to_dict()
        assert d["atcf_id"] == "WP012024"
        assert d["basin"] == "WP"
        assert d["max_wind_kt"] == 75.0
        assert d["track_points"] == 3
        assert len(d["track"]) == 3
        assert "wind_radii_34kt_nm" in d["track"][0]

    def test_write_atcf_data(self, tmp_path):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data, write_atcf_data

        storm = parse_atcf_data(self.SAMPLE_ATCF, atcf_id="WP012024")
        out = write_atcf_data("test-storm", storm, output_dir=tmp_path)
        assert out.exists()
        data = json.loads(out.read_text())
        assert data["source"] == "jtwc_atcf"
        assert data["atcf_id"] == "WP012024"
        assert len(data["track"]) == 3

    def test_empty_data_returns_none(self):
        from scripts.initial_impact.providers.jtwc import parse_atcf_data

        assert parse_atcf_data("", atcf_id="WP012024") is None
        assert parse_atcf_data("   \n  \n", atcf_id="WP012024") is None

    def test_event_finder_no_discovery(self):
        from scripts.initial_impact.providers.jtwc import JTWCEventFinder

        finder = JTWCEventFinder()
        events = finder.find_new_events("TC")
        assert events == []

    def test_event_finder_by_id(self):
        from scripts.initial_impact.providers.jtwc import JTWCEventFinder

        sample = self.SAMPLE_ATCF

        def mock_http(url):
            return sample

        finder = JTWCEventFinder(http_getter=mock_http)
        candidate = finder.find_event_by_id("WP012024")
        assert candidate is not None
        assert "CAND-" in candidate.candidate_id
        assert candidate.provider_records[0]["provider_name"] == "jtwc"
        assert candidate.provider_records[0]["extra"]["max_wind_kt"] == 75.0


# ─── Sprint 8: CLI commands ─────────────────────────────────────────────


class TestCLISprint8:
    """Tests for Sprint 8 CLI subcommands."""

    def test_fetch_chd_in_help(self):
        from scripts.initial_impact.cli import main
        import pytest

        with pytest.raises(SystemExit) as exc_info:
            main(["fetch-chd", "--help"])
        assert exc_info.value.code == 0

    def test_fetch_ibtracs_in_help(self):
        from scripts.initial_impact.cli import main
        import pytest

        with pytest.raises(SystemExit) as exc_info:
            main(["fetch-ibtracs", "--help"])
        assert exc_info.value.code == 0

    def test_fetch_jtwc_in_help(self):
        from scripts.initial_impact.cli import main
        import pytest

        with pytest.raises(SystemExit) as exc_info:
            main(["fetch-jtwc", "--help"])
        assert exc_info.value.code == 0
