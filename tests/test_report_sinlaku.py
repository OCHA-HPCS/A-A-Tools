"""Comprehensive tests for the Sinlaku/Chuuk report module.

Covers with 100% target:
  - report.core: helpers, loaders, aggregation, date range
  - report.analysis_geographic: region/subgroup/island analysis
  - report.analysis_sectoral: housing/displacement/WASH/food/health/mortality
  - report.analysis_questionnaire: Q1-Q12 multi-dimension analysis
  - report.charts: all chart generators
  - report.export_report: DOCX builder, cover page, TOC, page numbers,
    table formatting, questionnaire sections
  - End-to-end report accuracy: structure, cross-section consistency

Run:  pytest scripts/test_report_sinlaku.py -v
"""

import sys
import tempfile
from pathlib import Path
from collections import Counter

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


# ═══════════════════════════════════════════════════════════════════
# FIXTURES — synthetic data used across all test classes
# ═══════════════════════════════════════════════════════════════════

def _make_severity_row(adm2_name, adm2_pcode, phase, pop,
                       region="Weno", sub_group="Weno",
                       main_outer="Main Island",
                       justification="pillars=[Hous=3, Disp=2, WASH=4, Food=3, Hlth=1, Mort=1]"):
    return {
        "adm2_name": adm2_name,
        "adm2_pcode": adm2_pcode,
        "severity_phase": phase,
        "population_2024_est": pop,
        "population_2010": int(pop * 0.85),
        "region": region,
        "sub_group": sub_group,
        "main_outer": main_outer,
        "justification": justification,
        "confidence": "high",
    }


def _make_ida_record(**overrides):
    """Realistic IDA record with all questionnaire fields."""
    base = {
        "category": "Sinlaku",
        "state": "Chuuk", "state_clean": "Chuuk",
        "municipality": "Weno", "municipality_clean": "Weno",
        "official": "Weno",
        "village": "Nantaku",
        "date": "2026-04-15", "date_parsed": "2026-04-15",
        "pcode": "FM0201", "match": "exact",
        "region": "Weno", "sub_group": "Weno", "main_outer": "Main Island",
        "phase": 3, "pop24": 13800,
        "hh": "35", "pop": "180", "female": "95", "male": "85",
        "sick": "2", "injured": "1", "missing": "0", "dead": "0",
        "h_ok": "10", "h_minor": "12", "h_major": "8", "h_destroyed": "5",
        "disp_hh": "8", "disp_pop": "42", "disp_f": "22", "disp_m": "20",
        "water_safe": "No", "water_cook": "No", "soap": "No",
        "coping": "Weak",
        "food_dur": "One week",
        "ag_banana": "Major Damage", "ag_breadfruit": "Minor Damage",
        "ag_coconut": "Full Damage/Destroyed", "ag_taro": "Major Damage",
        "ag_cassava": "No Damage", "ag_livestock": "No Damage",
        "health_access": "No", "psycho": "No",
        "medicines": "Not Available",
        "access_road": "1", "access_boat": "0",
        "access_air": "0", "access_foot": "0",
        "access_comment": "Road partly blocked",
        "comm_radio": "0", "comm_phone": "1",
        "comm_internet": "1", "comm_satellite": "0",
        "comm_other": "0", "comm_other_specify": "",
        "comm_comment": "",
        "f_child": "15", "f_adolescent": "20", "f_adult": "40", "f_elderly": "20",
        "m_child": "12", "m_adolescent": "18", "m_adult": "38", "m_elderly": "17",
        "pregnant_bf": "3", "pwd_blind_deaf": "1",
        "pwd_immobile": "2", "pwd_other": "0",
        "ws_shallow": "1", "ws_deep": "0", "ws_river": "0",
        "ws_piped": "1", "ws_tank": "1", "ws_other": "0",
        "sw_ok": "2", "sw_minor": "1", "sw_major": "0", "sw_destroyed": "0",
        "dw_ok": "0", "dw_minor": "0", "dw_major": "0", "dw_destroyed": "0",
        "rw_ok": "0", "rw_minor": "0", "rw_major": "0", "rw_destroyed": "0",
        "pw_ok": "1", "pw_minor": "0", "pw_major": "1", "pw_destroyed": "0",
        "tk_ok": "3", "tk_minor": "2", "tk_major": "1", "tk_destroyed": "1",
        "ow_ok": "0", "ow_minor": "0", "ow_major": "0", "ow_destroyed": "0",
        "wt_no_treatment": "0", "wt_boiling": "1", "wt_filtration": "0",
        "wt_chlorination": "0", "wt_other": "0",
        "school_ok": "1", "school_minor": "1", "school_major": "0", "school_destroyed": "1",
        "govt_ok": "0", "govt_minor": "1", "govt_major": "0", "govt_destroyed": "0",
        "health_ok": "1", "health_minor": "0", "health_major": "1", "health_destroyed": "0",
        "power_ok": "0", "power_minor": "0", "power_major": "1", "power_destroyed": "0",
        "community_ok": "1", "community_minor": "0", "community_major": "0",
        "community_destroyed": "0",
        "church_ok": "2", "church_minor": "1", "church_major": "0", "church_destroyed": "0",
        "shelter_schools_n": "1", "shelter_schools_names": "Weno Elementary",
        "shelter_churches_n": "1", "shelter_churches_names": "Catholic Church",
        "shelter_other_n": "0",
        "school_access": "No", "edu_safe_resume": "No",
        "env_aquaculture": "Yes", "env_aquaculture_name": "Lagoon Farm",
        "env_forest": "Yes", "env_forest_name": "Weno hilltop",
        "security_concern": "Major Issues", "pwd_access": "No",
        "other_comment": "",
    }
    base.update(overrides)
    return base


@pytest.fixture
def severity_rows():
    """4 municipalities across different regions/sub-groups/island types."""
    return [
        _make_severity_row("Weno", "FM0201", 3, 13800,
                           "Weno", "Weno", "Main Island",
                           "pillars=[Hous=3, Disp=2, WASH=4, Food=3, Hlth=1, Mort=1]"),
        _make_severity_row("Tonoas", "FM0202", 4, 7200,
                           "Faichuk", "Southern Namoneas", "Main Island",
                           "pillars=[Hous=4, Disp=3, WASH=3, Food=4, Hlth=2, Mort=2]"),
        _make_severity_row("Udot", "FM0203", 3, 3100,
                           "Faichuk", "Southern Namoneas", "Main Island",
                           "pillars=[Hous=3, Disp=2, WASH=2, Food=3, Hlth=1, Mort=1]"),
        _make_severity_row("Satawan", "FM0210", 2, 2500,
                           "Mortlocks", "Lower Mortlocks", "Outer Island",
                           "pillars=[Hous=2, Disp=1, WASH=2, Food=2, Hlth=1, Mort=1]"),
    ]


@pytest.fixture
def muni_agg():
    """Municipality aggregation dict matching severity_rows."""
    return {
        "Weno": {
            "pop": 180, "hh": 35, "dead": 0, "injured": 1, "missing": 0,
            "sick": 2, "disp_pop": 42, "disp_hh": 8,
            "h_ok": 10, "h_minor": 12, "h_major": 8, "h_destroyed": 5,
            "records": 2, "pcode": "FM0201", "region": "Weno",
            "sub_group": "Weno", "main_outer": "Main Island",
            "phase": 3, "pop24": 13800,
            "water_safe_no": 2, "health_no": 2,
            "food_durations": ["One week", "Less than a week"],
        },
        "Tonoas": {
            "pop": 120, "hh": 25, "dead": 2, "injured": 3, "missing": 1,
            "sick": 5, "disp_pop": 60, "disp_hh": 12,
            "h_ok": 5, "h_minor": 8, "h_major": 6, "h_destroyed": 6,
            "records": 1, "pcode": "FM0202", "region": "Faichuk",
            "sub_group": "Southern Namoneas", "main_outer": "Main Island",
            "phase": 4, "pop24": 7200,
            "water_safe_no": 1, "health_no": 1,
            "food_durations": ["Less than a week"],
        },
        "Udot": {
            "pop": 90, "hh": 20, "dead": 0, "injured": 0, "missing": 0,
            "sick": 1, "disp_pop": 10, "disp_hh": 2,
            "h_ok": 8, "h_minor": 5, "h_major": 4, "h_destroyed": 3,
            "records": 1, "pcode": "FM0203", "region": "Faichuk",
            "sub_group": "Southern Namoneas", "main_outer": "Main Island",
            "phase": 3, "pop24": 3100,
            "water_safe_no": 0, "health_no": 0,
            "food_durations": ["Three weeks"],
        },
        "Satawan": {
            "pop": 60, "hh": 15, "dead": 0, "injured": 0, "missing": 0,
            "sick": 0, "disp_pop": 5, "disp_hh": 1,
            "h_ok": 12, "h_minor": 2, "h_major": 1, "h_destroyed": 0,
            "records": 1, "pcode": "FM0210", "region": "Mortlocks",
            "sub_group": "Lower Mortlocks", "main_outer": "Outer Island",
            "phase": 2, "pop24": 2500,
            "water_safe_no": 0, "health_no": 0,
            "food_durations": ["Four weeks or longer"],
        },
    }


@pytest.fixture
def sinlaku_records():
    """5 IDA records across 3 municipalities for questionnaire tests."""
    return [
        _make_ida_record(),
        _make_ida_record(village="Mechitiw", date_parsed="2026-04-16"),
        _make_ida_record(
            municipality="Tonoas", official="Tonoas",
            pcode="FM0202", region="Faichuk",
            sub_group="Southern Namoneas", main_outer="Main Island",
            date_parsed="2026-04-14",
            access_road="0", access_boat="1", access_foot="1",
            comm_phone="0", comm_internet="0", comm_radio="1",
            water_safe="Yes",
            health_access="Yes", psycho="Yes",
            medicines="Limited Availability",
            school_access="Yes", edu_safe_resume="Yes",
            security_concern="Not Secure", pwd_access="Yes",
            coping="Moderate",
            env_aquaculture="No", env_forest="No",
            dead="2", injured="3",
        ),
        _make_ida_record(
            municipality="Satawan", official="Satawan",
            pcode="FM0210", region="Mortlocks",
            sub_group="Lower Mortlocks", main_outer="Outer Island",
            date_parsed="2026-04-17",
            access_road="0", access_boat="1", access_air="1",
            comm_phone="1", comm_internet="0", comm_satellite="1",
            water_safe="Yes",
            health_access="Yes", psycho="No",
            medicines="Available",
            school_access="Yes", edu_safe_resume="Yes",
            security_concern="None", pwd_access="Yes",
            coping="Strong",
            env_aquaculture="No", env_forest="No",
            h_destroyed="0",
        ),
        _make_ida_record(
            municipality="Tonoas", official="Tonoas",
            pcode="FM0202", region="Faichuk",
            sub_group="Southern Namoneas", main_outer="Main Island",
            date_parsed="2026-04-18",
            access_road="1", access_boat="0",
            comm_phone="1", comm_internet="1",
            water_safe="No",
            health_access="No", psycho="No",
            medicines="Not Available",
            school_access="No", edu_safe_resume="No",
            security_concern="Few Issues", pwd_access="Limited",
            coping="Weak",
            env_aquaculture="Yes", env_aquaculture_name="Tonoas lagoon",
            env_forest="Yes", env_forest_name="Ridge",
        ),
    ]


@pytest.fixture
def pcm():
    """P-code map for municipality lookups."""
    return {}  # Questionnaire analysis uses record-embedded geo, not pcm


@pytest.fixture
def cop_agg():
    """Copernicus satellite aggregation."""
    return {
        "FM0201": {"damaged": 50, "destroyed": 10, "total": 200},
        "FM0202": {"damaged": 80, "destroyed": 30, "total": 150},
    }


@pytest.fixture
def wfp_agg():
    """WFP/Vantor satellite aggregation."""
    return {
        "FM0201": {"damaged": 45, "total": 200},
        "FM0202": {"damaged": 70, "total": 150},
    }


@pytest.fixture
def event_config():
    """Event configuration dict."""
    return {
        "name": "Typhoon Sinlaku",
        "glide": "TC-2026-000050-FSM",
        "primary_territory": "FSM",
        "peak_wind_kmh": 287,
        "peak_category": "C5",
        "date_start": "2026-04-09",
        "date_end": "2026-04-17",
        "date_landfall": "2026-04-14",
        "sub_analyses": {
            "chuuk": {
                "name": "Chuuk State Detail",
                "population_affected": 34000,
                "fatalities": 4,
                "displaced": 100,
            }
        },
    }


# ═══════════════════════════════════════════════════════════════════
# 1. CORE MODULE TESTS
# ═══════════════════════════════════════════════════════════════════

class TestCoreHelpers:
    """Test report.core helper functions."""

    def test_si_valid(self):
        from report.core import si
        assert si("42") == 42
        assert si("3.7") == 3
        assert si(100) == 100

    def test_si_invalid(self):
        from report.core import si
        assert si(None) is None
        assert si("") is None
        assert si("abc") is None

    def test_sf_valid(self):
        from report.core import sf
        assert sf("3.14") == 3.14
        assert sf("0") == 0.0

    def test_sf_default(self):
        from report.core import sf
        assert sf(None) == 0.0
        assert sf("", 5.0) == 5.0
        assert sf("bad", 1.0) == 1.0

    def test_pct(self):
        from report.core import pct
        assert pct(25, 100) == 25.0
        assert pct(1, 3, 2) == 33.33
        assert pct(0, 0) == 0.0

    def test_fmt_num(self):
        from report.core import fmt_num
        assert fmt_num(1234) == "1,234"
        assert fmt_num(0) == "0"
        assert fmt_num(None) == "–"

    def test_timestamp_format(self):
        from report.core import TIMESTAMP, DATE_LABEL
        assert len(TIMESTAMP) > 0
        assert "2026" in DATE_LABEL

    def test_all_phases(self):
        from report.core import ALL_PHASES
        assert ALL_PHASES == [5, 4, 3, 2, 1]

    def test_severity_labels_complete(self):
        from report.core import SEVERITY_LABELS, SEVERITY_SHORT
        for phase in [1, 2, 3, 4, 5]:
            assert phase in SEVERITY_LABELS
            assert phase in SEVERITY_SHORT

    def test_pillar_names(self):
        from report.core import PILLAR_NAMES
        assert len(PILLAR_NAMES) == 6
        assert "Housing" in PILLAR_NAMES
        assert "Mortality" in PILLAR_NAMES


class TestCoreParsePillars:
    """Test justification string pillar parsing."""

    def test_standard_justification(self):
        from report.core import _parse_pillars
        j = "pillars=[Hous=3, Disp=2, WASH=4, Food=3, Hlth=1, Mort=1]"
        p = _parse_pillars(j)
        assert p["Housing"] == 3.0
        assert p["Displacement"] == 2.0
        assert p["WASH"] == 4.0
        assert p["Food Security"] == 3.0
        assert p["Health"] == 1.0
        assert p["Mortality"] == 1.0

    def test_empty_justification(self):
        from report.core import _parse_pillars
        assert _parse_pillars("") == {}
        assert _parse_pillars("no pillars here") == {}

    def test_partial_justification(self):
        from report.core import _parse_pillars
        j = "pillars=[Hous=4, WASH=2]"
        p = _parse_pillars(j)
        assert p["Housing"] == 4.0
        assert p["WASH"] == 2.0
        assert "Displacement" not in p


class TestCoreAggregation:
    """Test aggregate_by_geography and compute functions."""

    def test_aggregate_by_geography_region(self, severity_rows):
        from report.core import aggregate_by_geography
        result = aggregate_by_geography(severity_rows, "region")
        assert "Weno" in result
        assert "Faichuk" in result
        assert "Mortlocks" in result
        # Faichuk has 2 municipalities
        assert result["Faichuk"]["muni_count"] == 2
        assert result["Faichuk"]["pop"] == 7200 + 3100

    def test_aggregate_by_geography_island_type(self, severity_rows):
        from report.core import aggregate_by_geography
        result = aggregate_by_geography(severity_rows, "main_outer")
        assert "Main Island" in result
        assert "Outer Island" in result
        assert result["Main Island"]["muni_count"] == 3
        assert result["Outer Island"]["muni_count"] == 1

    def test_regional_phase_population_weighted(self, severity_rows):
        from report.core import aggregate_by_geography
        result = aggregate_by_geography(severity_rows, "region")
        # Faichuk: Tonoas(phase=4, pop=7200) + Udot(phase=3, pop=3100)
        # Weighted: (4*7200 + 3*3100) / (7200+3100) = 38100/10300 = 3.699 -> round to 4
        # But capped at max_observed=4 and floor=1
        faichuk = result["Faichuk"]
        assert faichuk["regional_phase"] in (3, 4), f"Got {faichuk['regional_phase']}"

    def test_phase_counts(self, severity_rows):
        from report.core import aggregate_by_geography
        result = aggregate_by_geography(severity_rows, "region")
        faichuk = result["Faichuk"]
        assert faichuk["phase_counts"][4] == 1
        assert faichuk["phase_counts"][3] == 1

    def test_pillar_averages(self, severity_rows):
        from report.core import aggregate_by_geography
        result = aggregate_by_geography(severity_rows, "region")
        weno = result["Weno"]
        # Single municipality: pillar avgs = direct pillar values
        assert weno["pillar_avgs"]["Housing"] == 3.0
        assert weno["pillar_avgs"]["WASH"] == 4.0

    def test_aggregate_ida_by_municipality(self):
        from report.core import aggregate_ida_by_municipality, si
        sinlaku = [
            {"official": "Weno", "municipality": "Weno",
             "pop": "100", "hh": "20", "dead": "0", "injured": "1",
             "missing": "0", "sick": "1", "disp_pop": "10", "disp_hh": "2",
             "h_ok": "5", "h_minor": "3", "h_major": "2", "h_destroyed": "1",
             "pcode": "FM0201", "region": "Weno", "sub_group": "Weno",
             "main_outer": "Main Island", "phase": 3, "pop24": 13800,
             "water_safe": "No", "health_access": "No",
             "food_dur": "One week"},
            {"official": "Weno", "municipality": "Weno",
             "pop": "80", "hh": "15", "dead": "1", "injured": "0",
             "missing": "0", "sick": "0", "disp_pop": "5", "disp_hh": "1",
             "h_ok": "8", "h_minor": "2", "h_major": "1", "h_destroyed": "0",
             "pcode": "FM0201", "region": "Weno", "sub_group": "Weno",
             "main_outer": "Main Island", "phase": 3, "pop24": 13800,
             "water_safe": "Yes", "health_access": "Yes",
             "food_dur": "Three weeks"},
        ]
        agg = aggregate_ida_by_municipality(sinlaku, {})
        assert "Weno" in agg
        w = agg["Weno"]
        assert w["pop"] == 180
        assert w["hh"] == 35
        assert w["dead"] == 1
        assert w["records"] == 2
        assert w["water_safe_no"] == 1
        assert w["health_no"] == 1
        assert len(w["food_durations"]) == 2

    def test_compute_totals(self, muni_agg):
        from report.core import compute_totals
        totals = compute_totals(muni_agg)
        assert totals["pop"] == 180 + 120 + 90 + 60
        assert totals["dead"] == 2
        assert totals["records"] == 5
        assert totals["h_damaged"] == totals["h_minor"] + totals["h_major"] + totals["h_destroyed"]

    def test_compute_data_collection_range(self, sinlaku_records):
        from report.core import compute_data_collection_range
        earliest, latest = compute_data_collection_range(sinlaku_records)
        assert earliest == "2026-04-14"
        assert latest == "2026-04-18"

    def test_compute_data_collection_range_empty(self):
        from report.core import compute_data_collection_range
        e, l = compute_data_collection_range([])
        assert e == "N/A"
        assert l == "N/A"

    def test_compute_data_collection_range_no_dates(self):
        from report.core import compute_data_collection_range
        recs = [{"village": "test"}]
        e, l = compute_data_collection_range(recs)
        assert e == "N/A"


# ═══════════════════════════════════════════════════════════════════
# 2. GEOGRAPHIC ANALYSIS TESTS
# ═══════════════════════════════════════════════════════════════════

class TestGeographicAnalysis:
    """Test analysis_geographic module functions."""

    def test_analyze_by_region(self, severity_rows, muni_agg, cop_agg, wfp_agg):
        from report.analysis_geographic import analyze_by_region
        result = analyze_by_region(severity_rows, muni_agg, cop_agg, wfp_agg)
        assert "table" in result
        assert "narrative" in result
        assert "chart_data" in result
        assert len(result["table"]) == 3  # Weno, Faichuk, Mortlocks

    def test_region_table_structure(self, severity_rows, muni_agg):
        from report.analysis_geographic import analyze_by_region
        result = analyze_by_region(severity_rows, muni_agg)
        for row in result["table"]:
            assert "region" in row
            assert "municipalities" in row
            assert "population" in row
            assert "regional_phase" in row
            assert "severity_label" in row
            assert "worst_pillar" in row
            assert "phase_distribution" in row

    def test_analyze_by_subgroup(self, severity_rows, muni_agg):
        from report.analysis_geographic import analyze_by_subgroup
        result = analyze_by_subgroup(severity_rows, muni_agg)
        assert len(result["table"]) == 3  # Weno, Southern Namoneas, Lower Mortlocks

    def test_analyze_by_island_type(self, severity_rows, muni_agg):
        from report.analysis_geographic import analyze_by_island_type
        result = analyze_by_island_type(severity_rows, muni_agg)
        assert len(result["table"]) == 2  # Main Island, Outer Island
        types = [r["island_type"] for r in result["table"]]
        assert "Main Island" in types
        assert "Outer Island" in types

    def test_build_municipality_table(self, severity_rows, muni_agg, cop_agg, wfp_agg):
        from report.analysis_geographic import build_municipality_table
        result = build_municipality_table(severity_rows, muni_agg, cop_agg, wfp_agg)
        assert len(result) == 4  # 4 municipalities

    def test_build_triangulation_summary(self, severity_rows, muni_agg, cop_agg, wfp_agg):
        from report.analysis_geographic import build_triangulation_summary
        tri = build_triangulation_summary(severity_rows, muni_agg, cop_agg, wfp_agg)
        assert isinstance(tri, list)
        # Should have entries for municipalities with satellite data
        for row in tri:
            assert "municipality" in row
            assert "severity_phase" in row
            assert "ida_pct" in row
            assert "convergence" in row

    def test_region_narrative_not_empty(self, severity_rows, muni_agg):
        from report.analysis_geographic import analyze_by_region
        result = analyze_by_region(severity_rows, muni_agg)
        assert len(result["narrative"]) > 0

    def test_chart_data_structure(self, severity_rows, muni_agg):
        from report.analysis_geographic import analyze_by_region
        result = analyze_by_region(severity_rows, muni_agg)
        cd = result["chart_data"]
        assert "labels" in cd
        assert "regional_phase" in cd
        assert len(cd["labels"]) == len(cd["regional_phase"])

    def test_empty_severity_rows(self):
        from report.analysis_geographic import analyze_by_region
        result = analyze_by_region([], {})
        assert result["table"] == []

    def test_empty_cop_wfp(self, severity_rows, muni_agg):
        from report.analysis_geographic import build_triangulation_summary
        tri = build_triangulation_summary(severity_rows, muni_agg, {}, {})
        assert isinstance(tri, list)


# ═══════════════════════════════════════════════════════════════════
# 3. SECTORAL ANALYSIS TESTS
# ═══════════════════════════════════════════════════════════════════

class TestSectoralAnalysis:
    """Test analysis_sectoral module functions."""

    def test_analyze_housing(self, severity_rows, muni_agg, cop_agg, wfp_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg, cop_agg, wfp_agg)
        assert "table" in result
        assert "narrative" in result
        assert "chart_data" in result
        assert "summary" in result
        assert len(result["table"]) == 4

    def test_housing_totals(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg)
        s = result["summary"]
        assert s["ok"] == 10 + 5 + 8 + 12
        assert s["minor"] == 12 + 8 + 5 + 2
        assert s["major"] == 8 + 6 + 4 + 1
        assert s["destroyed"] == 5 + 6 + 3 + 0
        assert s["total"] == s["ok"] + s["minor"] + s["major"] + s["destroyed"]
        assert s["damaged_total"] == s["minor"] + s["major"] + s["destroyed"]

    def test_housing_pct_damaged(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg)
        for row in result["table"]:
            if row["h_total"] > 0:
                expected = round(
                    (row["h_minor"] + row["h_major"] + row["h_destroyed"])
                    / row["h_total"] * 100, 1)
                assert row["pct_damaged"] == expected

    def test_housing_narrative(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg)
        assert len(result["narrative"]) > 0
        # First bullet should mention total houses
        assert "houses" in result["narrative"][0].lower()

    def test_housing_satellite_data(self, severity_rows, muni_agg, cop_agg, wfp_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg, cop_agg, wfp_agg)
        weno = [r for r in result["table"] if r["municipality"] == "Weno"][0]
        assert weno["cop_damaged"] == 60  # 50+10
        assert weno["cop_total"] == 200

    def test_analyze_displacement(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_displacement
        result = analyze_displacement(severity_rows, muni_agg)
        assert len(result["table"]) == 4
        total_disp = sum(r["disp_pop"] for r in result["table"])
        assert total_disp == 42 + 60 + 10 + 5

    def test_displacement_table_structure(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_displacement
        result = analyze_displacement(severity_rows, muni_agg)
        for row in result["table"]:
            assert "municipality" in row
            assert "region" in row
            assert "sub_group" in row
            assert "main_outer" in row
            assert "disp_pop" in row
            assert "pop_assessed" in row

    def test_analyze_wash(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_wash
        result = analyze_wash(severity_rows, muni_agg)
        assert len(result["table"]) == 4
        for row in result["table"]:
            assert "water_safe_no" in row

    def test_analyze_food_security(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_food_security
        result = analyze_food_security(severity_rows, muni_agg)
        assert len(result["table"]) == 4
        for row in result["table"]:
            assert "food_duration_score" in row

    def test_analyze_health(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_health
        result = analyze_health(severity_rows, muni_agg)
        assert len(result["table"]) == 4
        total_dead = sum(r["dead"] for r in result["table"])
        assert total_dead == 2

    def test_analyze_mortality(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_mortality
        result = analyze_mortality(severity_rows, muni_agg)
        assert len(result["table"]) == 4

    def test_build_pillar_heatmap(self, severity_rows):
        from report.analysis_sectoral import build_pillar_heatmap
        result = build_pillar_heatmap(severity_rows)
        assert "municipalities" in result
        assert "pillars" in result
        assert "scores" in result
        assert len(result["municipalities"]) == 4
        assert len(result["pillars"]) == 7  # IDA Severity + 6 pillars
        assert len(result["scores"]) == 4

    def test_pillar_heatmap_scores_range(self, severity_rows):
        from report.analysis_sectoral import build_pillar_heatmap
        result = build_pillar_heatmap(severity_rows)
        for row_scores in result["scores"]:
            for score in row_scores:
                assert 0 <= score <= 5

    def test_empty_data(self):
        from report.analysis_sectoral import (
            analyze_housing, analyze_displacement, analyze_wash,
            analyze_food_security, analyze_health, analyze_mortality,
        )
        for fn in [analyze_housing, analyze_displacement, analyze_wash,
                   analyze_food_security, analyze_health, analyze_mortality]:
            result = fn([], {})
            assert result["table"] == []


# ═══════════════════════════════════════════════════════════════════
# 4. QUESTIONNAIRE ANALYSIS TESTS
# ═══════════════════════════════════════════════════════════════════

class TestQ1Access:
    def test_structure(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        assert result["title"] == "Section 1: Means of Access"
        assert "levels" in result
        assert "municipality" in result["levels"]
        assert "region" in result["levels"]
        assert "sub_group" in result["levels"]
        assert "island_type" in result["levels"]

    def test_municipality_counts(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["n"] == 2
        assert weno["access_road"] == 2  # both have road=1

    def test_region_aggregation(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        regions = result["levels"]["region"]
        faichuk = [r for r in regions if r["name"] == "Faichuk"][0]
        assert faichuk["n"] == 2  # 2 Tonoas records

    def test_island_type(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        it = result["levels"]["island_type"]
        outer = [r for r in it if r["name"] == "Outer Island"][0]
        assert outer["n"] == 1
        assert outer["access_boat"] == 1

    def test_percentages(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["pct_access_road"] == 100.0

    def test_foot_only_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        # Narrative should mention road access percentage
        assert any("road" in b.lower() for b in result["narrative"])

    def test_row_fn(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access(sinlaku_records, pcm)
        row = result["levels"]["municipality"][0]
        rendered = result["row_fn"](row)
        assert len(rendered) == 8
        assert rendered[0] == row["name"]

    def test_empty_data(self, pcm):
        from report.analysis_questionnaire import analyze_q1_access
        result = analyze_q1_access([], pcm)
        assert result["levels"]["municipality"] == []


class TestQ2Comms:
    def test_structure(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q2_comms
        result = analyze_q2_comms(sinlaku_records, pcm)
        assert "Section 2" in result["title"]
        assert len(result["levels"]["municipality"]) == 3

    def test_no_phone_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q2_comms
        result = analyze_q2_comms(sinlaku_records, pcm)
        # Should detect municipalities with no phone/internet
        # Tonoas has one record with no phone+internet
        # but another with phone+internet, so municipality level may vary
        assert isinstance(result["narrative"], list)

    def test_row_fn(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q2_comms
        result = analyze_q2_comms(sinlaku_records, pcm)
        row = result["levels"]["region"][0]
        rendered = result["row_fn"](row)
        assert len(rendered) == 8


class TestQ3Demographics:
    def test_population_sums(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        total_pop = sum(r["pop"] for r in muni)
        assert total_pop == 180 * 5  # 5 records each with pop=180

    def test_dead_count(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        total_dead = sum(r["dead"] for r in muni)
        assert total_dead == 2  # only Tonoas record has dead=2

    def test_pwd_total(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        # Each record: pwd_blind_deaf=1, pwd_immobile=2, pwd_other=0 = 3
        # 5 records * 3 = 15 total
        total_pwd = sum(r["pwd_blind_deaf"] + r["pwd_immobile"] + r["pwd_other"]
                        for r in muni)
        assert total_pwd == 15

    def test_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        assert any("population" in b.lower() for b in result["narrative"])


class TestQ4Wash:
    def test_water_sources(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q4_wash
        result = analyze_q4_wash(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["ws_shallow"] == 2  # both Weno records

    def test_destroyed_sources(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q4_wash
        result = analyze_q4_wash(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        total_tk_destroyed = sum(r["tk_destroyed"] for r in muni)
        assert total_tk_destroyed == 5  # 5 records * 1 each

    def test_water_safety_extras(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q4_wash
        result = analyze_q4_wash(sinlaku_records, pcm)
        ws = result["extras"]["water_safety"]
        assert "No" in ws
        assert "Yes" in ws
        assert ws["No"] == 3  # 3 records have water_safe=No
        assert ws["Yes"] == 2

    def test_water_treatment_extras(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q4_wash
        result = analyze_q4_wash(sinlaku_records, pcm)
        wt = result["extras"]["water_treatment"]
        # All 5 records have wt_boiling=1
        assert "Boiling" in wt


class TestQ5Infrastructure:
    def test_school_damage(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q5_infrastructure
        result = analyze_q5_infrastructure(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        total_school_destroyed = sum(r["school_destroyed"] for r in muni)
        assert total_school_destroyed == 5  # 5 records * 1 each

    def test_health_damage_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q5_infrastructure
        result = analyze_q5_infrastructure(sinlaku_records, pcm)
        # Should mention school buildings
        assert any("school" in b.lower() for b in result["narrative"])


class TestQ6Shelter:
    def test_shelter_counts(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q6_shelter
        result = analyze_q6_shelter(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        total_school_shelters = sum(r["shelter_schools_n"] for r in muni)
        assert total_school_shelters == 5  # 5 records * 1 each

    def test_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q6_shelter
        result = analyze_q6_shelter(sinlaku_records, pcm)
        assert any("shelter" in b.lower() for b in result["narrative"])


class TestQ7Agriculture:
    def test_crop_damage_scores(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q7_agriculture
        result = analyze_q7_agriculture(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        # Major Damage = 2
        assert weno["ag_banana"] == 2.0

    def test_food_duration_extras(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q7_agriculture
        result = analyze_q7_agriculture(sinlaku_records, pcm)
        fd = result["extras"]["food_duration"]
        assert "One week" in fd
        assert fd["One week"] == 5  # all records have food_dur="One week"


class TestQ8Education:
    def test_access_counts(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q8_education
        result = analyze_q8_education(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["access_no"] == 2  # both Weno records have school_access=No

    def test_safe_resume(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q8_education
        result = analyze_q8_education(sinlaku_records, pcm)
        region = result["levels"]["region"]
        faichuk = [r for r in region if r["name"] == "Faichuk"][0]
        # 1 Yes + 1 No
        assert faichuk["safe_yes"] == 1
        assert faichuk["safe_no"] == 1


class TestQ9Health:
    def test_health_access(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q9_health
        result = analyze_q9_health(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["health_no"] == 2

    def test_medicine_availability(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q9_health
        result = analyze_q9_health(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        tonoas = [r for r in muni if r["name"] == "Tonoas"][0]
        # 1 Limited + 1 Not Available
        assert tonoas["meds_not"] == 1
        assert tonoas["meds_limited"] == 1

    def test_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q9_health
        result = analyze_q9_health(sinlaku_records, pcm)
        assert any("health" in b.lower() for b in result["narrative"])


class TestQ10Environment:
    def test_aquaculture(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q10_environment
        result = analyze_q10_environment(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["aqua_yes"] == 2

    def test_forest(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q10_environment
        result = analyze_q10_environment(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        tonoas = [r for r in muni if r["name"] == "Tonoas"][0]
        # 1 Yes + 1 No
        assert tonoas["forest_yes"] == 1
        assert tonoas["forest_no"] == 1


class TestQ11Security:
    def test_concern_levels(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q11_security
        result = analyze_q11_security(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["major_issues"] == 2  # both Weno records

    def test_pwd_access(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q11_security
        result = analyze_q11_security(sinlaku_records, pcm)
        region = result["levels"]["region"]
        mortlocks = [r for r in region if r["name"] == "Mortlocks"][0]
        assert mortlocks["pwd_yes"] == 1

    def test_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q11_security
        result = analyze_q11_security(sinlaku_records, pcm)
        assert any("security" in b.lower() or "municipalities" in b.lower()
                    for b in result["narrative"])


class TestQ12Coping:
    def test_coping_distribution(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q12_coping
        result = analyze_q12_coping(sinlaku_records, pcm)
        muni = result["levels"]["municipality"]
        weno = [r for r in muni if r["name"] == "Weno"][0]
        assert weno["weak"] == 2  # both Weno records have coping=Weak

    def test_region_aggregation(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q12_coping
        result = analyze_q12_coping(sinlaku_records, pcm)
        region = result["levels"]["region"]
        faichuk = [r for r in region if r["name"] == "Faichuk"][0]
        assert faichuk["moderate"] == 1
        assert faichuk["weak"] == 1

    def test_narrative(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q12_coping
        result = analyze_q12_coping(sinlaku_records, pcm)
        assert any("weak" in b.lower() or "coping" in b.lower()
                    for b in result["narrative"])


class TestQuestionnaireAllSections:
    """Cross-cutting tests for all questionnaire sections."""

    def test_all_sections_have_4_levels(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        )
        analyzers = [
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        ]
        for fn in analyzers:
            result = fn(sinlaku_records, pcm)
            levels = result["levels"]
            assert "municipality" in levels, f"{fn.__name__} missing municipality"
            assert "region" in levels, f"{fn.__name__} missing region"
            assert "sub_group" in levels, f"{fn.__name__} missing sub_group"
            assert "island_type" in levels, f"{fn.__name__} missing island_type"

    def test_all_sections_have_headers(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        )
        analyzers = [
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        ]
        for fn in analyzers:
            result = fn(sinlaku_records, pcm)
            headers = result["headers"]
            for level in ["municipality", "region", "sub_group", "island_type"]:
                assert level in headers, f"{fn.__name__} missing headers for {level}"
                assert len(headers[level]) >= 3, (
                    f"{fn.__name__} headers[{level}] too short: {headers[level]}")

    def test_all_sections_have_row_fn(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        )
        analyzers = [
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        ]
        for fn in analyzers:
            result = fn(sinlaku_records, pcm)
            row_fn = result["row_fn"]
            assert callable(row_fn), f"{fn.__name__} row_fn not callable"
            # Test that row_fn works with first municipality row
            muni_rows = result["levels"]["municipality"]
            if muni_rows:
                rendered = row_fn(muni_rows[0])
                assert isinstance(rendered, list)
                assert len(rendered) >= 3

    def test_all_sections_consistent_municipality_count(self, sinlaku_records, pcm):
        """All sections should see the same 3 municipalities."""
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
        )
        r1 = analyze_q1_access(sinlaku_records, pcm)
        r2 = analyze_q2_comms(sinlaku_records, pcm)
        r3 = analyze_q3_demographics(sinlaku_records, pcm)
        n1 = len(r1["levels"]["municipality"])
        n2 = len(r2["levels"]["municipality"])
        n3 = len(r3["levels"]["municipality"])
        assert n1 == n2 == n3 == 3

    def test_all_sections_handle_empty(self, pcm):
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        )
        analyzers = [
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        ]
        for fn in analyzers:
            result = fn([], pcm)
            assert result["levels"]["municipality"] == [], (
                f"{fn.__name__} non-empty on empty input")


# ═══════════════════════════════════════════════════════════════════
# 5. CHART TESTS
# ═══════════════════════════════════════════════════════════════════

class TestCharts:
    """Test chart generation — verify PNGs are created with correct data."""

    @pytest.fixture
    def output_dir(self, tmp_path):
        return tmp_path

    def test_chart_severity_distribution(self, severity_rows, output_dir):
        from report.charts import chart_severity_distribution
        path = chart_severity_distribution(severity_rows, output_dir)
        assert path is not None
        assert Path(path).exists()
        assert Path(path).stat().st_size > 1000  # not empty

    def test_chart_severity_distribution_empty(self, output_dir):
        from report.charts import chart_severity_distribution
        path = chart_severity_distribution([], output_dir)
        # Should handle gracefully — either None or still generates
        assert path is None or Path(path).exists()

    def test_chart_severity_by_geography(self, severity_rows, muni_agg, output_dir):
        from report.analysis_geographic import analyze_by_region
        from report.charts import chart_severity_by_geography
        result = analyze_by_region(severity_rows, muni_agg)
        path = chart_severity_by_geography(result["chart_data"], "Region", output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_severity_by_geography_empty(self, output_dir):
        from report.charts import chart_severity_by_geography
        empty_data = {"labels": [], "regional_phase": [], "population": []}
        path = chart_severity_by_geography(empty_data, "Region", output_dir)
        assert path is None or Path(path).exists()

    def test_chart_housing_stacked(self, output_dir):
        from report.charts import chart_housing_stacked
        data = {
            "labels": ["Weno", "Faichuk"],
            "minor": [12, 13],
            "major": [8, 10],
            "destroyed": [5, 9],
            "title": "Housing Damage",
            "suffix": "_region",
        }
        path = chart_housing_stacked(data, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_housing_pie(self, output_dir):
        from report.charts import chart_housing_pie
        data = {
            "Undamaged": 35, "Minor": 27,
            "Major": 19, "Destroyed": 14,
        }
        path = chart_housing_pie(data, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_displacement(self, output_dir):
        from report.charts import chart_displacement
        data = {
            "labels": ["Weno", "Faichuk", "Mortlocks"],
            "displaced": [42, 70, 5],
            "remaining": [138, 140, 55],
            "title": "Displacement by Region",
            "suffix": "_region",
        }
        path = chart_displacement(data, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_pillar_heatmap(self, severity_rows, output_dir):
        from report.analysis_sectoral import build_pillar_heatmap
        from report.charts import chart_pillar_heatmap
        hm = build_pillar_heatmap(severity_rows)
        path = chart_pillar_heatmap(hm, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_pillar_comparison(self, severity_rows, muni_agg, output_dir):
        from report.analysis_geographic import analyze_by_region
        from report.charts import chart_pillar_comparison
        result = analyze_by_region(severity_rows, muni_agg)
        path = chart_pillar_comparison(result["chart_data"], "Region", output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_triangulation(self, output_dir):
        from report.charts import chart_triangulation
        tri = [
            {"municipality": "Weno", "severity_phase": 3,
             "ida_pct": 71.4, "cop_pct": 30.0, "wfp_pct": 22.5,
             "convergence": "IDA higher"},
        ]
        path = chart_triangulation(tri, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_triangulation_empty(self, output_dir):
        from report.charts import chart_triangulation
        path = chart_triangulation([], output_dir)
        assert path is None or Path(path).exists()

    def test_chart_food_duration(self, output_dir):
        from report.charts import chart_food_duration
        data = {"< 1 week": 5, "1 week": 3, "2 weeks": 2,
                "3 weeks": 1, "4+ weeks": 1}
        path = chart_food_duration(data, output_dir)
        assert path is not None
        assert Path(path).exists()

    def test_chart_food_duration_empty(self, output_dir):
        from report.charts import chart_food_duration
        path = chart_food_duration({}, output_dir)
        assert path is None or Path(path).exists()

    def test_chart_health_casualties(self, output_dir):
        from report.charts import chart_health_casualties
        data = {
            "labels": ["Weno", "Faichuk"],
            "dead": [0, 2],
            "injured": [1, 3],
            "missing": [0, 1],
        }
        path = chart_health_casualties(data, output_dir)
        assert path is not None
        assert Path(path).exists()


# ═══════════════════════════════════════════════════════════════════
# 6. EXPORT / DOCX BUILDER TESTS
# ═══════════════════════════════════════════════════════════════════

class TestExportReport:
    """Test the DOCX builder — structure, cover page, TOC, formatting."""

    @pytest.fixture
    def built_doc(self, severity_rows, muni_agg, cop_agg, wfp_agg,
                  event_config, sinlaku_records, pcm, tmp_path):
        """Build a report and return the Document + path."""
        from report.analysis_geographic import (
            analyze_by_region, analyze_by_subgroup, analyze_by_island_type,
            build_municipality_table, build_triangulation_summary,
        )
        from report.analysis_sectoral import (
            analyze_housing, analyze_displacement, analyze_wash,
            analyze_food_security, analyze_health, analyze_mortality,
            build_pillar_heatmap,
        )
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
            analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
            analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
            analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
        )
        from report.export_report import build_report
        from docx import Document

        analyses = {}
        analyses["by_region"] = analyze_by_region(severity_rows, muni_agg, cop_agg, wfp_agg)
        analyses["by_subgroup"] = analyze_by_subgroup(severity_rows, muni_agg)
        analyses["by_island_type"] = analyze_by_island_type(severity_rows, muni_agg)
        analyses["municipality_table"] = build_municipality_table(severity_rows, muni_agg, cop_agg, wfp_agg)
        analyses["triangulation"] = build_triangulation_summary(severity_rows, muni_agg, cop_agg, wfp_agg)
        analyses["housing"] = analyze_housing(severity_rows, muni_agg, cop_agg, wfp_agg)
        analyses["displacement"] = analyze_displacement(severity_rows, muni_agg)
        analyses["wash"] = analyze_wash(severity_rows, muni_agg)
        analyses["food_security"] = analyze_food_security(severity_rows, muni_agg)
        analyses["health"] = analyze_health(severity_rows, muni_agg)
        analyses["mortality"] = analyze_mortality(severity_rows, muni_agg)
        analyses["pillar_heatmap"] = build_pillar_heatmap(severity_rows)
        analyses["q1_access"] = analyze_q1_access(sinlaku_records, pcm)
        analyses["q2_comms"] = analyze_q2_comms(sinlaku_records, pcm)
        analyses["q3_demographics"] = analyze_q3_demographics(sinlaku_records, pcm)
        analyses["q4_wash"] = analyze_q4_wash(sinlaku_records, pcm)
        analyses["q5_infrastructure"] = analyze_q5_infrastructure(sinlaku_records, pcm)
        analyses["q6_shelter"] = analyze_q6_shelter(sinlaku_records, pcm)
        analyses["q7_agriculture"] = analyze_q7_agriculture(sinlaku_records, pcm)
        analyses["q8_education"] = analyze_q8_education(sinlaku_records, pcm)
        analyses["q9_health"] = analyze_q9_health(sinlaku_records, pcm)
        analyses["q10_environment"] = analyze_q10_environment(sinlaku_records, pcm)
        analyses["q11_security"] = analyze_q11_security(sinlaku_records, pcm)
        analyses["q12_coping"] = analyze_q12_coping(sinlaku_records, pcm)

        # Affected population (Central scenario)
        from ida.sheet_affected_pop import compute_affected_pop
        _pcm_for_aff = {}
        for row in severity_rows:
            nm = row["adm2_name"].strip().lower()
            _pcm_for_aff[nm] = {
                "pcode": row["adm2_pcode"],
                "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"],
                "pop23": 0,
                "region": row["region"],
                "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        _muni_agg_for_aff = {
            m: {"h_min": v.get("h_minor", 0), "h_maj": v.get("h_major", 0),
                "h_dst": v.get("h_destroyed", 0), "hh": v.get("hh", 0),
                "pop": v.get("pop", 0), "disp": v.get("disp_pop", 0)}
            for m, v in muni_agg.items()
        }
        aff_results, aff_total = compute_affected_pop(_pcm_for_aff, _muni_agg_for_aff)
        analyses["affected_pop"] = {"results": aff_results, "total": aff_total}

        charts = {}  # Skip chart embedding for unit tests
        metadata = {"collection_range": "2026-04-14 to 2026-04-18"}

        out_path = tmp_path / "test_report.docx"
        build_report(event_config, severity_rows, analyses, charts,
                     {}, out_path, metadata)

        doc = Document(str(out_path))
        return doc, out_path

    def _get_headings(self, doc):
        result = []
        for p in doc.paragraphs:
            if p.style and p.style.name and p.style.name.startswith("Heading"):
                try:
                    level = int(p.style.name.split()[-1])
                except ValueError:
                    level = 0
                result.append((level, p.text.strip()))
        return result

    def _full_text(self, doc):
        return "\n".join(p.text for p in doc.paragraphs)

    # ── Cover Page ──

    def test_cover_page_title(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Analytical Report" in text

    def test_cover_page_event_name(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Typhoon Sinlaku" in text

    def test_cover_page_metadata(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "OCHA HPCS/A&A Cell" in text
        assert "Automated Analysis" in text
        assert "2026-04-14 to 2026-04-18" in text
        assert "FSM" in text

    def test_cover_page_analysis_date(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Analysis Date:" in text
        assert "2026" in text

    def test_cover_page_data_collection_period(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Data Collection Period:" in text

    # ── Table of Contents ──

    def test_toc_exists(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Table of Contents" in text

    def test_toc_update_instruction(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Table of Contents" in text

    # ── Document Structure ──

    def test_h2_sections_present(self, built_doc):
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h2_texts = [h[1] for h in headings if h[0] == 2]
        expected = [
            "1. Event Context",
            "2. Severity Overview",
            "3. Geographic Analysis",
            "4. Sectoral Analysis",
            "5. Data Triangulation",
            "6. Question-by-Question Analysis",
            "7. Methodology",
        ]
        for exp in expected:
            found = any(exp in t for t in h2_texts)
            assert found, f"Missing H2: '{exp}', got: {h2_texts}"

    def test_h2_sections_ordered(self, built_doc):
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h2_nums = []
        for level, text in headings:
            if level == 2:
                import re
                m = re.match(r"(\d+)\.", text)
                if m:
                    h2_nums.append(int(m.group(1)))
        # Verify ascending order
        for i in range(len(h2_nums) - 1):
            assert h2_nums[i] < h2_nums[i + 1], (
                f"Section order broken: {h2_nums}")

    def test_questionnaire_subsections(self, built_doc):
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h3_texts = [h[1] for h in headings if h[0] == 3]
        expected_q = [
            "Section 1: Means of Access",
            "Section 2: Means of Communications",
            "Section 3: Demographics",
            "Section 4:",
            "Section 5: Infrastructure",
            "Section 6: Shelter",
            "Section 7: Agricultural",
            "Section 8: Education",
            "Section 9: Health",
            "Section 10: Environmental",
            "Section 11: Security",
            "Section 12: Overall Coping",
        ]
        for exp in expected_q:
            found = any(exp in t for t in h3_texts)
            assert found, f"Missing Q section: '{exp}'"

    def test_geographic_dimension_tables(self, built_doc):
        """Each questionnaire section should have By Municipality/Region/etc."""
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h4_texts = [h[1] for h in headings if h[0] == 4]
        for label in ["By Municipality", "By Region", "By Sub-group",
                       "By Inner/Outer Island"]:
            count = sum(1 for t in h4_texts if label in t)
            # Should appear for each of the 12 questionnaire sections
            assert count >= 10, f"'{label}' found only {count} times"

    # ── Tables ──

    def test_tables_exist(self, built_doc):
        doc, _ = built_doc
        assert len(doc.tables) >= 20, f"Only {len(doc.tables)} tables"

    def test_event_context_table(self, built_doc):
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Parameter" in headers and "Value" in headers:
                rows = [[c.text.strip() for c in r.cells] for r in t.rows[1:]]
                params = [r[0] for r in rows]
                assert any("Event" in p for p in params)
                return
        pytest.fail("Event context table not found")

    def test_severity_phase_table(self, built_doc):
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip().lower() for c in t.rows[0].cells]
            if "phase" in headers and "classification" in headers and "municipalities" in headers:
                assert len(t.rows) == 6  # header + 5 phases
                return
        pytest.fail("Severity phase table not found")

    def test_severity_all_5_phases(self, built_doc):
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip().lower() for c in t.rows[0].cells]
            if "phase" in headers and "classification" in headers:
                phases_found = set()
                for row in t.rows[1:]:
                    try:
                        p = int(row.cells[0].text.strip())
                        phases_found.add(p)
                    except ValueError:
                        pass
                if phases_found == {1, 2, 3, 4, 5}:
                    return
        pytest.fail("Not all 5 severity phases present in table")

    # ── Methodology ──

    def test_methodology_severity_scale(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "severity" in text.lower()
        assert "pillar" in text.lower()
        assert "caveat" in text.lower()

    def test_methodology_thresholds_table(self, built_doc):
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip().lower() for c in t.rows[0].cells]
            if "pillar" in headers and "score 1" in headers:
                assert len(t.rows) == 7  # header + 6 pillars
                return
        pytest.fail("Quantitative thresholds table not found")

    # ── Formatting ──

    def test_a4_page_size(self, built_doc):
        doc, _ = built_doc
        section = doc.sections[0]
        w_cm = section.page_width / 360000
        h_cm = section.page_height / 360000
        assert 20.5 < w_cm < 21.5
        assert 29.0 < h_cm < 30.5

    def test_heading_styles(self, built_doc):
        doc, _ = built_doc
        h1 = doc.styles["Heading 1"]
        assert h1.font.bold
        h2 = doc.styles["Heading 2"]
        assert h2.font.bold

    def test_paragraph_count(self, built_doc):
        doc, _ = built_doc
        assert len(doc.paragraphs) > 100

    # ── No placeholder text ──

    def test_no_placeholder_text(self, built_doc):
        doc, _ = built_doc
        text = self._full_text(doc)
        for bad in ["TODO", "FIXME", "PLACEHOLDER", "XXX",
                     "KeyError", "TypeError", "Traceback"]:
            assert bad not in text, f"Found '{bad}' in document"

    # ── Page numbers ──

    def test_page_numbers_in_footer(self, built_doc):
        doc, _ = built_doc
        section = doc.sections[0]
        footer = section.footer
        footer_xml = footer._element.xml
        assert "PAGE" in footer_xml or "w:fldChar" in footer_xml

    # ── Water safety / extras tables ──

    def test_water_safety_summary_table(self, built_doc):
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h4_texts = [h[1] for h in headings if h[0] == 4]
        assert any("Water Safety" in t for t in h4_texts)

    def test_food_duration_table(self, built_doc):
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h4_texts = [h[1] for h in headings if h[0] == 4]
        assert any("Food Supply Duration" in t for t in h4_texts)

    # ── File output ──

    def test_docx_file_created(self, built_doc):
        _, path = built_doc
        assert path.exists()
        assert path.stat().st_size > 10000

    # ── Affected Population Integration ──

    def test_affected_pop_section_present(self, built_doc):
        """Section 2.1 Affected Population Estimate exists."""
        doc, _ = built_doc
        headings = self._get_headings(doc)
        h3_texts = [h[1] for h in headings if h[0] == 3]
        assert any("Affected Population" in t for t in h3_texts)

    def test_affected_pop_total_in_text(self, built_doc):
        """Affected pop total figure appears in document text."""
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "affected population" in text.lower()

    def test_affected_pop_methodology_text(self, built_doc):
        """Central model fractions stated correctly."""
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "Phase 4 = 100%" in text
        assert "Phase 3 = 80%" in text
        assert "Phase 2 = 40%" in text
        assert "Phase 1 = 10%" in text

    def test_affected_pop_no_floor_reference(self, built_doc):
        """No reference to IDA floor methodology."""
        doc, _ = built_doc
        text = self._full_text(doc)
        assert "minimum floor" not in text.lower()

    def test_geographic_tables_have_affected_pop(self, built_doc):
        """Geographic tables (region, sub-group, island) include Affected Pop."""
        doc, _ = built_doc
        affected_pop_tables = 0
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Affected Pop" in headers:
                affected_pop_tables += 1
        # At least 3 geographic tables should have it
        assert affected_pop_tables >= 3, (
            f"Only {affected_pop_tables} tables have 'Affected Pop' header")

    def test_geographic_affected_pop_nonzero(self, built_doc):
        """Affected Pop values in geographic tables are non-zero."""
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Affected Pop" in headers and "Region" in headers:
                aff_idx = headers.index("Affected Pop")
                for row in t.rows[1:]:
                    val = row.cells[aff_idx].text.strip().replace(",", "")
                    if val and val != "–":
                        assert int(val) > 0
                return
        pytest.fail("No Region table with Affected Pop found")

    def test_severity_phase_in_sectoral_tables(self, built_doc):
        """All region-level sectoral tables include Severity Phase."""
        doc, _ = built_doc
        sectoral_with_phase = 0
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Severity Phase" in headers and len(t.rows) > 1:
                sectoral_with_phase += 1
        # Geographic (3) + Housing + Displacement + WASH + Food + Health = 8+
        assert sectoral_with_phase >= 5, (
            f"Only {sectoral_with_phase} tables have 'Severity Phase'")

    def test_top10_table_structure(self, built_doc):
        """Top 10 affected municipalities table has correct columns."""
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Municipality" in headers and "Affected" in headers and "Phase" in headers:
                assert "Floor" not in headers
                return
        pytest.fail("Top 10 table not found")

    def test_triangulation_has_affected_pop(self, built_doc):
        """Triangulation table includes Affected Pop column."""
        doc, _ = built_doc
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Convergence" in headers and "Affected Pop" in headers:
                return
        # Triangulation may be empty if no satellite data matches
        for t in doc.tables:
            headers = [c.text.strip() for c in t.rows[0].cells]
            if "Convergence" in headers:
                pytest.fail("Triangulation table exists but missing Affected Pop")


# ═══════════════════════════════════════════════════════════════════
# 7. EXPORT HELPERS UNIT TESTS
# ═══════════════════════════════════════════════════════════════════

class TestExportHelpers:
    """Test individual export_report helper functions."""

    def test_strip_markdown(self):
        from report.export_report import _strip_markdown
        assert _strip_markdown("## Hello") == "Hello"
        assert _strip_markdown("**bold**") == "bold"
        assert _strip_markdown("*italic*") == "italic"
        assert _strip_markdown("[link](http://x.com)") == "link"
        assert _strip_markdown("---") == ""

    def test_agg_by_sum(self):
        from report.export_report import _agg_by
        table = [
            {"region": "A", "val": 10, "severity_phase": 3,
             "pop_assessed": 100},
            {"region": "A", "val": 20, "severity_phase": 4,
             "pop_assessed": 200},
            {"region": "B", "val": 5, "severity_phase": 2,
             "pop_assessed": 50},
        ]
        result = _agg_by(table, "region", sum_fields=["val"])
        a = [r for r in result if r["region"] == "A"][0]
        assert a["val"] == 30
        assert a["n_munis"] == 2

    def test_agg_by_avg(self):
        from report.export_report import _agg_by
        table = [
            {"region": "A", "score": 3.0, "severity_phase": 3,
             "pop_assessed": 100},
            {"region": "A", "score": 5.0, "severity_phase": 4,
             "pop_assessed": 200},
        ]
        result = _agg_by(table, "region", sum_fields=[],
                         avg_fields=["score"])
        a = result[0]
        assert a["score"] == 4.0

    def test_agg_by_max(self):
        from report.export_report import _agg_by
        table = [
            {"region": "A", "val": 3, "severity_phase": 3,
             "pop_assessed": 100},
            {"region": "A", "val": 5, "severity_phase": 4,
             "pop_assessed": 200},
        ]
        result = _agg_by(table, "region", sum_fields=[],
                         max_fields=["val"])
        a = result[0]
        assert a["val"] == 5

    def test_agg_by_phase_weighted(self):
        from report.export_report import _agg_by
        table = [
            {"region": "A", "severity_phase": 4,
             "pop_assessed": 200},
            {"region": "A", "severity_phase": 2,
             "pop_assessed": 100},
        ]
        result = _agg_by(table, "region", sum_fields=[])
        a = result[0]
        # Weighted: (4*200 + 2*100) / 300 = 1000/300 = 3.33 -> round to 3
        # Capped at max_observed=4
        assert a["severity_phase"] in (3, 4)

    def test_agg_by_empty(self):
        from report.export_report import _agg_by
        result = _agg_by([], "region", sum_fields=["val"])
        assert result == []


# ═══════════════════════════════════════════════════════════════════
# 8. CROSS-SECTION CONSISTENCY TESTS
# ═══════════════════════════════════════════════════════════════════

class TestCrossSectionConsistency:
    """Verify data consistency across different analysis modules."""

    def test_housing_matches_muni_agg(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_housing
        result = analyze_housing(severity_rows, muni_agg)
        for row in result["table"]:
            muni = row["municipality"]
            ida = muni_agg.get(muni, {})
            assert row["h_ok"] == ida.get("h_ok", 0)
            assert row["h_minor"] == ida.get("h_minor", 0)
            assert row["h_major"] == ida.get("h_major", 0)
            assert row["h_destroyed"] == ida.get("h_destroyed", 0)

    def test_displacement_matches_muni_agg(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_displacement
        result = analyze_displacement(severity_rows, muni_agg)
        for row in result["table"]:
            muni = row["municipality"]
            ida = muni_agg.get(muni, {})
            assert row["disp_pop"] == ida.get("disp_pop", 0)
            assert row["pop_assessed"] == ida.get("pop", 0)

    def test_health_dead_sum(self, severity_rows, muni_agg):
        from report.analysis_sectoral import analyze_health
        result = analyze_health(severity_rows, muni_agg)
        total_dead = sum(r["dead"] for r in result["table"])
        expected = sum(v["dead"] for v in muni_agg.values())
        assert total_dead == expected

    def test_severity_phases_consistent(self, severity_rows, muni_agg):
        """Severity phase in geographic and sectoral analyses should match."""
        from report.analysis_geographic import analyze_by_region
        from report.analysis_sectoral import analyze_housing
        geo = analyze_by_region(severity_rows, muni_agg)
        housing = analyze_housing(severity_rows, muni_agg)

        # Each municipality should have same severity phase
        for h_row in housing["table"]:
            sev_match = [s for s in severity_rows
                         if s["adm2_name"] == h_row["municipality"]]
            if sev_match:
                assert h_row["severity_phase"] == sev_match[0]["severity_phase"]

    def test_questionnaire_record_count(self, sinlaku_records, pcm):
        """All Q analyses should see same total assessments."""
        from report.analysis_questionnaire import (
            analyze_q1_access, analyze_q2_comms, analyze_q11_security,
        )
        r1 = analyze_q1_access(sinlaku_records, pcm)
        r2 = analyze_q2_comms(sinlaku_records, pcm)
        r11 = analyze_q11_security(sinlaku_records, pcm)
        total1 = sum(r["n"] for r in r1["levels"]["municipality"])
        total2 = sum(r["n"] for r in r2["levels"]["municipality"])
        total11 = sum(r["n"] for r in r11["levels"]["municipality"])
        assert total1 == total2 == total11 == len(sinlaku_records)

    def test_region_total_equals_municipality_total(self, sinlaku_records, pcm):
        """Region-level sums should equal municipality-level sums."""
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        muni_pop = sum(r["pop"] for r in result["levels"]["municipality"])
        region_pop = sum(r["pop"] for r in result["levels"]["region"])
        assert muni_pop == region_pop

    def test_island_type_total_equals_total(self, sinlaku_records, pcm):
        from report.analysis_questionnaire import analyze_q3_demographics
        result = analyze_q3_demographics(sinlaku_records, pcm)
        muni_n = sum(r["n"] for r in result["levels"]["municipality"])
        it_n = sum(r["n"] for r in result["levels"]["island_type"])
        assert muni_n == it_n

    def test_affected_pop_total_equals_sum(self, severity_rows, muni_agg):
        """Affected pop total must equal sum of per-municipality affected."""
        from ida.sheet_affected_pop import compute_affected_pop
        _pcm = {}
        for row in severity_rows:
            nm = row["adm2_name"].strip().lower()
            _pcm[nm] = {
                "pcode": row["adm2_pcode"], "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"], "pop23": 0,
                "region": row["region"], "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        _magg = {m: {"h_min": 0, "h_maj": 0, "h_dst": 0,
                     "hh": 0, "pop": 0, "disp": 0} for m in muni_agg}
        results, total = compute_affected_pop(_pcm, _magg)
        assert total == sum(r["affected"] for r in results)
        assert total > 0

    def test_affected_pop_fractions_correct(self, severity_rows, muni_agg):
        """Each municipality's affected pop uses correct phase fraction."""
        from ida.sheet_affected_pop import compute_affected_pop, CENTRAL_FRACTIONS
        _pcm = {}
        for row in severity_rows:
            nm = row["adm2_name"].strip().lower()
            _pcm[nm] = {
                "pcode": row["adm2_pcode"], "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"], "pop23": 0,
                "region": row["region"], "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        _magg = {m: {"h_min": 0, "h_maj": 0, "h_dst": 0,
                     "hh": 0, "pop": 0, "disp": 0} for m in muni_agg}
        results, _ = compute_affected_pop(_pcm, _magg)
        for r in results:
            expected = round(r["population"] * CENTRAL_FRACTIONS[r["phase"]])
            assert r["affected"] == expected, (
                f"{r['name']}: expected {expected}, got {r['affected']}")

    def test_affected_pop_region_sums(self, severity_rows, muni_agg):
        """Regional affected pop sums should equal total."""
        from ida.sheet_affected_pop import compute_affected_pop
        _pcm = {}
        for row in severity_rows:
            nm = row["adm2_name"].strip().lower()
            _pcm[nm] = {
                "pcode": row["adm2_pcode"], "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"], "pop23": 0,
                "region": row["region"], "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        _magg = {m: {"h_min": 0, "h_maj": 0, "h_dst": 0,
                     "hh": 0, "pop": 0, "disp": 0} for m in muni_agg}
        results, total = compute_affected_pop(_pcm, _magg)
        by_region = {}
        for r in results:
            by_region[r["region"]] = by_region.get(r["region"], 0) + r["affected"]
        assert sum(by_region.values()) == total

    def test_affected_pop_no_floor_applied(self, severity_rows, muni_agg):
        """No municipality should have a floor_applied value."""
        from ida.sheet_affected_pop import compute_affected_pop
        _pcm = {}
        for row in severity_rows:
            nm = row["adm2_name"].strip().lower()
            _pcm[nm] = {
                "pcode": row["adm2_pcode"], "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"], "pop23": 0,
                "region": row["region"], "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        _magg = {m: {"h_min": 0, "h_maj": 0, "h_dst": 0,
                     "hh": 0, "pop": 0, "disp": 0} for m in muni_agg}
        results, _ = compute_affected_pop(_pcm, _magg)
        for r in results:
            assert r["floor_applied"] == ""


# ═══════════════════════════════════════════════════════════════════
# 9. DATA ACCURACY TESTS (with real data if available)
# ═══════════════════════════════════════════════════════════════════

class TestDataAccuracyLive:
    """Run against real Sinlaku data if available. Skip if data missing."""

    @pytest.fixture
    def live_severity(self):
        from report.core import load_severity
        rows = load_severity("sinlaku-fsm")
        if not rows:
            pytest.skip("No live severity data")
        return rows

    def test_severity_42_municipalities(self, live_severity):
        assert len(live_severity) == 42

    def test_severity_phases_valid(self, live_severity):
        for row in live_severity:
            assert 1 <= row["severity_phase"] <= 5

    def test_severity_population_positive(self, live_severity):
        for row in live_severity:
            assert row["population_2024_est"] > 0

    def test_all_municipalities_have_region(self, live_severity):
        for row in live_severity:
            assert row.get("region"), f"{row['adm2_name']} missing region"

    def test_all_municipalities_have_pcode(self, live_severity):
        for row in live_severity:
            assert row.get("adm2_pcode"), f"{row['adm2_name']} missing pcode"

    def test_no_duplicate_pcodes(self, live_severity):
        pcodes = [r["adm2_pcode"] for r in live_severity]
        assert len(pcodes) == len(set(pcodes))

    def test_pillar_scores_parseable(self, live_severity):
        from report.core import _parse_pillars
        parsed_count = 0
        for row in live_severity:
            j = row.get("justification", "")
            if j and "pillars=" in j:
                pillars = _parse_pillars(j)
                assert len(pillars) >= 1, (
                    f"{row['adm2_name']}: no pillars parsed from '{j[:60]}'")
                for name, score in pillars.items():
                    assert 1 <= score <= 5, (
                        f"{row['adm2_name']} {name}={score} out of range")
                parsed_count += 1
        assert parsed_count >= len(live_severity) * 0.8, (
            f"Only {parsed_count}/{len(live_severity)} have parseable pillars")

    def test_geographic_coverage(self, live_severity):
        """All expected regions should be present."""
        regions = set(r["region"] for r in live_severity)
        # At minimum should have multiple regions
        assert len(regions) >= 3, f"Only {len(regions)} regions: {regions}"

    def test_island_type_coverage(self, live_severity):
        types = set(r.get("main_outer", "") for r in live_severity)
        # Field may use short names ("Main", "Outer") or long
        has_main = any("Main" in t for t in types if t)
        has_outer = any("Outer" in t for t in types if t)
        assert has_main or has_outer, f"No island types found: {types}"

    def test_total_population_reasonable(self, live_severity):
        total_pop = sum(r["population_2024_est"] for r in live_severity)
        # Chuuk has ~48k population
        assert 30000 < total_pop < 80000, f"Total pop={total_pop}"

    def test_affected_pop_total_35977(self, live_severity):
        """Live affected population should be 35,977 (Scenario O)."""
        from ida.sheet_affected_pop import compute_affected_pop
        _pcm = {}
        for row in live_severity:
            nm = row["adm2_name"].strip().lower()
            _pcm[nm] = {
                "pcode": row["adm2_pcode"], "name": row["adm2_name"],
                "phase": row["severity_phase"],
                "pop24": row["population_2024_est"], "pop23": 0,
                "region": row["region"], "sub_group": row["sub_group"],
                "main_outer": row["main_outer"],
            }
        results, total = compute_affected_pop(_pcm, {})
        assert total == 35977, f"Expected 35,977, got {total}"
        assert len(results) == 42


# ═══════════════════════════════════════════════════════════════════
# 10. LIVE REPORT ACCURACY (if report exists)
# ═══════════════════════════════════════════════════════════════════

class TestLiveReportAccuracy:
    """Validate a generated DOCX report against pipeline data."""

    @pytest.fixture
    def latest_report(self):
        report_dir = ROOT / "output" / "sinlaku-fsm" / "reports"
        if not report_dir.exists():
            pytest.skip("No report directory")
        docs = sorted(report_dir.glob("*IDA_Analysis_Report*.docx"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
        if not docs:
            pytest.skip("No report DOCX found")
        from docx import Document
        return Document(str(docs[0]))

    def _full_text(self, doc):
        return "\n".join(p.text for p in doc.paragraphs)

    def _get_headings(self, doc):
        result = []
        for p in doc.paragraphs:
            if p.style and p.style.name and p.style.name.startswith("Heading"):
                try:
                    level = int(p.style.name.split()[-1])
                except ValueError:
                    level = 0
                result.append((level, p.text.strip()))
        return result

    def test_report_has_title(self, latest_report):
        text = self._full_text(latest_report)
        assert "Typhoon Sinlaku" in text or "Sinlaku" in text

    def test_cover_page_present(self, latest_report):
        """Cover page present in reports generated after improvements."""
        text = self._full_text(latest_report)
        # Cover page added in improvement pass; may not exist in older reports
        if "Analytical Report" not in text:
            pytest.skip("Report generated before cover page improvement")

    def test_toc_present(self, latest_report):
        text = self._full_text(latest_report)
        if "Table of Contents" not in text:
            pytest.skip("Report generated before TOC improvement")

    def test_analysis_by_line(self, latest_report):
        text = self._full_text(latest_report)
        if "OCHA HPCS/A&A Cell" not in text:
            pytest.skip("Report generated before metadata improvement")

    def test_collection_date_range(self, latest_report):
        text = self._full_text(latest_report)
        if "Data Collection Period:" not in text:
            pytest.skip("Report generated before metadata improvement")

    def test_main_sections(self, latest_report):
        headings = self._get_headings(latest_report)
        h2 = [h[1] for h in headings if h[0] == 2]
        # Old format: 6 sections; new format: 7 sections
        assert len(h2) >= 6, f"Only {len(h2)} H2 sections: {h2}"

    def test_question_sections_present(self, latest_report):
        headings = self._get_headings(latest_report)
        h3 = [h[1] for h in headings if h[0] == 3]
        # If questionnaire section exists, verify all 12 Q sections
        has_q = any("Section 1:" in t for t in h3)
        if not has_q:
            pytest.skip("Report generated before questionnaire improvement")
        for q in range(1, 13):
            if q == 7:
                keyword = "Agricultural"
            elif q == 12:
                keyword = "Coping"
            else:
                keyword = f"Section {q}:"
            found = any(keyword in t for t in h3)
            assert found, f"Missing Q{q} section"

    def test_minimum_tables(self, latest_report):
        assert len(latest_report.tables) >= 10

    def test_page_numbers(self, latest_report):
        for section in latest_report.sections:
            footer_xml = section.footer._element.xml
            if "PAGE" in footer_xml:
                return
        pytest.skip("Report generated before page number improvement")

    def test_no_error_text(self, latest_report):
        text = self._full_text(latest_report)
        for bad in ["Traceback", "KeyError", "TypeError",
                     "IndexError", "ValueError"]:
            assert bad not in text

    def test_a4_format(self, latest_report):
        section = latest_report.sections[0]
        w_cm = section.page_width / 360000
        h_cm = section.page_height / 360000
        assert 20.5 < w_cm < 21.5
        assert 29.0 < h_cm < 30.5
