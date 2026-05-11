"""Tests for the validation pipeline.

All tests run offline with mock data — no network calls.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest


# ─── Fixtures ───────────────────────────────────────────────────────────────


SAMPLE_GDACS_EVENT_LIST = {
    "features": [
        {
            "geometry": {"type": "Point", "coordinates": [155.0, 7.5]},
            "properties": {
                "eventid": 1001270,
                "episodeid": 16,
                "name": "Tropical Cyclone SINLAKU-26",
                "eventtype": "TC",
                "alertlevel": "Orange",
                "severity": {"severity_value": "3.5"},
                "country": "Federated States of Micronesia",
                "iso3": "FSM",
                "fromdate": "2026-04-09T00:00:00",
                "todate": "2026-04-19T00:00:00",
                "population": {"value": 45000},
            },
        },
        {
            "geometry": {"type": "Point", "coordinates": [170.0, -15.0]},
            "properties": {
                "eventid": 1001280,
                "episodeid": 8,
                "name": "Tropical Cyclone MAILA-26",
                "eventtype": "TC",
                "alertlevel": "Red",
                "severity": {"severity_value": "4.0"},
                "country": "Solomon Islands",
                "iso3": "SLB",
                "fromdate": "2026-03-01T00:00:00",
                "todate": "2026-03-10T00:00:00",
                "population": {"value": 120000},
            },
        },
        {
            # Not Pacific — should be filtered out
            "geometry": {"type": "Point", "coordinates": [-70.0, 20.0]},
            "properties": {
                "eventid": 9999,
                "episodeid": 1,
                "name": "Tropical Cyclone ATLANTIC",
                "eventtype": "TC",
                "alertlevel": "Green",
                "severity": "1.0",
                "country": "Bahamas",
                "iso3": "BHS",
                "fromdate": "2025-09-01T00:00:00",
                "todate": "2025-09-05T00:00:00",
                "population": 5000,
            },
        },
    ],
}


SAMPLE_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"class": "poly_64"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[154.5, 7.0], [155.5, 7.0], [155.5, 8.0], [154.5, 8.0], [154.5, 7.0]]],
            },
        },
        {
            "type": "Feature",
            "properties": {"class": "poly_50"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[154.0, 6.5], [156.0, 6.5], [156.0, 8.5], [154.0, 8.5], [154.0, 6.5]]],
            },
        },
        {
            "type": "Feature",
            "properties": {"class": "poly_34"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[153.0, 5.5], [157.0, 5.5], [157.0, 9.5], [153.0, 9.5], [153.0, 5.5]]],
            },
        },
    ],
}


SAMPLE_IMPACT = {
    "population": {"value": 45000},
    "affectedcountries": [{"iso3": "FSM", "name": "Federated States of Micronesia"}],
}


SAMPLE_EVENT_DATA = {
    "properties": {
        "name": "Tropical Cyclone SINLAKU-26",
        "eventtype": "TC",
        "alertlevel": "Orange",
        "population": {"value": 45000},
        "severity": {"severity_value": "3.5"},
        "country": "Federated States of Micronesia",
        "iso3": "FSM",
    },
}


SAMPLE_EPISODE_DATA = {
    "properties": {
        "population": {"value": 48000},
        "severity": {"severity_value": "3.5"},
        "affectedcountries": [{"iso3": "FSM"}],
    },
}


SAMPLE_POWER_RESPONSE = {
    "properties": {
        "parameter": {
            "PRECTOTCORR": {
                "20260409": 12.5,
                "20260410": 45.2,
                "20260411": 78.3,
                "20260412": 23.1,
                "20260413": 5.0,
            },
        },
    },
}


# Sample KML content mimicking real GDACS TC output
SAMPLE_KML = """<?xml version="1.0" encoding="utf-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Folder>
      <name>Tropical Cyclone</name>
      <Placemark id="TC_1001270_Polygon_Point_0_0">
        <name>09/04 00:00 UTC</name>
        <Point><coordinates>155.0,7.5,0</coordinates></Point>
      </Placemark>
      <Placemark id="TC_1001270_WindRadii_34_0904000000_1">
        <name>Tropical Cyclone 09/04 00:00</name>
        <LineString>
          <coordinates>
            153.0,5.5 157.0,5.5 157.0,9.5 153.0,9.5 153.0,5.5
          </coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_WindRadii_50_0904000000_2">
        <name>Tropical Cyclone 09/04 00:00</name>
        <LineString>
          <coordinates>
            154.0,6.5 156.0,6.5 156.0,8.5 154.0,8.5 154.0,6.5
          </coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_WindRadii_64_0904000000_3">
        <name>Tropical Cyclone 09/04 00:00</name>
        <LineString>
          <coordinates>
            154.5,7.0 155.5,7.0 155.5,8.0 154.5,8.0 154.5,7.0
          </coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_Line_0_0">
        <name>Track segment</name>
        <LineString>
          <coordinates>154.0,7.0 155.0,7.5</coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_Green_0">
        <name>Green alert</name>
        <LineString>
          <coordinates>
            150.0,3.0 160.0,3.0 160.0,12.0 150.0,12.0 150.0,3.0
          </coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_Orange_0">
        <name>Orange alert</name>
        <LineString>
          <coordinates>
            152.0,4.5 158.0,4.5 158.0,10.5 152.0,10.5 152.0,4.5
          </coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_1001270_Red_0">
        <name>Red alert</name>
        <LineString>
          <coordinates>
            154.0,6.0 156.0,6.0 156.0,9.0 154.0,9.0 154.0,6.0
          </coordinates>
        </LineString>
      </Placemark>
    </Folder>
  </Document>
</kml>"""

# KML with no wind radii — only alert envelopes
SAMPLE_KML_NO_WIND = """<?xml version="1.0" encoding="utf-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Folder>
      <Placemark id="TC_999_Polygon_Point_0_0">
        <name>Center</name>
        <Point><coordinates>155.0,7.5,0</coordinates></Point>
      </Placemark>
      <Placemark id="TC_999_Green_0">
        <name>Green envelope</name>
        <LineString>
          <coordinates>150.0,3.0 160.0,3.0 160.0,12.0 150.0,12.0 150.0,3.0</coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_999_Orange_0">
        <name>Orange envelope</name>
        <LineString>
          <coordinates>152.0,5.0 158.0,5.0 158.0,10.0 152.0,10.0 152.0,5.0</coordinates>
        </LineString>
      </Placemark>
      <Placemark id="TC_999_Red_0">
        <name>Red envelope</name>
        <LineString>
          <coordinates>154.0,6.5 156.0,6.5 156.0,8.5 154.0,8.5 154.0,6.5</coordinates>
        </LineString>
      </Placemark>
    </Folder>
  </Document>
</kml>"""


# ─── GDACS Collector Tests ─────────────────────────────────────────────────


class TestGDACSCollector:
    """Tests for gdacs_collector module."""

    def test_filter_pacific(self):
        from scripts.validation.gdacs_collector import _filter_pacific

        events = [
            {"latitude": 7.5, "longitude": 155.0, "event_id": 1},   # Pacific
            {"latitude": 20.0, "longitude": -70.0, "event_id": 2},  # Atlantic
            {"latitude": -15.0, "longitude": 170.0, "event_id": 3}, # Pacific
            {"latitude": None, "longitude": None, "event_id": 4},   # Missing coords
        ]
        result = _filter_pacific(events)
        assert len(result) == 2
        assert result[0]["event_id"] == 1
        assert result[1]["event_id"] == 3

    def test_fetch_event_list_parsing(self):
        from scripts.validation.gdacs_collector import _fetch_event_list

        def mock_getter(url):
            return json.dumps(SAMPLE_GDACS_EVENT_LIST)

        events = _fetch_event_list("2025-05-01", "2026-05-01", mock_getter)
        assert len(events) == 3
        assert events[0]["event_id"] == 1001270
        assert events[0]["event_name"] == "Tropical Cyclone SINLAKU-26"
        assert events[0]["population_affected"] == 45000

    def test_collect_end_to_end(self, tmp_path):
        from scripts.validation.gdacs_collector import collect_pacific_tc_events

        call_log = []

        def mock_getter(url):
            call_log.append(url)
            if "geteventlist" in url:
                return json.dumps(SAMPLE_GDACS_EVENT_LIST)
            if "geteventdata" in url:
                return json.dumps(SAMPLE_EVENT_DATA)
            if "getepisodedata" in url:
                return json.dumps(SAMPLE_EPISODE_DATA)
            if "kml.aspx" in url:
                return SAMPLE_KML
            if "getgeometry" in url or "geojson" in url:
                return json.dumps(SAMPLE_GEOJSON)
            if "getimpact" in url:
                return json.dumps(SAMPLE_IMPACT)
            return "{}"

        events = collect_pacific_tc_events(
            from_date="2025-05-01",
            to_date="2026-05-01",
            output_dir=tmp_path,
            http_getter=mock_getter,
            delay=0,  # No delay in tests
        )

        # Should have 2 Pacific events (Atlantic filtered out)
        assert len(events) == 2
        assert events[0]["event_id"] == 1001270
        assert events[1]["event_id"] == 1001280

        # Check files written
        assert (tmp_path / "gdacs_events.json").exists()
        assert (tmp_path / "1001270" / "event.json").exists()
        assert (tmp_path / "1001270" / "geometry.geojson").exists()
        assert (tmp_path / "1001270" / "wind_radii.geojson").exists()
        assert (tmp_path / "1001270" / "event.kml").exists()

    def test_handles_api_failure(self, tmp_path):
        from scripts.validation.gdacs_collector import collect_pacific_tc_events

        def mock_getter(url):
            raise ConnectionError("Network error")

        events = collect_pacific_tc_events(
            from_date="2025-05-01",
            to_date="2026-05-01",
            output_dir=tmp_path,
            http_getter=mock_getter,
            delay=0,
        )
        assert events == []
        assert (tmp_path / "gdacs_events.json").exists()


# ─── KML Parser Tests ──────────────────────────────────────────────────────


class TestKMLParser:
    """Tests for KML wind radii parser (based on EPIC approach)."""

    def test_parse_wind_radii_bands(self):
        from scripts.validation.kml_parser import parse_kml_wind_radii

        bands = parse_kml_wind_radii(SAMPLE_KML)
        assert "wind_34kt" in bands
        assert "wind_50kt" in bands
        assert "wind_64kt" in bands
        # Each band should have features
        assert len(bands["wind_34kt"]) >= 1
        assert len(bands["wind_50kt"]) >= 1
        assert len(bands["wind_64kt"]) >= 1

    def test_wind_radii_geometry_is_polygon(self):
        from scripts.validation.kml_parser import parse_kml_wind_radii

        bands = parse_kml_wind_radii(SAMPLE_KML)
        feat = bands["wind_64kt"][0]
        assert feat["geometry"]["type"] == "Polygon"
        ring = feat["geometry"]["coordinates"][0]
        assert len(ring) >= 4  # At least 3 unique + closing

    def test_wind_radii_properties(self):
        from scripts.validation.kml_parser import parse_kml_wind_radii

        bands = parse_kml_wind_radii(SAMPLE_KML)
        feat = bands["wind_64kt"][0]
        props = feat["properties"]
        assert props["band_id"] == "wind_64kt"
        assert props["source"] == "gdacs_kml"
        assert props["wind_speed_kmh"] > 0
        assert "WindRadii_64" in props["placemark_id"]

    def test_alert_envelopes_extracted(self):
        from scripts.validation.kml_parser import parse_kml_alert_envelopes

        envelopes = parse_kml_alert_envelopes(SAMPLE_KML)
        assert "alert_red" in envelopes
        assert "alert_orange" in envelopes
        assert "alert_green" in envelopes

    def test_kml_to_geojson_with_wind_radii(self):
        from scripts.validation.kml_parser import kml_to_geojson

        result = kml_to_geojson(SAMPLE_KML)
        assert result["type"] == "FeatureCollection"
        assert len(result["features"]) >= 3  # At least 3 wind radii
        assert result["properties"]["has_wind_radii"] is True

        # All features should have band_id
        for feat in result["features"]:
            assert "band_id" in feat["properties"]

    def test_kml_to_geojson_fallback_envelopes(self):
        from scripts.validation.kml_parser import kml_to_geojson

        result = kml_to_geojson(SAMPLE_KML_NO_WIND)
        assert result["type"] == "FeatureCollection"
        assert len(result["features"]) >= 3
        assert result["properties"]["has_wind_radii"] is False

        # Should have band_ids mapped from alerts
        band_ids = {f["properties"]["band_id"] for f in result["features"]}
        assert "wind_64kt" in band_ids  # From alert_red
        assert "wind_50kt" in band_ids  # From alert_orange
        assert "wind_34kt" in band_ids  # From alert_green

        # Should be marked as fallback
        for feat in result["features"]:
            assert feat["properties"].get("is_fallback") is True

    def test_classify_placemark_band(self):
        from scripts.validation.kml_parser import _classify_placemark_band

        assert _classify_placemark_band("TC_1001_WindRadii_34_0904_1", "") == "wind_34kt"
        assert _classify_placemark_band("TC_1001_WindRadii_50_0904_2", "") == "wind_50kt"
        assert _classify_placemark_band("TC_1001_WindRadii_64_0904_3", "") == "wind_64kt"
        assert _classify_placemark_band("TC_1001_Line_0", "") is None
        assert _classify_placemark_band("TC_1001_Polygon_Point_0", "") is None
        # Name-based fallback
        assert _classify_placemark_band("unknown", "120 km/h wind") == "wind_64kt"
        assert _classify_placemark_band("unknown", "64kt field") == "wind_64kt"

    def test_degenerate_polygon_filtered(self):
        from scripts.validation.kml_parser import parse_kml_wind_radii

        kml = """<?xml version="1.0" encoding="utf-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark id="TC_1_WindRadii_34_0_0">
      <name>Degenerate</name>
      <LineString><coordinates>80.8,10.5,0 80.8,10.5,0 80.8,10.5,0</coordinates></LineString>
    </Placemark>
  </Document>
</kml>"""
        bands = parse_kml_wind_radii(kml)
        assert len(bands) == 0  # Degenerate should be filtered

    def test_empty_kml(self):
        from scripts.validation.kml_parser import parse_kml_wind_radii

        bands = parse_kml_wind_radii("<kml xmlns='http://www.opengis.net/kml/2.2'></kml>")
        assert bands == {}

    def test_extract_wind_speed(self):
        from scripts.validation.kml_parser import _extract_wind_speed

        # From placemark ID
        assert _extract_wind_speed("TC_1_WindRadii_34_0_0", "") == 62  # 34*1.852
        assert _extract_wind_speed("TC_1_WindRadii_64_0_0", "") == 118  # 64*1.852
        # From name
        assert _extract_wind_speed("", "120 km/h") == 120
        assert _extract_wind_speed("", "64kt field") == 118


# ─── WorldPop Tests ─────────────────────────────────────────────────────────


class TestWorldPop:
    """Tests for WorldPop raster management."""

    def test_build_url_constrained(self):
        from scripts.validation.worldpop import build_url

        # Default tier: R2025A (EPIC-verified)
        url = build_url("FSM", 2025, constrained=True)
        assert "FSM" in url
        assert "fsm" in url
        assert "R2025A" in url
        assert "2025" in url

    def test_build_url_unconstrained(self):
        from scripts.validation.worldpop import build_url

        url = build_url("SLB", 2020, constrained=False, tier="unconstrained")
        assert "SLB" in url
        assert "slb" in url
        assert "Constrained" not in url

    def test_download_caches(self, tmp_path):
        from scripts.validation.worldpop import download_raster

        def mock_getter(url):
            return b"FAKE_RASTER_DATA_1234"

        path = download_raster("FSM", tmp_path, http_getter=mock_getter)
        assert path is not None
        assert path.exists()
        assert path.stat().st_size > 0

        # Second call should use cache (no download)
        call_count = [0]
        def counting_getter(url):
            call_count[0] += 1
            return b"SHOULD_NOT_DOWNLOAD"

        path2 = download_raster("FSM", tmp_path, http_getter=counting_getter)
        assert path2 == path
        assert call_count[0] == 0

    def test_download_fallback_unconstrained(self, tmp_path):
        from scripts.validation.worldpop import download_raster

        attempt = [0]
        def mock_getter(url):
            attempt[0] += 1
            # Fail R2025A and constrained tiers, succeed on unconstrained
            if "R2025A" in url or "Global_2000_2020_Constrained" in url:
                raise ConnectionError("Not found")
            return b"UNCONSTRAINED_DATA"

        path = download_raster("FSM", tmp_path, http_getter=mock_getter)
        assert path is not None
        assert "unconstrained" in path.name

    def test_download_total_failure(self, tmp_path):
        from scripts.validation.worldpop import download_raster

        def mock_getter(url):
            raise ConnectionError("All failed")

        path = download_raster("FSM", tmp_path, http_getter=mock_getter)
        assert path is None

    def test_mock_raster(self):
        from scripts.validation.worldpop import MockPopulationRaster
        from shapely.geometry import box

        raster = MockPopulationRaster(density=1000.0)
        geom = box(154.0, 7.0, 155.0, 8.0)  # 1°×1° box
        pop = raster.zonal_sum(geom)
        assert pop > 0
        assert pop == 1.0 * 1000.0  # area(1°²) × density

    def test_mock_raster_empty_geometry(self):
        from scripts.validation.worldpop import MockPopulationRaster
        from shapely.geometry import Polygon

        raster = MockPopulationRaster()
        assert raster.zonal_sum(Polygon()) == 0.0
        assert raster.zonal_sum(None) == 0.0


# ─── Exposure Calculator Tests ──────────────────────────────────────────────


class TestExposure:
    """Tests for the A&A Cell exposure calculator."""

    def test_extract_wind_polygons(self):
        from scripts.validation.exposure import _extract_wind_polygons

        polys = _extract_wind_polygons(SAMPLE_GEOJSON)
        assert "wind_64kt" in polys
        assert "wind_50kt" in polys
        assert "wind_34kt" in polys
        assert not polys["wind_64kt"].is_empty
        # 64kt should be smallest
        assert polys["wind_64kt"].area < polys["wind_50kt"].area

    def test_classify_wind_band_class_prop(self):
        from scripts.validation.exposure import _classify_wind_band

        assert _classify_wind_band({"class": "poly_64"}) == "wind_64kt"
        assert _classify_wind_band({"class": "poly_50"}) == "wind_50kt"
        assert _classify_wind_band({"class": "poly_34"}) == "wind_34kt"
        assert _classify_wind_band({"class": "track"}) is None

    def test_classify_wind_band_name_prop(self):
        from scripts.validation.exposure import _classify_wind_band

        assert _classify_wind_band({"Name": "Speed > 119 km/h"}) == "wind_64kt"
        assert _classify_wind_band({"Name": "Speed > 93 km/h"}) == "wind_50kt"
        assert _classify_wind_band({"Name": "Speed > 63 km/h"}) == "wind_34kt"

    def test_classify_wind_band_polygon_type(self):
        from scripts.validation.exposure import _classify_wind_band

        assert _classify_wind_band({"polygonType": "wind_64"}) == "wind_64kt"
        assert _classify_wind_band({"polygontype": "50kt_radius"}) == "wind_50kt"

    def test_build_disjoint_bands(self):
        from scripts.validation.exposure import _extract_wind_polygons, _build_disjoint_bands

        raw = _extract_wind_polygons(SAMPLE_GEOJSON)
        disjoint = _build_disjoint_bands(raw)

        assert "wind_64kt" in disjoint
        assert "wind_50kt" in disjoint
        assert "wind_34kt" in disjoint

        # Disjoint bands should not overlap
        if "wind_64kt" in disjoint and "wind_50kt" in disjoint:
            overlap = disjoint["wind_64kt"].intersection(disjoint["wind_50kt"])
            assert overlap.is_empty or overlap.area < 1e-10

        # Total area should equal original 34kt area
        total_disjoint = sum(g.area for g in disjoint.values())
        assert total_disjoint > 0

    def test_compute_exposure_with_mock(self, tmp_path):
        from scripts.validation.exposure import compute_exposure
        from scripts.validation.worldpop import MockPopulationRaster

        # Write sample geometry
        geom_path = tmp_path / "geometry.geojson"
        with open(geom_path, "w") as f:
            json.dump(SAMPLE_GEOJSON, f)

        def mock_loader(iso3, cache_dir):
            return MockPopulationRaster(density=5000.0)

        result = compute_exposure(
            geom_path, tmp_path,
            iso3_list=["FSM"],
            raster_loader=mock_loader,
        )

        assert result.total_population > 0
        assert "wind_64kt" in result.population_by_band
        assert result.population_by_band["wind_64kt"] > 0
        # 64kt pop should be less than 34kt (smaller area)
        if "wind_34kt" in result.population_by_band:
            assert result.population_by_band["wind_64kt"] <= result.population_by_band["wind_34kt"]

    def test_compute_exposure_no_geometry(self, tmp_path):
        from scripts.validation.exposure import compute_exposure

        geom_path = tmp_path / "empty.geojson"
        with open(geom_path, "w") as f:
            json.dump({"type": "FeatureCollection", "features": []}, f)

        result = compute_exposure(geom_path, tmp_path, iso3_list=["FSM"])
        assert result.total_population == 0
        assert "No wind radii polygons" in result.warnings[0]

    def test_compute_exposure_kml_wind_radii(self, tmp_path):
        """Test exposure computation using KML-derived wind_radii.geojson."""
        from scripts.validation.exposure import compute_exposure
        from scripts.validation.kml_parser import kml_to_geojson
        from scripts.validation.worldpop import MockPopulationRaster

        # Write KML-derived wind radii GeoJSON
        kml_geojson = kml_to_geojson(SAMPLE_KML)
        wind_radii_path = tmp_path / "wind_radii.geojson"
        with open(wind_radii_path, "w") as f:
            json.dump(kml_geojson, f)

        # Also write an empty geometry.geojson (should not be used)
        geom_path = tmp_path / "geometry.geojson"
        with open(geom_path, "w") as f:
            json.dump({"type": "FeatureCollection", "features": []}, f)

        def mock_loader(iso3, cache_dir):
            return MockPopulationRaster(density=5000.0)

        result = compute_exposure(
            geom_path, tmp_path,
            iso3_list=["FSM"],
            raster_loader=mock_loader,
            wind_radii_path=wind_radii_path,
        )

        assert result.total_population > 0
        assert result.wind_radii_source == "gdacs_kml"
        assert "wind_64kt" in result.population_by_band

    def test_compute_exposure_alert_envelope_fallback(self, tmp_path):
        """Test exposure falls back to alert envelopes when no wind radii."""
        from scripts.validation.exposure import compute_exposure
        from scripts.validation.worldpop import MockPopulationRaster

        # Write GDACS GeoJSON with alert envelopes (Poly_Red/Orange/Green)
        alert_geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"Class": "Poly_Red"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[154.5, 7.0], [155.5, 7.0], [155.5, 8.0], [154.5, 8.0], [154.5, 7.0]]],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {"Class": "Poly_Orange"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[154.0, 6.5], [156.0, 6.5], [156.0, 8.5], [154.0, 8.5], [154.0, 6.5]]],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {"Class": "Poly_Green"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[153.0, 5.5], [157.0, 5.5], [157.0, 9.5], [153.0, 9.5], [153.0, 5.5]]],
                    },
                },
            ],
        }
        geom_path = tmp_path / "geometry.geojson"
        with open(geom_path, "w") as f:
            json.dump(alert_geojson, f)

        def mock_loader(iso3, cache_dir):
            return MockPopulationRaster(density=5000.0)

        result = compute_exposure(
            geom_path, tmp_path,
            iso3_list=["FSM"],
            raster_loader=mock_loader,
        )

        assert result.total_population > 0
        assert result.wind_radii_source == "gdacs_alert_envelopes"
        assert any("alert envelopes" in w for w in result.warnings)

    def test_compute_exposure_no_raster(self, tmp_path):
        from scripts.validation.exposure import compute_exposure

        geom_path = tmp_path / "geometry.geojson"
        with open(geom_path, "w") as f:
            json.dump(SAMPLE_GEOJSON, f)

        def null_loader(iso3, cache_dir):
            return None

        result = compute_exposure(
            geom_path, tmp_path,
            iso3_list=["FSM"],
            raster_loader=null_loader,
        )
        assert result.total_population == 0
        assert any("No WorldPop" in w for w in result.warnings)

    def test_write_exposure_json(self, tmp_path):
        from scripts.validation.exposure import EventExposure, write_exposure_json

        exp = EventExposure(
            event_id=1001270,
            event_name="Test",
            total_population=45000,
            population_by_band={"wind_64kt": 5000, "wind_50kt": 15000, "wind_34kt": 25000},
        )
        path = tmp_path / "exposure.json"
        write_exposure_json(exp, path)

        data = json.loads(path.read_text())
        assert data["total_population"] == 45000
        assert data["population_by_band"]["wind_64kt"] == 5000

    def test_approx_area_km2(self):
        from scripts.validation.exposure import _approx_area_km2
        from shapely.geometry import box

        # 1°×1° box near equator ≈ 111×111 ≈ 12,321 km²
        geom = box(0.0, 0.0, 1.0, 1.0)
        area = _approx_area_km2(geom)
        assert 10000 < area < 15000  # Reasonable range

    def test_approx_area_km2_empty(self):
        from scripts.validation.exposure import _approx_area_km2

        assert _approx_area_km2(None) == 0.0


# ─── GDACS Impact Parser Tests ─────────────────────────────────────────────


class TestGDACSImpact:
    """Tests for GDACS impact parsing."""

    def test_parse_from_impact_json(self, tmp_path):
        from scripts.validation.gdacs_impact import parse_gdacs_impact

        event_dir = tmp_path / "1001270"
        event_dir.mkdir()
        (event_dir / "impact.json").write_text(json.dumps(SAMPLE_IMPACT))
        (event_dir / "event.json").write_text(json.dumps(SAMPLE_EVENT_DATA))

        result = parse_gdacs_impact(event_dir, 1001270)
        assert result.population_affected == 45000
        assert "FSM" in result.iso3_list

    def test_parse_from_episode(self, tmp_path):
        from scripts.validation.gdacs_impact import parse_gdacs_impact

        event_dir = tmp_path / "1001270"
        event_dir.mkdir()
        # Episode has higher population than impact
        (event_dir / "episode.json").write_text(json.dumps(SAMPLE_EPISODE_DATA))

        result = parse_gdacs_impact(event_dir, 1001270)
        assert result.population_affected == 48000

    def test_parse_empty_dir(self, tmp_path):
        from scripts.validation.gdacs_impact import parse_gdacs_impact

        event_dir = tmp_path / "empty"
        event_dir.mkdir()

        result = parse_gdacs_impact(event_dir, 9999)
        assert result.population_affected == 0
        assert result.event_id == 9999

    def test_parse_with_buffer_data(self, tmp_path):
        from scripts.validation.gdacs_impact import parse_gdacs_impact

        event_dir = tmp_path / "1001270"
        event_dir.mkdir()
        impact_with_buffers = {
            "population": 50000,
            "items": [
                {"distance": "39km", "population": 10000},
                {"distance": "74km", "population": 40000},
            ],
        }
        (event_dir / "impact.json").write_text(json.dumps(impact_with_buffers))

        result = parse_gdacs_impact(event_dir, 1001270)
        assert result.population_affected == 50000
        assert len(result.population_by_buffer) == 2
        assert result.population_by_buffer["39km"] == 10000


# ─── Precipitation Tests ───────────────────────────────────────────────────


class TestPrecipitation:
    """Tests for precipitation data fetching."""

    def test_nasa_power_parsing(self):
        from scripts.validation.precipitation import _fetch_nasa_power_precip

        def mock_getter(url):
            return json.dumps(SAMPLE_POWER_RESPONSE)

        daily = _fetch_nasa_power_precip(
            [153.0, 5.0, 157.0, 9.0],
            "2026-04-09", "2026-04-13",
            mock_getter,
        )
        assert daily is not None
        assert len(daily) == 5
        assert daily[0]["date"] == "2026-04-09"
        assert daily[0]["precip_mm"] == 12.5
        assert daily[2]["precip_mm"] == 78.3

    def test_estimate_with_power(self, tmp_path):
        from scripts.validation.precipitation import estimate_precipitation

        def mock_getter(url):
            return json.dumps(SAMPLE_POWER_RESPONSE)

        result = estimate_precipitation(
            [153.0, 5.0, 157.0, 9.0],
            "2026-04-09", "2026-04-13",
            tmp_path,
            http_getter=mock_getter,
        )
        assert result.total_mm > 0
        assert result.max_daily_mm == 78.3
        assert result.source == "nasa_power_imerg_derived"
        assert len(result.daily_accumulation) == 5
        assert (tmp_path / "precipitation.json").exists()

    def test_estimate_fallback_analytical(self, tmp_path):
        from scripts.validation.precipitation import estimate_precipitation

        def failing_getter(url):
            raise ConnectionError("No network")

        result = estimate_precipitation(
            [153.0, 5.0, 157.0, 9.0],
            "2026-04-09", "2026-04-13",
            tmp_path,
            http_getter=failing_getter,
        )
        assert result.source == "analytical_estimate"
        assert result.total_mm > 0
        assert len(result.daily_accumulation) == 5

    def test_invalid_dates(self, tmp_path):
        from scripts.validation.precipitation import estimate_precipitation

        result = estimate_precipitation(
            [0, 0, 1, 1], "bad-date", "also-bad", tmp_path,
        )
        assert any("Invalid date" in w for w in result.warnings)


# ─── Comparison Framework Tests ─────────────────────────────────────────────


class TestComparison:
    """Tests for the comparison/validation framework."""

    def _setup_validation_dir(self, tmp_path) -> Path:
        """Set up a validation directory with sample data."""
        val_dir = tmp_path / "validation"
        val_dir.mkdir()

        # Event 1
        e1 = val_dir / "1001270"
        e1.mkdir()
        (e1 / "geometry.geojson").write_text(json.dumps(SAMPLE_GEOJSON))
        (e1 / "impact.json").write_text(json.dumps(SAMPLE_IMPACT))
        (e1 / "event.json").write_text(json.dumps(SAMPLE_EVENT_DATA))
        (e1 / "episode.json").write_text(json.dumps(SAMPLE_EPISODE_DATA))

        # Event 2
        e2 = val_dir / "1001280"
        e2.mkdir()
        (e2 / "geometry.geojson").write_text(json.dumps(SAMPLE_GEOJSON))
        impact2 = {"population": {"value": 120000}}
        (e2 / "impact.json").write_text(json.dumps(impact2))
        event2 = {"properties": {"name": "TC MAILA", "iso3": "SLB", "population": {"value": 120000}}}
        (e2 / "event.json").write_text(json.dumps(event2))

        # Index
        index = {
            "from_date": "2025-05-01",
            "to_date": "2026-05-01",
            "total_events": 2,
            "events": [
                {
                    "event_id": 1001270,
                    "episode_id": 16,
                    "event_name": "TC SINLAKU",
                    "iso3": "FSM",
                    "latitude": 7.5,
                    "longitude": 155.0,
                    "alert_level": "Orange",
                    "severity": "3.5",
                    "from_date": "2026-04-09",
                    "to_date": "2026-04-19",
                    "status": "collected",
                },
                {
                    "event_id": 1001280,
                    "episode_id": 8,
                    "event_name": "TC MAILA",
                    "iso3": "SLB",
                    "latitude": -15.0,
                    "longitude": 170.0,
                    "alert_level": "Red",
                    "severity": "4.0",
                    "from_date": "2026-03-01",
                    "to_date": "2026-03-10",
                    "status": "collected",
                },
            ],
        }
        (val_dir / "gdacs_events.json").write_text(json.dumps(index))

        return val_dir

    def test_run_validation(self, tmp_path):
        from scripts.validation.compare import run_validation
        from scripts.validation.worldpop import MockPopulationRaster

        val_dir = self._setup_validation_dir(tmp_path)

        def mock_loader(iso3, cache_dir):
            return MockPopulationRaster(density=5000.0)

        def mock_precip(url):
            return json.dumps(SAMPLE_POWER_RESPONSE)

        report = run_validation(
            events_index=val_dir / "gdacs_events.json",
            validation_dir=val_dir,
            worldpop_cache=tmp_path / "wp_cache",
            raster_loader=mock_loader,
            precip_getter=mock_precip,
        )

        assert report.total_events == 2
        assert report.events_with_both_estimates >= 1
        assert len(report.comparisons) == 2
        assert (val_dir / "comparison_report.json").exists()

        # Check per-event comparison files
        assert (val_dir / "1001270" / "comparison.json").exists()
        assert (val_dir / "1001270" / "aa_cell_exposure.json").exists()

    def test_run_validation_skip_precip(self, tmp_path):
        from scripts.validation.compare import run_validation
        from scripts.validation.worldpop import MockPopulationRaster

        val_dir = self._setup_validation_dir(tmp_path)

        def mock_loader(iso3, cache_dir):
            return MockPopulationRaster(density=5000.0)

        report = run_validation(
            events_index=val_dir / "gdacs_events.json",
            validation_dir=val_dir,
            worldpop_cache=tmp_path / "wp_cache",
            raster_loader=mock_loader,
            skip_precipitation=True,
        )

        assert report.total_events == 2
        # Should still work without precipitation
        comp = report.comparisons[0]
        assert comp["total_precip_mm"] == 0.0

    def test_comparison_metrics(self):
        from scripts.validation.compare import _mean, _median, _std

        assert _mean([1.0, 2.0, 3.0]) == 2.0
        assert _median([1.0, 2.0, 3.0]) == 2.0
        assert _median([1.0, 2.0, 3.0, 4.0]) == 2.5
        assert _mean([]) == 0.0
        assert _std([1.0, 1.0, 1.0]) == 0.0
        assert _std([]) == 0.0

    def test_calibration_factor(self, tmp_path):
        from scripts.validation.compare import _build_aggregate_report, EventComparison

        # Create comparisons where A&A overestimates by 2x
        comps = [
            EventComparison(
                event_id=i,
                aa_total_population=100000,
                gdacs_total_population=50000,
                ratio_aa_to_gdacs=2.0,
                absolute_difference=50000,
                relative_difference_pct=100.0,
            )
            for i in range(5)
        ]

        report = _build_aggregate_report(comps, "2025-01-01", "2026-01-01", [])
        # If A&A/GDACS ratio = 2.0, calibration = 1/2.0 = 0.5
        assert 0.4 <= report.calibration_factor <= 0.6

    def test_event_bbox(self):
        from scripts.validation.compare import _event_bbox

        bbox = _event_bbox({"latitude": 7.5, "longitude": 155.0})
        assert bbox == [150.0, 2.5, 160.0, 12.5]
        assert _event_bbox({"latitude": None, "longitude": None}) is None

    def test_parse_iso3_list(self):
        from scripts.validation.compare import _parse_iso3_list

        assert _parse_iso3_list({"iso3": "FSM"}) == ["FSM"]
        assert _parse_iso3_list({"iso3": "FSM,GUM"}) == ["FSM", "GUM"]
        assert _parse_iso3_list({"iso3": ["FSM", "GUM"]}) == ["FSM", "GUM"]
        assert _parse_iso3_list({"iso3": ""}) == []
        assert _parse_iso3_list({}) == []
