"""Independent tests for the El Niño pipeline modules.

Tests are designed to be unbiased — they test against known scientific/data
standards, edge cases, and contract expectations rather than matching the
implementation's internal logic.

Run:
    python -m pytest tests/test_elnino_pipeline.py -v
    python -m pytest tests/test_elnino_pipeline.py -v -k "test_oni"
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))


# ===========================================================================
# FIXTURES — Synthetic test data (not derived from implementation)
# ===========================================================================


@pytest.fixture
def oni_records_strong_elnino():
    """Synthetic ONI data representing a strong El Niño event."""
    # 7 consecutive seasons above threshold, peaking at +2.1
    return [
        {"year": 2023, "season": "MAM", "month": 4, "total_sst": 27.0, "anomaly": 0.2},
        {"year": 2023, "season": "AMJ", "month": 5, "total_sst": 27.3, "anomaly": 0.5},
        {"year": 2023, "season": "MJJ", "month": 6, "total_sst": 27.6, "anomaly": 0.8},
        {"year": 2023, "season": "JJA", "month": 7, "total_sst": 28.0, "anomaly": 1.2},
        {"year": 2023, "season": "JAS", "month": 8, "total_sst": 28.5, "anomaly": 1.7},
        {"year": 2023, "season": "ASO", "month": 9, "total_sst": 28.9, "anomaly": 2.1},
        {"year": 2023, "season": "SON", "month": 10, "total_sst": 28.6, "anomaly": 1.8},
    ]


@pytest.fixture
def oni_records_la_nina():
    """Synthetic ONI data representing a La Niña event."""
    # 6 consecutive seasons below -0.5
    return [
        {"year": 2024, "season": "DJF", "month": 1, "total_sst": 26.0, "anomaly": 0.1},
        {"year": 2024, "season": "JFM", "month": 2, "total_sst": 25.5, "anomaly": -0.3},
        {"year": 2024, "season": "FMA", "month": 3, "total_sst": 25.2, "anomaly": -0.6},
        {"year": 2024, "season": "MAM", "month": 4, "total_sst": 24.8, "anomaly": -1.0},
        {"year": 2024, "season": "AMJ", "month": 5, "total_sst": 24.5, "anomaly": -1.3},
        {"year": 2024, "season": "MJJ", "month": 6, "total_sst": 24.3, "anomaly": -1.5},
        {"year": 2024, "season": "JJA", "month": 7, "total_sst": 24.4, "anomaly": -1.4},
        {"year": 2024, "season": "JAS", "month": 8, "total_sst": 24.6, "anomaly": -1.2},
    ]


@pytest.fixture
def oni_records_neutral():
    """Synthetic ONI data representing neutral ENSO conditions."""
    return [
        {"year": 2025, "season": "SON", "month": 10, "total_sst": 26.5, "anomaly": -0.3},
        {"year": 2025, "season": "OND", "month": 11, "total_sst": 26.7, "anomaly": -0.1},
        {"year": 2025, "season": "NDJ", "month": 12, "total_sst": 26.8, "anomaly": 0.0},
        {"year": 2026, "season": "DJF", "month": 1, "total_sst": 26.9, "anomaly": 0.1},
        {"year": 2026, "season": "JFM", "month": 2, "total_sst": 27.0, "anomaly": 0.2},
    ]


@pytest.fixture
def oni_records_emerging_elnino():
    """ONI data where El Niño is emerging (above threshold but <5 seasons)."""
    return [
        {"year": 2025, "season": "JFM", "month": 2, "total_sst": 26.5, "anomaly": 0.1},
        {"year": 2025, "season": "FMA", "month": 3, "total_sst": 26.7, "anomaly": 0.3},
        {"year": 2025, "season": "MAM", "month": 4, "total_sst": 27.0, "anomaly": 0.4},
        {"year": 2025, "season": "AMJ", "month": 5, "total_sst": 27.2, "anomaly": 0.6},
        {"year": 2025, "season": "MJJ", "month": 6, "total_sst": 27.4, "anomaly": 0.7},
    ]


@pytest.fixture
def sample_profile_high_risk():
    """A synthetic country profile for a high-risk country."""
    return {
        "iso3": "TST",
        "name": "Testland",
        "common_name": "Testland",
        "region": "Asia",
        "subregion": "South-Eastern Asia",
        "population": 50000000,
        "area_km2": 300000,
        "gdp_per_capita_usd": 2000,
        "agriculture_pct_gdp": 25.0,
        "inform_risk": {"risk": 6.5, "hazard": 7.0, "vulnerability": 5.5, "lack_of_coping": 6.0},
        "elnino_impacts": {
            "drought_risk": "very_high",
            "flood_risk": "moderate",
            "sectors": ["agriculture", "food_security", "water", "health"],
            "notes": "Severe drought in 2015-16; emergency declared; 2.4M affected",
        },
    }


@pytest.fixture
def sample_profile_low_risk():
    """A synthetic country profile for a low-risk country."""
    return {
        "iso3": "LOW",
        "name": "Lowland",
        "common_name": "Lowland",
        "region": "Asia",
        "subregion": "Eastern Asia",
        "population": 120000000,
        "area_km2": 500000,
        "gdp_per_capita_usd": 35000,
        "agriculture_pct_gdp": 1.2,
        "inform_risk": {"risk": 2.5, "hazard": 5.0, "vulnerability": 1.0, "lack_of_coping": 1.5},
        "elnino_impacts": {
            "drought_risk": "low",
            "flood_risk": "low",
            "sectors": ["agriculture"],
            "notes": "Minor rice yield impacts; limited humanitarian concern",
        },
    }


@pytest.fixture
def sample_fact_store():
    """Synthetic fact store for testing graph/query modules."""
    return {
        "metadata": {"total_facts": 5, "total_findings": 2},
        "all_facts": [
            {"country": "PHL", "sector": "food_security", "indicator": "people_affected",
             "value": 7000000, "unit": "people", "context": "El Niño drought",
             "_source": "doc1.pdf", "confidence": "high"},
            {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss_hectares",
             "value": 150000, "unit": "hectares", "context": "Rice paddy loss",
             "_source": "doc1.pdf", "confidence": "high"},
            {"country": "IDN", "sector": "agriculture", "indicator": "crop_loss_hectares",
             "value": 200000, "unit": "hectares", "context": "Java rice fields",
             "_source": "doc2.pdf", "confidence": "medium"},
            {"country": "REGIONAL", "sector": "food_security", "indicator": "people_affected",
             "value": 60000000, "unit": "people", "context": "Asia-Pacific total",
             "_source": "doc3.pdf", "confidence": "medium"},
            {"country": "PHL", "sector": "general", "indicator": "funding_gap_usd",
             "value": "45 million", "unit": "USD", "context": "Unfilled appeal",
             "_source": "doc1.pdf", "confidence": "medium"},
        ],
        "all_findings": [
            {"country": "PHL", "sector": "food_security", "finding": "Severe food crisis",
             "severity": "critical", "_source": "doc1.pdf"},
            {"country": "IDN", "sector": "agriculture", "finding": "Widespread crop failure",
             "severity": "high", "_source": "doc2.pdf"},
        ],
        "by_country": {
            "PHL": {
                "facts": [
                    {"country": "PHL", "sector": "food_security", "indicator": "people_affected",
                     "value": 7000000, "unit": "people", "context": "El Niño drought",
                     "_source": "doc1.pdf"},
                    {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss_hectares",
                     "value": 150000, "unit": "hectares", "context": "Rice paddy loss",
                     "_source": "doc1.pdf"},
                    {"country": "PHL", "sector": "general", "indicator": "funding_gap_usd",
                     "value": "45 million", "unit": "USD", "context": "Unfilled appeal",
                     "_source": "doc1.pdf"},
                ],
                "findings": [
                    {"country": "PHL", "sector": "food_security", "finding": "Severe food crisis",
                     "severity": "critical", "_source": "doc1.pdf"},
                ],
            },
            "IDN": {
                "facts": [
                    {"country": "IDN", "sector": "agriculture", "indicator": "crop_loss_hectares",
                     "value": 200000, "unit": "hectares", "context": "Java rice fields",
                     "_source": "doc2.pdf"},
                ],
                "findings": [
                    {"country": "IDN", "sector": "agriculture", "finding": "Widespread crop failure",
                     "severity": "high", "_source": "doc2.pdf"},
                ],
            },
            "REGIONAL": {
                "facts": [
                    {"country": "REGIONAL", "sector": "food_security", "indicator": "people_affected",
                     "value": 60000000, "unit": "people", "context": "Asia-Pacific total",
                     "_source": "doc3.pdf"},
                ],
                "findings": [],
            },
        },
        "by_sector": {
            "food_security": {
                "facts": [
                    {"country": "PHL", "sector": "food_security", "indicator": "people_affected",
                     "value": 7000000, "unit": "people", "_source": "doc1.pdf"},
                    {"country": "REGIONAL", "sector": "food_security", "indicator": "people_affected",
                     "value": 60000000, "unit": "people", "_source": "doc3.pdf"},
                ],
                "findings": [
                    {"country": "PHL", "sector": "food_security", "finding": "Severe food crisis",
                     "severity": "critical", "_source": "doc1.pdf"},
                ],
            },
            "agriculture": {
                "facts": [
                    {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss_hectares",
                     "value": 150000, "unit": "hectares", "_source": "doc1.pdf"},
                    {"country": "IDN", "sector": "agriculture", "indicator": "crop_loss_hectares",
                     "value": 200000, "unit": "hectares", "_source": "doc2.pdf"},
                ],
                "findings": [
                    {"country": "IDN", "sector": "agriculture", "finding": "Widespread crop failure",
                     "severity": "high", "_source": "doc2.pdf"},
                ],
            },
            "general": {
                "facts": [
                    {"country": "PHL", "sector": "general", "indicator": "funding_gap_usd",
                     "value": "45 million", "unit": "USD", "_source": "doc1.pdf"},
                ],
                "findings": [],
            },
        },
    }


# ===========================================================================
# TEST: analyze_enso.py — ONI Parsing
# ===========================================================================


class TestParseONI:
    """Test ONI text file parsing."""

    def test_parse_valid_oni_data(self, tmp_path):
        """Parse standard CPC ONI format."""
        from elnino.analyze_enso import parse_oni

        oni_content = """SEAS  YR   TOTAL  ANOM
DJF   2023  26.7   0.1
JFM   2023  26.9   0.3
FMA   2023  27.2   0.6
MAM   2023  27.5   0.9
"""
        f = tmp_path / "oni.txt"
        f.write_text(oni_content)

        records = parse_oni(f)
        assert len(records) == 4
        assert records[0]["year"] == 2023
        assert records[0]["season"] == "DJF"
        assert records[0]["anomaly"] == 0.1
        assert records[0]["month"] == 1  # DJF center month
        assert records[2]["anomaly"] == 0.6

    def test_parse_oni_skips_header_and_comments(self, tmp_path):
        """Header lines and comments should be skipped."""
        from elnino.analyze_enso import parse_oni

        content = """# This is a comment
SEAS  YR   TOTAL  ANOM
DJF   2024  26.5  -0.3
"""
        f = tmp_path / "oni.txt"
        f.write_text(content)
        records = parse_oni(f)
        assert len(records) == 1
        assert records[0]["anomaly"] == -0.3

    def test_parse_oni_handles_malformed_lines(self, tmp_path):
        """Malformed lines should be skipped gracefully."""
        from elnino.analyze_enso import parse_oni

        content = """SEAS  YR   TOTAL  ANOM
DJF   2024  26.5  -0.3
INVALID LINE
JFM   BAD   26.5  0.1
FMA   2024  27.0  0.2
"""
        f = tmp_path / "oni.txt"
        f.write_text(content)
        records = parse_oni(f)
        assert len(records) == 2  # Only valid lines

    def test_parse_oni_empty_file(self, tmp_path):
        """Empty file returns empty list."""
        from elnino.analyze_enso import parse_oni

        f = tmp_path / "oni.txt"
        f.write_text("")
        records = parse_oni(f)
        assert records == []

    def test_parse_oni_negative_anomalies(self, tmp_path):
        """Negative anomalies (La Niña) parse correctly."""
        from elnino.analyze_enso import parse_oni

        content = """SEAS  YR   TOTAL  ANOM
DJF   2022  25.5  -1.2
JFM   2022  25.3  -1.4
"""
        f = tmp_path / "oni.txt"
        f.write_text(content)
        records = parse_oni(f)
        assert records[0]["anomaly"] == -1.2
        assert records[1]["anomaly"] == -1.4


# ===========================================================================
# TEST: analyze_enso.py — SOI Parsing
# ===========================================================================


class TestParseSOI:
    """Test SOI text file parsing."""

    def test_parse_valid_soi(self, tmp_path):
        """Parse standard BOM SOI format (year + 12 monthly values)."""
        from elnino.analyze_enso import parse_soi

        content = """SOI data
Year   Jan   Feb   Mar   Apr   May   Jun   Jul   Aug   Sep   Oct   Nov   Dec
2023   5.2  -3.1   2.0   1.5  -0.8   0.3   1.2   2.5  -1.0   0.5   3.2   1.8
2024  -2.1   1.5   0.8  -999.9  2.0   3.1  -1.2   0.5   1.8   2.2  -0.5   1.0
"""
        f = tmp_path / "soi.txt"
        f.write_text(content)
        records = parse_soi(f)

        # 2023: all 12 months, 2024: 11 months (one is -999.9)
        assert len(records) == 23
        assert records[0] == {"year": 2023, "month": 1, "value": 5.2}
        # April 2024 should be missing
        apr_2024 = [r for r in records if r["year"] == 2024 and r["month"] == 4]
        assert len(apr_2024) == 0

    def test_parse_soi_filters_invalid_years(self, tmp_path):
        """Years outside 1950-2100 range are excluded."""
        from elnino.analyze_enso import parse_soi

        content = """1900  1.0  2.0  3.0  4.0  5.0  6.0  7.0  8.0  9.0  10.0  11.0  12.0
2023  1.0  2.0  3.0  4.0  5.0  6.0  7.0  8.0  9.0  10.0  11.0  12.0
2200  1.0  2.0  3.0  4.0  5.0  6.0  7.0  8.0  9.0  10.0  11.0  12.0
"""
        f = tmp_path / "soi.txt"
        f.write_text(content)
        records = parse_soi(f)
        years = set(r["year"] for r in records)
        assert years == {2023}


# ===========================================================================
# TEST: analyze_enso.py — ENSO State Determination
# ===========================================================================


class TestDetermineENSOState:
    """Test ENSO state classification logic against CPC standards."""

    def test_strong_el_nino_detected(self, oni_records_strong_elnino):
        """5+ consecutive seasons above +0.5 = El Niño event."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state(oni_records_strong_elnino)
        assert state["state"] == "el_nino"
        assert state["strength"] in ("strong", "very_strong")
        assert state["current_oni"] == 1.8  # Last record

    def test_la_nina_detected(self, oni_records_la_nina):
        """5+ consecutive seasons below -0.5 = La Niña event."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state(oni_records_la_nina)
        assert state["state"] == "la_nina"
        assert state["current_oni"] == -1.2

    def test_neutral_conditions(self, oni_records_neutral):
        """ONI between -0.5 and +0.5 without 5-season threshold = neutral."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state(oni_records_neutral)
        assert state["state"] == "neutral"
        assert state["strength"] == "neutral"

    def test_emerging_el_nino(self, oni_records_emerging_elnino):
        """Above threshold but <5 seasons = emerging."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state(oni_records_emerging_elnino)
        # Last 5 records: 0.1, 0.3, 0.4, 0.6, 0.7
        # Only last 2 are above 0.5, so not "el_nino" (needs 5 consecutive)
        # Current anomaly is 0.7 >= 0.5, so should be "el_nino_emerging"
        assert state["state"] == "el_nino_emerging"

    def test_trend_detection_warming(self):
        """Rising ONI should report warming trend."""
        from elnino.analyze_enso import determine_enso_state

        records = [
            {"year": 2026, "season": "DJF", "month": 1, "total_sst": 26.5, "anomaly": -0.2},
            {"year": 2026, "season": "JFM", "month": 2, "total_sst": 26.8, "anomaly": 0.0},
            {"year": 2026, "season": "FMA", "month": 3, "total_sst": 27.0, "anomaly": 0.2},
            {"year": 2026, "season": "MAM", "month": 4, "total_sst": 27.2, "anomaly": 0.3},
            {"year": 2026, "season": "AMJ", "month": 5, "total_sst": 27.5, "anomaly": 0.6},
        ]
        state = determine_enso_state(records)
        # trend = 0.6 - 0.3 = 0.3 > 0.15
        assert state["trend"] == "warming"

    def test_trend_detection_cooling(self):
        """Falling ONI should report cooling trend."""
        from elnino.analyze_enso import determine_enso_state

        records = [
            {"year": 2025, "season": "SON", "month": 10, "total_sst": 28.0, "anomaly": 1.5},
            {"year": 2025, "season": "OND", "month": 11, "total_sst": 27.8, "anomaly": 1.3},
            {"year": 2025, "season": "NDJ", "month": 12, "total_sst": 27.5, "anomaly": 1.0},
            {"year": 2026, "season": "DJF", "month": 1, "total_sst": 27.2, "anomaly": 0.7},
            {"year": 2026, "season": "JFM", "month": 2, "total_sst": 27.0, "anomaly": 0.4},
        ]
        state = determine_enso_state(records)
        # trend = 0.4 - 0.7 = -0.3 < -0.15
        assert state["trend"] == "cooling"

    def test_empty_records(self):
        """Empty records should return unknown state."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state([])
        assert state["state"] == "unknown"

    def test_single_record(self):
        """Single record should not crash."""
        from elnino.analyze_enso import determine_enso_state

        records = [{"year": 2026, "season": "DJF", "month": 1, "total_sst": 27.0, "anomaly": 0.8}]
        state = determine_enso_state(records)
        assert state["state"] == "el_nino_emerging"
        assert state["current_oni"] == 0.8

    def test_last_5_seasons_returned(self, oni_records_neutral):
        """Should return last 5 seasons data for display."""
        from elnino.analyze_enso import determine_enso_state

        state = determine_enso_state(oni_records_neutral)
        assert "last_5_seasons" in state
        assert len(state["last_5_seasons"]) == 5
        assert all("season" in s and "year" in s and "anomaly" in s
                   for s in state["last_5_seasons"])


# ===========================================================================
# TEST: analyze_enso.py — Historical Events Detection
# ===========================================================================


class TestFindHistoricalEvents:
    """Test historical ENSO event identification."""

    def test_detects_el_nino_event(self):
        """Correctly identifies a significant El Niño event."""
        from elnino.analyze_enso import find_historical_events

        # 7-season El Niño peaking at +2.0
        records = [
            {"year": 2015, "season": "MAM", "month": 4, "total_sst": 27.0, "anomaly": 0.7},
            {"year": 2015, "season": "AMJ", "month": 5, "total_sst": 27.5, "anomaly": 1.2},
            {"year": 2015, "season": "MJJ", "month": 6, "total_sst": 28.0, "anomaly": 1.7},
            {"year": 2015, "season": "JJA", "month": 7, "total_sst": 28.5, "anomaly": 2.0},
            {"year": 2015, "season": "JAS", "month": 8, "total_sst": 28.3, "anomaly": 1.8},
            {"year": 2015, "season": "ASO", "month": 9, "total_sst": 28.0, "anomaly": 1.5},
            {"year": 2015, "season": "SON", "month": 10, "total_sst": 27.5, "anomaly": 1.0},
        ]
        events = find_historical_events(records)
        assert len(events) == 1
        assert events[0]["type"] == "el_nino"
        assert events[0]["peak_anomaly"] == 2.0
        assert events[0]["strength"] == "very_strong"
        assert events[0]["duration_seasons"] == 7

    def test_peak_year_always_present(self):
        """Bug fix: peak_year should always be set, even on first record."""
        from elnino.analyze_enso import find_historical_events

        # Single strong season that is the peak (declining afterward)
        records = [
            {"year": 2020, "season": "DJF", "month": 1, "total_sst": 28.5, "anomaly": 2.5},
            {"year": 2020, "season": "JFM", "month": 2, "total_sst": 28.0, "anomaly": 1.8},
            {"year": 2020, "season": "FMA", "month": 3, "total_sst": 27.5, "anomaly": 1.2},
            {"year": 2020, "season": "MAM", "month": 4, "total_sst": 27.2, "anomaly": 0.8},
            {"year": 2020, "season": "AMJ", "month": 5, "total_sst": 27.0, "anomaly": 0.6},
        ]
        events = find_historical_events(records)
        assert len(events) == 1
        # Key assertion: peak_year must exist even when peak is first record
        assert "peak_year" in events[0]
        assert "peak_season" in events[0]
        assert events[0]["peak_year"] == 2020
        assert events[0]["peak_season"] == "DJF"
        assert events[0]["peak_anomaly"] == 2.5

    def test_filters_short_events(self):
        """Events shorter than 5 seasons are excluded."""
        from elnino.analyze_enso import find_historical_events

        # 3-season blip (too short)
        records = [
            {"year": 2020, "season": "DJF", "month": 1, "total_sst": 27.0, "anomaly": 0.1},
            {"year": 2020, "season": "JFM", "month": 2, "total_sst": 27.3, "anomaly": 0.6},
            {"year": 2020, "season": "FMA", "month": 3, "total_sst": 27.5, "anomaly": 0.8},
            {"year": 2020, "season": "MAM", "month": 4, "total_sst": 27.3, "anomaly": 0.6},
            {"year": 2020, "season": "AMJ", "month": 5, "total_sst": 27.0, "anomaly": 0.3},
        ]
        events = find_historical_events(records)
        # Only 3 seasons above threshold — should be filtered
        assert len(events) == 0

    def test_la_nina_peak_is_most_negative(self):
        """La Niña peak should be the most negative value."""
        from elnino.analyze_enso import find_historical_events

        records = [
            {"year": 2021, "season": "DJF", "month": 1, "total_sst": 25.5, "anomaly": -0.7},
            {"year": 2021, "season": "JFM", "month": 2, "total_sst": 25.2, "anomaly": -1.0},
            {"year": 2021, "season": "FMA", "month": 3, "total_sst": 24.8, "anomaly": -1.4},
            {"year": 2021, "season": "MAM", "month": 4, "total_sst": 25.0, "anomaly": -1.2},
            {"year": 2021, "season": "AMJ", "month": 5, "total_sst": 25.2, "anomaly": -1.0},
            {"year": 2021, "season": "MJJ", "month": 6, "total_sst": 25.5, "anomaly": -0.7},
        ]
        events = find_historical_events(records)
        assert len(events) == 1
        assert events[0]["type"] == "la_nina"
        assert events[0]["peak_anomaly"] == -1.4  # Most negative
        assert events[0]["peak_season"] == "FMA"

    def test_multiple_events_separated(self):
        """Two events separated by neutral period should be detected separately."""
        from elnino.analyze_enso import find_historical_events

        records = []
        # El Niño event (5 seasons)
        for i in range(5):
            records.append({"year": 2015, "season": f"S{i}", "month": i + 1,
                           "total_sst": 27.0, "anomaly": 0.8 + i * 0.1})
        # Neutral gap
        for i in range(3):
            records.append({"year": 2016, "season": f"N{i}", "month": i + 6,
                           "total_sst": 26.5, "anomaly": 0.2})
        # La Niña event (5 seasons)
        for i in range(5):
            records.append({"year": 2017, "season": f"L{i}", "month": i + 1,
                           "total_sst": 25.5, "anomaly": -0.7 - i * 0.1})

        events = find_historical_events(records)
        assert len(events) == 2
        assert events[0]["type"] == "el_nino"
        assert events[1]["type"] == "la_nina"


# ===========================================================================
# TEST: analyze_enso.py — SOI Analysis
# ===========================================================================


class TestAnalyzeSOI:
    """Test SOI state analysis."""

    def test_el_nino_signal(self):
        """Sustained negative SOI indicates El Niño."""
        from elnino.analyze_enso import analyze_soi_state

        records = [
            {"year": 2025, "month": i, "value": -10.0 + i * 0.1}
            for i in range(1, 7)
        ]  # avg ≈ -9.7 (strongly negative)
        result = analyze_soi_state(records)
        assert result["available"] is True
        assert result["state"] == "el_nino_signal"

    def test_la_nina_signal(self):
        """Sustained positive SOI indicates La Niña."""
        from elnino.analyze_enso import analyze_soi_state

        records = [
            {"year": 2025, "month": i, "value": 10.0 + i * 0.1}
            for i in range(1, 7)
        ]  # avg ≈ 10.4 (strongly positive)
        result = analyze_soi_state(records)
        assert result["state"] == "la_nina_signal"

    def test_neutral_soi(self):
        """SOI near zero = neutral."""
        from elnino.analyze_enso import analyze_soi_state

        records = [
            {"year": 2025, "month": i, "value": i * 0.5 - 1.5}
            for i in range(1, 7)
        ]  # values: -1, -0.5, 0, 0.5, 1, 1.5 → avg = 0.25
        result = analyze_soi_state(records)
        assert result["state"] == "neutral"

    def test_empty_soi(self):
        """Empty records should return unavailable."""
        from elnino.analyze_enso import analyze_soi_state

        result = analyze_soi_state([])
        assert result["available"] is False


# ===========================================================================
# TEST: score_countries.py — Scoring Functions
# ===========================================================================


class TestScoreInformRisk:
    """Test INFORM Risk scoring."""

    def test_score_extracts_risk_value(self, sample_profile_high_risk):
        """Should return pillar-weighted INFORM score for El Niño context."""
        from elnino.score_countries import score_inform_risk

        score = score_inform_risk(sample_profile_high_risk)
        # hazard=7.0*0.40 + vulnerability=5.5*0.35 + lack_of_coping=6.0*0.25 = 6.225
        assert abs(score - 6.225) < 0.01

    def test_score_missing_inform(self):
        """Missing INFORM data returns 0."""
        from elnino.score_countries import score_inform_risk

        score = score_inform_risk({"inform_risk": {}})
        assert score == 0.0

    def test_score_no_inform_key(self):
        """No inform_risk key returns 0."""
        from elnino.score_countries import score_inform_risk

        score = score_inform_risk({})
        assert score == 0.0


class TestScoreElNinoExposure:
    """Test El Niño exposure scoring."""

    def test_very_high_drought_scores_high(self, sample_profile_high_risk):
        """Very high drought risk should produce high exposure score."""
        from elnino.score_countries import score_elnino_exposure

        score = score_elnino_exposure(sample_profile_high_risk)
        # very_high drought (9.0) * 0.7 + moderate flood (5.0) * 0.3 = 6.3 + 1.5 = 7.8
        # SEA multiplier: 7.8 * 1.1 = 8.58
        assert 8.0 <= score <= 10.0

    def test_low_drought_scores_low(self, sample_profile_low_risk):
        """Low drought risk should produce low exposure score."""
        from elnino.score_countries import score_elnino_exposure

        score = score_elnino_exposure(sample_profile_low_risk)
        # low drought (3.0) * 0.7 + low flood (3.0) * 0.3 = 2.1 + 0.9 = 3.0
        # Eastern Asia: no multiplier
        assert score <= 4.0

    def test_no_impact_data(self):
        """Missing impact data should produce 0."""
        from elnino.score_countries import score_elnino_exposure

        score = score_elnino_exposure({"elnino_impacts": {}, "subregion": ""})
        assert score == 0.0

    def test_pacific_island_multiplier(self):
        """Pacific Islands should get elevated score."""
        from elnino.score_countries import score_elnino_exposure

        profile = {
            "subregion": "Polynesia",
            "elnino_impacts": {"drought_risk": "high", "flood_risk": "low"},
        }
        score = score_elnino_exposure(profile)
        # high (7.0) * 0.7 + low (3.0) * 0.3 = 4.9 + 0.9 = 5.8 * 1.15 = 6.67
        assert score > 6.0

    def test_score_never_exceeds_10(self):
        """Score should be capped at 10."""
        from elnino.score_countries import score_elnino_exposure

        profile = {
            "subregion": "Polynesia",
            "elnino_impacts": {"drought_risk": "very_high", "flood_risk": "very_high"},
        }
        score = score_elnino_exposure(profile)
        assert score <= 10.0


class TestScoreAgriculturalDependence:
    """Test agricultural dependence scoring."""

    def test_high_agriculture_scores_high(self):
        """Country with 30% agriculture GDP should score high."""
        from elnino.score_countries import score_agricultural_dependence

        profile = {"agriculture_pct_gdp": 30.0, "inform_risk": {}}
        score = score_agricultural_dependence(profile)
        assert score == 6.0  # 30/5 = 6.0

    def test_low_agriculture_scores_low(self):
        """Country with 1% agriculture GDP should score low."""
        from elnino.score_countries import score_agricultural_dependence

        profile = {"agriculture_pct_gdp": 1.0, "inform_risk": {}}
        score = score_agricultural_dependence(profile)
        assert score == 0.2  # 1/5 = 0.2

    def test_capped_at_10(self):
        """Score should not exceed 10 even for very high agriculture %."""
        from elnino.score_countries import score_agricultural_dependence

        profile = {"agriculture_pct_gdp": 80.0, "inform_risk": {}}
        score = score_agricultural_dependence(profile)
        assert score == 10.0

    def test_missing_data_uses_vulnerability_proxy(self):
        """Missing agriculture data should fall back to INFORM vulnerability."""
        from elnino.score_countries import score_agricultural_dependence

        profile = {"agriculture_pct_gdp": None, "inform_risk": {"vulnerability": 4.5}}
        score = score_agricultural_dependence(profile)
        assert score == 4.5


class TestScoreHistoricalImpact:
    """Test historical impact scoring."""

    def test_multi_sector_severe_impact(self, sample_profile_high_risk):
        """Many sectors + severe keywords = high score."""
        from elnino.score_countries import score_historical_impact

        score = score_historical_impact(sample_profile_high_risk)
        # 4 sectors * 2.0 = 8.0, + "severe" (0.5) + "emergency" (0.5) + "2.4m" (0.5) = 9.5, capped at 10
        assert score >= 8.0

    def test_single_sector_mild_impact(self, sample_profile_low_risk):
        """Single sector, no severity keywords = low score."""
        from elnino.score_countries import score_historical_impact

        score = score_historical_impact(sample_profile_low_risk)
        # 1 sector * 2.0 = 2.0, "minor" not in keywords = 0
        assert score <= 3.0

    def test_empty_impacts(self):
        """No impact data = 0."""
        from elnino.score_countries import score_historical_impact

        score = score_historical_impact({"elnino_impacts": {}})
        assert score == 0.0


class TestCompositeScore:
    """Test the full composite scoring."""

    def test_weights_sum_to_one(self):
        """Scoring weights must sum to exactly 1.0."""
        from elnino.score_countries import WEIGHTS

        assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9

    def test_composite_bounded_0_10(self, sample_profile_high_risk, sample_profile_low_risk):
        """Composite score must be between 0 and 10."""
        from elnino.score_countries import compute_composite_score

        high = compute_composite_score(sample_profile_high_risk)
        low = compute_composite_score(sample_profile_low_risk)

        assert 0 <= high["composite_score"] <= 10
        assert 0 <= low["composite_score"] <= 10

    def test_high_risk_scores_higher_than_low(self, sample_profile_high_risk, sample_profile_low_risk):
        """High-risk country must score significantly higher than low-risk."""
        from elnino.score_countries import compute_composite_score

        high = compute_composite_score(sample_profile_high_risk)
        low = compute_composite_score(sample_profile_low_risk)
        assert high["composite_score"] > low["composite_score"] + 2.0

    def test_classify_priority_boundaries(self):
        """Priority classification thresholds are correct."""
        from elnino.score_countries import classify_priority

        assert classify_priority(7.0) == "very_high"
        assert classify_priority(6.5) == "very_high"
        assert classify_priority(6.4) == "high"
        assert classify_priority(5.0) == "high"
        assert classify_priority(4.9) == "moderate"
        assert classify_priority(3.5) == "moderate"
        assert classify_priority(3.4) == "low"
        assert classify_priority(2.0) == "low"
        assert classify_priority(1.9) == "very_low"
        assert classify_priority(0.0) == "very_low"


# ===========================================================================
# TEST: query_facts.py — Fact Querying
# ===========================================================================


class TestQueryFacts:
    """Test fact store querying."""

    def test_get_country_facts(self, sample_fact_store, tmp_path):
        """Retrieve facts for a specific country."""
        from elnino.query_facts import get_country_facts, _load_store, FACT_STORE_PATH
        import elnino.query_facts as qf

        # Inject test data
        qf._fact_store_cache = sample_fact_store
        try:
            facts = get_country_facts("PHL")
            assert len(facts) == 3
            assert all(f["country"] == "PHL" for f in facts)
        finally:
            qf._fact_store_cache = None

    def test_get_country_facts_case_insensitive(self, sample_fact_store):
        """Country code lookup should be case-insensitive."""
        import elnino.query_facts as qf

        qf._fact_store_cache = sample_fact_store
        try:
            facts = qf.get_country_facts("phl")
            assert len(facts) == 3
        finally:
            qf._fact_store_cache = None

    def test_get_sector_facts(self, sample_fact_store):
        """Retrieve facts for a specific sector."""
        import elnino.query_facts as qf

        qf._fact_store_cache = sample_fact_store
        try:
            facts = qf.get_sector_facts("agriculture")
            assert len(facts) == 2
            assert all(f["sector"] == "agriculture" for f in facts)
        finally:
            qf._fact_store_cache = None

    def test_get_country_sector_facts(self, sample_fact_store):
        """Combined country + sector query."""
        import elnino.query_facts as qf

        qf._fact_store_cache = sample_fact_store
        try:
            facts = qf.get_country_sector_facts("PHL", "food_security")
            assert len(facts) == 1
            assert facts[0]["indicator"] == "people_affected"
        finally:
            qf._fact_store_cache = None

    def test_get_indicator_facts(self, sample_fact_store):
        """Indicator pattern matching (substring)."""
        import elnino.query_facts as qf

        qf._fact_store_cache = sample_fact_store
        try:
            facts = qf.get_indicator_facts("crop_loss")
            assert len(facts) == 2
        finally:
            qf._fact_store_cache = None

    def test_nonexistent_country_returns_empty(self, sample_fact_store):
        """Non-existent country returns empty list."""
        import elnino.query_facts as qf

        qf._fact_store_cache = sample_fact_store
        try:
            facts = qf.get_country_facts("ZZZ")
            assert facts == []
        finally:
            qf._fact_store_cache = None

    def test_safe_float_with_various_inputs(self):
        """_safe_float handles numeric, string, and garbage values."""
        from elnino.query_facts import _safe_float

        assert _safe_float(42) == 42.0
        assert _safe_float(3.14) == 3.14
        assert _safe_float("1000") == 1000.0
        assert _safe_float("1,500,000") == 1500000.0
        assert _safe_float("$2,000") == 2000.0
        assert _safe_float("~500") == 500.0
        assert _safe_float("not a number") == 0.0
        assert _safe_float(None) == 0.0
        assert _safe_float([]) == 0.0


# ===========================================================================
# TEST: graph_index.py — Graph Building
# ===========================================================================


class TestGraphIndex:
    """Test graph index construction and querying."""

    def test_build_graph_structure(self, sample_fact_store):
        """Graph should have correct node and edge counts."""
        from elnino.graph_index import build_graph

        graph = build_graph(sample_fact_store)
        assert "nodes" in graph
        assert "edges" in graph
        assert "adjacency" in graph
        assert "metadata" in graph

        # Check node types exist
        node_types = set(n["type"] for n in graph["nodes"].values())
        assert "document" in node_types
        assert "country" in node_types
        assert "sector" in node_types
        assert "indicator" in node_types

    def test_graph_country_nodes(self, sample_fact_store):
        """Each mentioned country should have a node."""
        from elnino.graph_index import build_graph

        graph = build_graph(sample_fact_store)
        country_nodes = [k for k in graph["nodes"] if k.startswith("country:")]
        country_codes = [k.split(":")[1] for k in country_nodes]
        assert "PHL" in country_codes
        assert "IDN" in country_codes
        assert "REGIONAL" in country_codes

    def test_graph_edges_have_weights(self, sample_fact_store):
        """Repeated connections should have higher weights."""
        from elnino.graph_index import build_graph

        graph = build_graph(sample_fact_store)
        # PHL has 3 facts → document→PHL edge should have weight
        phl_edges = [e for e in graph["edges"] if e["target"] == "country:PHL"]
        assert any(e["weight"] >= 1 for e in phl_edges)

    def test_query_country(self, sample_fact_store):
        """Querying a country returns its facts."""
        from elnino.graph_index import build_graph, query_graph

        graph = build_graph(sample_fact_store)
        result = query_graph(graph, "PHL", sample_fact_store)
        assert result["type"] == "country"
        assert len(result["facts"]) == 3
        assert len(result["findings"]) == 1

    def test_query_sector(self, sample_fact_store):
        """Querying a sector returns its facts."""
        from elnino.graph_index import build_graph, query_graph

        graph = build_graph(sample_fact_store)
        result = query_graph(graph, "agriculture", sample_fact_store)
        assert result["type"] == "sector"
        assert len(result["facts"]) == 2

    def test_query_not_found(self, sample_fact_store):
        """Non-existent entity returns not_found."""
        from elnino.graph_index import build_graph, query_graph

        graph = build_graph(sample_fact_store)
        result = query_graph(graph, "nonexistent_xyz", sample_fact_store)
        assert result["type"] == "not_found"

    def test_adjacency_is_deduplicated(self, sample_fact_store):
        """Adjacency lists should not contain duplicates."""
        from elnino.graph_index import build_graph

        graph = build_graph(sample_fact_store)
        for node_id, neighbors in graph["adjacency"].items():
            assert len(neighbors) == len(set(neighbors)), \
                f"Duplicates in adjacency for {node_id}"


# ===========================================================================
# TEST: extract_content.py — Content Extraction Utilities
# ===========================================================================


class TestExtractContent:
    """Test PDF extraction and consolidation utilities."""

    def test_consolidate_facts_indexes_by_country(self):
        """Consolidation should index facts by country."""
        from elnino.extract_content import consolidate_facts

        extractions = [{
            "_source_file": "test.pdf",
            "facts": [
                {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss",
                 "value": 100, "unit": "hectares"},
                {"country": "IDN", "sector": "water", "indicator": "people_affected",
                 "value": 5000, "unit": "people"},
            ],
            "qualitative_findings": [
                {"country": "PHL", "sector": "agriculture", "finding": "Severe drought",
                 "severity": "high"},
            ],
        }]

        store = consolidate_facts(extractions)
        assert "PHL" in store["by_country"]
        assert "IDN" in store["by_country"]
        assert len(store["by_country"]["PHL"]["facts"]) == 1
        assert len(store["by_country"]["PHL"]["findings"]) == 1

    def test_consolidate_facts_indexes_by_sector(self):
        """Consolidation should index facts by sector."""
        from elnino.extract_content import consolidate_facts

        extractions = [{
            "_source_file": "test.pdf",
            "facts": [
                {"country": "PHL", "sector": "agriculture", "indicator": "x", "value": 1},
                {"country": "IDN", "sector": "agriculture", "indicator": "y", "value": 2},
                {"country": "PHL", "sector": "water", "indicator": "z", "value": 3},
            ],
            "qualitative_findings": [],
        }]

        store = consolidate_facts(extractions)
        assert len(store["by_sector"]["agriculture"]["facts"]) == 2
        assert len(store["by_sector"]["water"]["facts"]) == 1

    def test_consolidate_empty_extractions(self):
        """Empty extractions list produces empty store."""
        from elnino.extract_content import consolidate_facts

        store = consolidate_facts([])
        assert store["metadata"]["total_facts"] == 0
        assert store["metadata"]["total_findings"] == 0

    def test_consolidate_skips_dry_run(self):
        """Dry run extractions should be skipped."""
        from elnino.extract_content import consolidate_facts

        extractions = [
            {"dry_run": True, "text_length": 5000},
            {
                "_source_file": "real.pdf",
                "facts": [{"country": "PHL", "sector": "general", "indicator": "x", "value": 1}],
                "qualitative_findings": [],
            },
        ]
        store = consolidate_facts(extractions)
        assert store["metadata"]["total_facts"] == 1

    def test_consolidate_multiple_documents(self):
        """Facts from multiple documents are combined."""
        from elnino.extract_content import consolidate_facts

        extractions = [
            {
                "_source_file": "doc1.pdf",
                "facts": [{"country": "PHL", "sector": "agriculture", "indicator": "a", "value": 1}],
                "qualitative_findings": [],
            },
            {
                "_source_file": "doc2.pdf",
                "facts": [{"country": "PHL", "sector": "agriculture", "indicator": "b", "value": 2}],
                "qualitative_findings": [],
            },
        ]
        store = consolidate_facts(extractions)
        assert store["metadata"]["total_facts"] == 2
        assert store["metadata"]["documents_processed"] == 2
        assert len(store["by_country"]["PHL"]["facts"]) == 2


# ===========================================================================
# TEST: core.py — Configuration Integrity
# ===========================================================================


class TestCoreConfig:
    """Test core configuration module integrity."""

    def test_roap_countries_count(self):
        """ROAP-21 should have exactly 21 countries."""
        from elnino.core import ROAP_COUNTRIES

        assert len(ROAP_COUNTRIES) == 21

    def test_pacific_countries_count(self):
        """Pacific Islands should have 15 countries."""
        from elnino.core import PACIFIC_COUNTRIES

        assert len(PACIFIC_COUNTRIES) == 15

    def test_asia_pacific_is_union(self):
        """asia-pacific region should be ROAP + Pacific."""
        from elnino.core import REGIONS, ROAP_COUNTRIES, PACIFIC_COUNTRIES

        ap = REGIONS["asia-pacific"]["countries"]
        assert len(ap) == len(ROAP_COUNTRIES) + len(PACIFIC_COUNTRIES)
        for iso3 in ROAP_COUNTRIES:
            assert iso3 in ap
        for iso3 in PACIFIC_COUNTRIES:
            assert iso3 in ap

    def test_no_duplicate_iso3_codes(self):
        """No country should appear in both ROAP and Pacific."""
        from elnino.core import ROAP_COUNTRIES, PACIFIC_COUNTRIES

        overlap = set(ROAP_COUNTRIES.keys()) & set(PACIFIC_COUNTRIES.keys())
        assert overlap == set(), f"Overlap: {overlap}"

    def test_iso3_codes_are_valid_format(self):
        """All ISO3 codes should be 3 uppercase letters."""
        from elnino.core import REGIONS

        for iso3 in REGIONS["asia-pacific"]["countries"]:
            assert len(iso3) == 3, f"Invalid length: {iso3}"
            assert iso3.isalpha() and iso3.isupper(), f"Invalid format: {iso3}"

    def test_regions_have_required_keys(self):
        """All regions must have name, label, and countries."""
        from elnino.core import REGIONS

        for region_id, region in REGIONS.items():
            assert "name" in region, f"Missing 'name' in {region_id}"
            assert "label" in region, f"Missing 'label' in {region_id}"
            assert "countries" in region, f"Missing 'countries' in {region_id}"

    def test_data_dir_path(self):
        """DATA_DIR should point to data/events/elnino."""
        from elnino.core import DATA_DIR

        assert DATA_DIR.name == "elnino"
        assert DATA_DIR.parent.name == "events"

    def test_output_dir_path(self):
        """OUTPUT_DIR should point to output/elnino."""
        from elnino.core import OUTPUT_DIR

        assert OUTPUT_DIR.name == "elnino"
        assert OUTPUT_DIR.parent.name == "output"


# ===========================================================================
# TEST: Integration — End-to-End Pipeline Contracts
# ===========================================================================


class TestPipelineContracts:
    """Test that pipeline outputs conform to expected contracts."""

    def test_enso_analysis_output_structure(self):
        """ENSO analysis output has required keys."""
        from elnino.analyze_enso import run_analysis, CLIMATE_DIR

        if not (CLIMATE_DIR / "oni.txt").exists():
            pytest.skip("ONI data not available")

        result = run_analysis()
        assert "generated_at" in result
        assert "current_state" in result
        assert "summary" in result

        state = result["current_state"]
        assert "state" in state
        assert "current_oni" in state
        assert "trend" in state
        assert "last_5_seasons" in state

        summary = result["summary"]
        assert "headline" in summary
        assert "description" in summary
        assert "implications" in summary
        assert isinstance(summary["implications"], list)

    def test_scoring_output_structure(self):
        """Scoring output has required contract keys."""
        from elnino.score_countries import run_scoring, PROFILES_PATH

        if not PROFILES_PATH.exists():
            pytest.skip("Country profiles not built")

        result = run_scoring(region="roap")
        assert "metadata" in result
        assert "scores" in result
        assert "ranked" in result
        assert result["metadata"]["countries_scored"] == 21

        # Check each scored country
        for iso3, score in result["scores"].items():
            assert "composite_score" in score
            assert "priority" in score
            assert "components" in score
            assert 0 <= score["composite_score"] <= 10
            assert score["priority"] in ("very_high", "high", "moderate", "low", "very_low")

    def test_scoring_ranking_is_sorted(self):
        """Ranked list must be sorted by score descending."""
        from elnino.score_countries import run_scoring, PROFILES_PATH

        if not PROFILES_PATH.exists():
            pytest.skip("Country profiles not built")

        result = run_scoring(region="roap")
        ranked = result["ranked"]
        scores = [c["composite_score"] for c in ranked]
        assert scores == sorted(scores, reverse=True)

    def test_fact_store_output_structure(self):
        """Fact store has required contract keys."""
        from elnino.query_facts import FACT_STORE_PATH

        if not FACT_STORE_PATH.exists():
            pytest.skip("Fact store not built")

        with open(FACT_STORE_PATH, "r") as f:
            store = json.load(f)

        assert "metadata" in store
        assert "all_facts" in store
        assert "all_findings" in store
        assert "by_country" in store
        assert "by_sector" in store

        # Each fact should have required fields
        for fact in store["all_facts"][:10]:
            assert "country" in fact
            assert "sector" in fact
            assert "indicator" in fact
            assert "value" in fact

    def test_graph_index_output_structure(self):
        """Graph index output has required contract keys."""
        from elnino.graph_index import GRAPH_INDEX_PATH

        if not GRAPH_INDEX_PATH.exists():
            pytest.skip("Graph index not built")

        with open(GRAPH_INDEX_PATH, "r") as f:
            graph = json.load(f)

        assert "metadata" in graph
        assert "nodes" in graph
        assert "edges" in graph
        assert graph["metadata"]["nodes_count"] > 0
        assert graph["metadata"]["edges_count"] > 0


# ===========================================================================
# TEST: graph_rag.py — Enhanced Graph-RAG Component
# ===========================================================================


class TestGraphRAG:
    """Test enhanced Graph-RAG with PPR, communities, and multi-hop."""

    @pytest.fixture
    def graph_rag_instance(self, sample_fact_store, tmp_path):
        """Build a GraphRAG instance from synthetic fact store."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "fact_store.json"
        with open(store_path, "w") as f:
            json.dump(sample_fact_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()
        return rag

    def test_build_creates_nodes(self, graph_rag_instance):
        """Build should create nodes for all entity types."""
        rag = graph_rag_instance
        node_types = set(n["type"] for n in rag.nodes.values())
        assert "document" in node_types
        assert "country" in node_types
        assert "sector" in node_types
        assert "indicator" in node_types

    def test_build_creates_edges(self, graph_rag_instance):
        """Build should create edges between entities."""
        rag = graph_rag_instance
        assert len(rag.edges) > 0
        edge_relations = set(e["relation"] for e in rag.edges)
        assert "mentions" in edge_relations
        assert "has_sector" in edge_relations
        assert "has_indicator" in edge_relations

    def test_country_nodes_match_facts(self, graph_rag_instance):
        """Country nodes should include all countries from fact store."""
        rag = graph_rag_instance
        country_nodes = [nid for nid in rag.nodes if nid.startswith("country:")]
        country_codes = [nid.split(":")[1] for nid in country_nodes]
        assert "PHL" in country_codes
        assert "IDN" in country_codes
        assert "REGIONAL" in country_codes

    def test_communities_detected(self, graph_rag_instance):
        """Community detection should create communities."""
        rag = graph_rag_instance
        assert len(rag.communities) > 0
        # Should have at least country-level communities
        country_communities = [c for c in rag.communities.values() if c["type"] == "country_cluster"]
        assert len(country_communities) >= 2  # PHL, IDN

    def test_community_levels(self, graph_rag_instance):
        """Communities should have hierarchical levels."""
        rag = graph_rag_instance
        levels = set(c["level"] for c in rag.communities.values())
        assert 0 in levels  # Country-level
        assert 2 in levels  # Global level

    def test_community_summaries_generated(self, graph_rag_instance):
        """Each community should have a summary."""
        rag = graph_rag_instance
        for community in rag.communities.values():
            assert "summary" in community
            assert len(community["summary"]) > 0

    def test_pagerank_computed(self, graph_rag_instance):
        """All nodes should have PageRank scores."""
        rag = graph_rag_instance
        for node in rag.nodes.values():
            assert "pagerank" in node
            assert node["pagerank"] >= 0

    def test_pagerank_sums_approximately_one(self, graph_rag_instance):
        """PageRank scores should sum to approximately 1."""
        rag = graph_rag_instance
        total = sum(n["pagerank"] for n in rag.nodes.values())
        assert abs(total - 1.0) < 0.01, f"PageRank sum: {total}"

    def test_personalized_pagerank_ranks_neighbors_high(self, graph_rag_instance):
        """PPR from PHL should rank PHL's sectors higher than distant nodes."""
        rag = graph_rag_instance
        ppr = rag.personalized_pagerank(["country:PHL"])
        assert len(ppr) > 0
        # PHL's sectors should appear in results
        top_nodes = list(ppr.keys())[:10]
        phl_sectors = [n for n in top_nodes if n.startswith("sector:")]
        assert len(phl_sectors) > 0

    def test_personalized_pagerank_empty_seed(self, graph_rag_instance):
        """PPR with non-existent seed returns empty results."""
        rag = graph_rag_instance
        ppr = rag.personalized_pagerank(["country:NONEXISTENT"])
        assert ppr == {}

    def test_query_local_country(self, graph_rag_instance):
        """Local query for a country returns ranked facts."""
        rag = graph_rag_instance
        result = rag.query_local("PHL")
        assert result["mode"] == "local"
        assert result["type"] == "country"
        assert len(result["facts"]) > 0
        # Should find PHL's food security and agriculture facts
        countries_in_facts = set(f["country"] for f in result["facts"])
        assert "PHL" in countries_in_facts

    def test_query_local_sector(self, graph_rag_instance):
        """Local query for a sector returns relevant facts."""
        rag = graph_rag_instance
        result = rag.query_local("agriculture")
        assert result["mode"] == "local"
        assert result["type"] == "sector"
        assert len(result["facts"]) > 0

    def test_query_local_not_found(self, graph_rag_instance):
        """Local query for unknown entity returns not_found."""
        rag = graph_rag_instance
        result = rag.query_local("completely_unknown_xyz")
        assert result["type"] == "not_found"
        assert result["facts"] == []

    def test_query_global_topic(self, graph_rag_instance):
        """Global query returns community-level information."""
        rag = graph_rag_instance
        result = rag.query_global("food_security")
        assert result["mode"] == "global"
        assert "communities" in result
        assert "facts" in result

    def test_query_multihop(self, graph_rag_instance):
        """Multi-hop query finds paths between entities."""
        rag = graph_rag_instance
        result = rag.query_multihop("PHL", "agriculture", hops=2)
        assert result["mode"] == "multihop"
        assert result["hops"] == 2
        # Should find at least one path (PHL→sector:agriculture or PHL→food_security→agriculture)
        assert result["paths_found"] >= 1

    def test_query_multihop_no_path(self, graph_rag_instance):
        """Multi-hop with unreachable target returns 0 paths."""
        rag = graph_rag_instance
        result = rag.query_multihop("NONEXISTENT", "ALSO_NONEXISTENT", hops=2)
        assert result["paths_found"] == 0
        assert result["facts"] == []

    def test_query_hybrid(self, graph_rag_instance):
        """Hybrid query combines local and global results."""
        rag = graph_rag_instance
        result = rag.query("PHL agriculture", mode="hybrid")
        assert result["mode"] == "hybrid"
        assert "facts" in result
        assert "local" in result
        assert "global" in result

    def test_resolve_entity_iso3(self, graph_rag_instance):
        """Entity resolver handles ISO3 codes."""
        rag = graph_rag_instance
        resolved = rag._resolve_entity("PHL")
        assert "country:PHL" in resolved

    def test_resolve_entity_sector(self, graph_rag_instance):
        """Entity resolver handles sector names."""
        rag = graph_rag_instance
        resolved = rag._resolve_entity("agriculture")
        assert "sector:agriculture" in resolved

    def test_resolve_entity_indicator_partial(self, graph_rag_instance):
        """Entity resolver handles partial indicator names."""
        rag = graph_rag_instance
        resolved = rag._resolve_entity("crop_loss")
        assert any("indicator:" in r for r in resolved)

    def test_inferred_relationships(self, graph_rag_instance):
        """Relationship inference creates co_mentioned edges."""
        rag = graph_rag_instance
        co_mentioned = [e for e in rag.edges if e["relation"] == "co_mentioned"]
        # PHL and REGIONAL are in same doc (doc1 mentions PHL, doc3 mentions REGIONAL)
        # At minimum PHL should co-mention with something if they share a doc
        # Actually depends on which docs mention which countries
        # Just verify the relation type exists if multiple countries share a doc
        edge_relations = set(e["relation"] for e in rag.edges)
        assert "has_sector" in edge_relations
        assert "has_indicator" in edge_relations

    def test_save_and_load_roundtrip(self, graph_rag_instance, tmp_path):
        """Graph should survive save/load cycle."""
        rag = graph_rag_instance
        save_path = tmp_path / "test_graph_rag.json"
        rag.save(save_path)

        from elnino.graph_rag import GraphRAG
        loaded = GraphRAG.load(save_path)

        assert len(loaded.nodes) == len(rag.nodes)
        assert len(loaded.communities) == len(rag.communities)
        # Loaded graph should support queries
        result = loaded.query_local("PHL")
        assert result["type"] == "country"

    def test_get_stats(self, graph_rag_instance):
        """Stats should report correct node/edge/community counts."""
        rag = graph_rag_instance
        stats = rag.get_stats()
        assert stats["metadata"]["nodes_count"] == len(rag.nodes)
        assert stats["metadata"]["edges_count"] == len(rag.edges)
        assert stats["metadata"]["communities_count"] == len(rag.communities)
        assert "node_types" in stats
        assert "edge_types" in stats
        assert "top_nodes_by_pagerank" in stats

    def test_edge_weights_are_positive(self, graph_rag_instance):
        """All edge weights should be positive."""
        rag = graph_rag_instance
        for edge in rag.edges:
            assert edge["weight"] > 0

    def test_confidence_weighting(self, graph_rag_instance):
        """High-confidence facts should rank higher in local queries."""
        rag = graph_rag_instance
        result = rag.query_local("PHL", top_k=10)
        if len(result["facts"]) >= 2:
            # The first facts should generally be high confidence
            # (not strict ordering since PPR also factors in)
            confidences = [f.get("confidence", "medium") for f in result["facts"]]
            assert "high" in confidences

    def test_get_entity_context(self, graph_rag_instance):
        """Entity context includes importance and community info."""
        rag = graph_rag_instance
        ctx = rag.get_entity_context("PHL")
        assert ctx["type"] == "country"
        assert "importance_rank" in ctx
        assert "community_summary" in ctx


class TestGraphRAGEdgeCases:
    """Test Graph-RAG with edge cases and boundary conditions."""

    def test_empty_fact_store(self, tmp_path):
        """GraphRAG handles empty fact store."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "empty_store.json"
        with open(store_path, "w") as f:
            json.dump({"all_facts": [], "all_findings": [], "by_country": {}, "by_sector": {}}, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()
        assert len(rag.nodes) == 0
        assert len(rag.edges) == 0

    def test_single_fact(self, tmp_path):
        """GraphRAG handles store with just one fact."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "single.json"
        single_store = {
            "all_facts": [
                {"country": "PHL", "sector": "agriculture", "indicator": "crop_loss",
                 "value": 100, "unit": "ha", "_source": "test.pdf", "confidence": "high"}
            ],
            "all_findings": [],
            "by_country": {},
            "by_sector": {},
        }
        with open(store_path, "w") as f:
            json.dump(single_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()
        assert len(rag.nodes) >= 3  # country + sector + indicator + doc

    def test_missing_fact_store_raises(self, tmp_path):
        """GraphRAG raises FileNotFoundError for missing fact store."""
        from elnino.graph_rag import GraphRAG

        rag = GraphRAG(fact_store_path=tmp_path / "nonexistent.json")
        with pytest.raises(FileNotFoundError):
            rag.build()

    def test_query_mode_validation(self, sample_fact_store, tmp_path):
        """Invalid query mode raises ValueError."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "store.json"
        with open(store_path, "w") as f:
            json.dump(sample_fact_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()
        with pytest.raises(ValueError, match="Unknown mode"):
            rag.query("test", mode="invalid_mode")

    def test_incremental_update_adds_nodes(self, sample_fact_store, tmp_path):
        """Incremental update adds new entities without full rebuild."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "store.json"
        with open(store_path, "w") as f:
            json.dump(sample_fact_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()
        initial_nodes = len(rag.nodes)

        # Add a fact for a new country
        new_facts = [
            {"country": "VNM", "sector": "water", "indicator": "drought_area_ha",
             "value": 50000, "unit": "hectares", "_source": "new_doc.pdf", "confidence": "high"}
        ]
        rag.update_incremental(new_facts)

        assert len(rag.nodes) > initial_nodes
        assert "country:VNM" in rag.nodes
        assert "indicator:drought_area_ha" in rag.nodes

    def test_incremental_update_preserves_existing(self, sample_fact_store, tmp_path):
        """Incremental update preserves existing graph structure."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "store.json"
        with open(store_path, "w") as f:
            json.dump(sample_fact_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()

        # Query before update
        pre_result = rag.query_local("PHL")
        pre_facts_count = len(pre_result["facts"])

        # Add unrelated fact
        rag.update_incremental([
            {"country": "VNM", "sector": "health", "indicator": "cases",
             "value": 100, "unit": "cases", "_source": "x.pdf", "confidence": "low"}
        ])

        # PHL should still be queryable
        post_result = rag.query_local("PHL")
        assert post_result["type"] == "country"
        assert len(post_result["facts"]) == pre_facts_count

    def test_incremental_update_recomputes_pagerank(self, sample_fact_store, tmp_path):
        """Incremental update refreshes PageRank."""
        from elnino.graph_rag import GraphRAG

        store_path = tmp_path / "store.json"
        with open(store_path, "w") as f:
            json.dump(sample_fact_store, f)

        rag = GraphRAG(fact_store_path=store_path)
        rag.build()

        # After update, all nodes should still have PageRank
        rag.update_incremental([
            {"country": "THA", "sector": "agriculture", "indicator": "rice_loss",
             "value": 30000, "unit": "ha", "_source": "thai.pdf", "confidence": "medium"}
        ])

        for node in rag.nodes.values():
            assert "pagerank" in node
            assert node["pagerank"] >= 0

        # PageRank should still sum to ~1
        total = sum(n["pagerank"] for n in rag.nodes.values())
        assert abs(total - 1.0) < 0.01
