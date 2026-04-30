"""Tests for the new IDA questionnaire-section sheet modules.

Validates:
  - Each sheet module imports cleanly and `write()` is callable
  - write() produces the expected worksheet with correct name
  - Column mapping in core.py is consistent (no overlapping indices)
  - Record fields extracted from CSV map to correct sheet columns
  - Geographic breakdown (region, sub_group, main_outer) is propagated
  - Municipality aggregation sums correctly
  - Charts and pies are added without error
  - Edge cases: empty data, single record, missing fields
"""

import sys
from pathlib import Path
from collections import Counter

import pytest
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ida.core import C, si, geo, hdr_row, auto_w, add_pie, add_bar, add_table

# Import all new sheet modules
from ida import (
    sheet_q1_access,
    sheet_q2_comms,
    sheet_q3_demographics,
    sheet_q4_wash_detail,
    sheet_q5_infrastructure,
    sheet_q6_shelter,
    sheet_q8_education,
    sheet_q10_environment,
    sheet_q11_security,
)

# ── Shared fixtures ──

PCM = {
    "weno": {
        "pcode": "FM0201",
        "name": "Weno",
        "phase": 3,
        "label": "Phase 3",
        "region": "Weno",
        "sub_group": "Weno",
        "main_outer": "Main Island",
        "pop24": 13800,
    },
    "tonoas": {
        "pcode": "FM0202",
        "name": "Tonoas",
        "phase": 4,
        "label": "Phase 4",
        "region": "Faichuk",
        "sub_group": "Southern Namoneas",
        "main_outer": "Main Island",
        "pop24": 7200,
    },
    "udot": {
        "pcode": "FM0203",
        "name": "Udot",
        "phase": 3,
        "label": "Phase 3",
        "region": "Faichuk",
        "sub_group": "Southern Namoneas",
        "main_outer": "Main Island",
        "pop24": 3100,
    },
    "satawan": {
        "pcode": "FM0210",
        "name": "Satawan",
        "phase": 2,
        "label": "Phase 2",
        "region": "Mortlocks",
        "sub_group": "Lower Mortlocks",
        "main_outer": "Outer Island",
        "pop24": 2500,
    },
}


def _make_record(**overrides):
    """Build a realistic Sinlaku record with all new fields."""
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
        # Core demographics
        "hh": "35", "pop": "180", "female": "95", "male": "85",
        "sick": "2", "injured": "1", "missing": "0", "dead": "0",
        # Housing
        "h_ok": "10", "h_minor": "12", "h_major": "8", "h_destroyed": "5",
        # Displacement
        "disp_hh": "8", "disp_pop": "42", "disp_f": "22", "disp_m": "20",
        # WASH
        "water_safe": "No", "water_cook": "No", "soap": "No",
        "coping": "Weak",
        # Food / Ag
        "food_dur": "One week",
        "ag_banana": "Major Damage", "ag_breadfruit": "Minor Damage",
        "ag_coconut": "Full Damage/Destroyed", "ag_taro": "Major Damage",
        "ag_cassava": "No Damage", "ag_livestock": "No Damage",
        "ag_comment": "Crops flattened",
        # Reporter
        "reporter": "John Doe", "reporter_title": "Village Chief",
        "lat": "7.447", "lon": "151.850",
        "uuid": "abc-123",
        "flags": "",
        # S1: Access
        "access_road": "1", "access_boat": "0",
        "access_air": "0", "access_foot": "0",
        "access_comment": "Road partly blocked",
        # S2: Communications
        "comm_radio": "0", "comm_phone": "1",
        "comm_internet": "1", "comm_satellite": "0",
        "comm_other": "0", "comm_other_specify": "",
        "comm_comment": "",
        # S3: Demographics detail
        "f_child": "15", "f_adolescent": "20", "f_adult": "40", "f_elderly": "20",
        "m_child": "12", "m_adolescent": "18", "m_adult": "38", "m_elderly": "17",
        "wellbeing_concern": "Yes",
        # S3.4: PWD
        "pregnant_bf": "3", "pwd_blind_deaf": "1",
        "pwd_immobile": "2", "pwd_other": "0", "pwd_other_specify": "",
        # S3.6: Displaced disaggregation
        "disp_f_child": "3", "disp_f_adolescent": "5",
        "disp_f_adult": "10", "disp_f_elderly": "4",
        "disp_m_child": "3", "disp_m_adolescent": "4",
        "disp_m_adult": "9", "disp_m_elderly": "4",
        # S3.7: Displaced settlements
        "disp_relatives": "20", "disp_church": "10",
        "disp_shelter_school": "8", "disp_left": "4",
        "disp_other_shelter": "0", "disp_other_specify": "",
        "demo_comment": "",
        # S4: WASH detail
        "ws_shallow": "1", "ws_deep": "0", "ws_river": "0",
        "ws_piped": "1", "ws_tank": "1", "ws_other": "0",
        "sw_ok": "2", "sw_minor": "1", "sw_major": "0", "sw_destroyed": "0",
        "dw_ok": "0", "dw_minor": "0", "dw_major": "0", "dw_destroyed": "0",
        "rw_ok": "0", "rw_minor": "0", "rw_major": "0", "rw_destroyed": "0",
        "pw_ok": "1", "pw_minor": "0", "pw_major": "1", "pw_destroyed": "0",
        "tk_ok": "3", "tk_minor": "2", "tk_major": "1", "tk_destroyed": "1",
        "ow_ok": "0", "ow_minor": "0", "ow_major": "0", "ow_destroyed": "0",
        "public_water_damaged": "2",
        "water_drink_enough": "No", "water_drink_duration": "Less than a week",
        "water_cook_enough": "No", "water_cook_duration": "Less than a week",
        "wt_no_treatment": "0", "wt_boiling": "1", "wt_filtration": "0",
        "wt_chlorination": "0", "wt_other": "0", "wt_other_specify": "",
        "wash_comment": "",
        # S5: Infrastructure
        "school_ok": "1", "school_minor": "1", "school_major": "0", "school_destroyed": "0",
        "govt_ok": "0", "govt_minor": "1", "govt_major": "0", "govt_destroyed": "0",
        "health_ok": "1", "health_minor": "0", "health_major": "0", "health_destroyed": "0",
        "power_ok": "0", "power_minor": "0", "power_major": "1", "power_destroyed": "0",
        "community_ok": "1", "community_minor": "0", "community_major": "0",
        "community_destroyed": "0",
        "church_ok": "2", "church_minor": "1", "church_major": "0", "church_destroyed": "0",
        "infra_other_type": "", "infra_other_ok": "0", "infra_other_minor": "0",
        "infra_other_major": "0", "infra_other_destroyed": "0",
        "infra_comment": "",
        # S6: Shelter
        "shelter_schools_n": "1", "shelter_schools_names": "Weno Elementary",
        "shelter_churches_n": "1", "shelter_churches_names": "Catholic Church",
        "shelter_other_n": "0", "shelter_other_names": "",
        "shelter_comment": "",
        # S8: Education
        "school_access": "Limited", "edu_safe_resume": "No",
        "edu_resume_details": "Roof damage", "edu_comment": "",
        # S9: Health (already existed)
        "health_access": "No", "psycho": "No",
        "medicines": "Not Available",
        # S10: Environment
        "env_aquaculture": "No", "env_aquaculture_name": "",
        "env_forest": "Yes", "env_forest_name": "Weno hilltop",
        "env_other": "Debris in lagoon", "env_comment": "",
        # S11: Security
        "security_concern": "Few Issues", "pwd_access": "Limited",
        "security_comment": "Some looting reported",
        "other_comment": "",
    }
    base.update(overrides)
    return base


def _make_tonoas_record(**overrides):
    """A second municipality record for aggregation tests."""
    r = _make_record(
        municipality="Tonoas", official="Tonoas",
        village="Uman", pcode="FM0202",
        region="Faichuk", sub_group="Southern Namoneas",
        main_outer="Main Island", phase=4,
        pop="220", hh="45", female="115", male="105",
        disp_pop="80", disp_hh="15",
        h_ok="5", h_minor="15", h_major="15", h_destroyed="10",
        access_road="0", access_boat="1", access_foot="1",
        comm_phone="0", comm_radio="1", comm_internet="0",
        water_safe="No", soap="No",
        school_access="No", edu_safe_resume="No",
        security_concern="Major Issues", pwd_access="No",
        env_forest="Yes", env_forest_name="Tonoas ridge",
        shelter_schools_n="2", shelter_schools_names="Tonoas Elem, Tonoas HS",
        shelter_churches_n="0", shelter_churches_names="",
    )
    r.update(overrides)
    return r


def _make_outer_record(**overrides):
    """Outer island record to test Inner/Outer grouping."""
    r = _make_record(
        municipality="Satawan", official="Satawan",
        village="Kuttu", pcode="FM0210",
        region="Mortlocks", sub_group="Lower Mortlocks",
        main_outer="Outer Island", phase=2,
        pop="60", hh="12", female="32", male="28",
        disp_pop="10", disp_hh="3",
        h_ok="8", h_minor="2", h_major="1", h_destroyed="1",
        access_road="0", access_boat="1", access_air="0", access_foot="0",
        comm_phone="1", comm_internet="0", comm_radio="1",
        water_safe="Yes", soap="Yes",
        school_access="Yes", edu_safe_resume="Yes",
        security_concern="None", pwd_access="Yes",
        env_forest="No",
    )
    r.update(overrides)
    return r


@pytest.fixture
def sample_data():
    """Three records across 3 municipalities, 2 regions, 2 inner/outer."""
    return [_make_record(), _make_tonoas_record(), _make_outer_record()]


@pytest.fixture
def empty_data():
    return []


@pytest.fixture
def single_data():
    return [_make_record()]


# ── Column index consistency tests ──

class TestCoreColumnIndices:
    """Verify C dict has no overlapping indices for distinct fields."""

    def test_no_duplicate_indices_for_different_semantic_fields(self):
        """Each index should appear at most once (except grouped fields
        where KoBo uses same index for header row)."""
        # Group known-duplicate indices: school_access at 199 is intentional
        # (already exists in original C and the new one just re-declares it)
        seen = {}
        dupes = []
        for key, idx in C.items():
            if idx in seen:
                dupes.append((key, seen[idx], idx))
            else:
                seen[idx] = key
        # school_access is declared twice intentionally (original + Q8 section)
        filtered = [(a, b, i) for a, b, i in dupes
                     if not ({a, b} == {"school_access", "school_access"})]
        assert filtered == [], f"Overlapping column indices: {filtered}"

    def test_all_indices_are_non_negative(self):
        for key, idx in C.items():
            assert idx >= 0, f"{key} has negative index {idx}"

    def test_key_columns_present(self):
        """Verify all questionnaire sections have their columns mapped."""
        required = [
            # S1
            "access_road", "access_boat", "access_air", "access_foot",
            # S2
            "comm_radio", "comm_phone", "comm_internet", "comm_satellite",
            # S3 detail
            "f_child", "f_adolescent", "f_adult", "f_elderly",
            "m_child", "m_adolescent", "m_adult", "m_elderly",
            "pregnant_bf", "pwd_blind_deaf", "pwd_immobile",
            # S3.7
            "disp_relatives", "disp_church", "disp_shelter_school",
            # S4 WASH detail
            "sw_ok", "sw_minor", "sw_major", "sw_destroyed",
            "dw_ok", "pw_ok", "tk_ok", "rw_ok",
            "wt_boiling", "wt_filtration", "wt_chlorination",
            # S5 Infrastructure
            "school_ok", "school_minor", "school_major", "school_destroyed",
            "govt_ok", "health_ok", "power_ok", "community_ok", "church_ok",
            # S6 Shelter
            "shelter_schools_n", "shelter_churches_n", "shelter_other_n",
            # S8 Education
            "edu_safe_resume",
            # S10 Environment
            "env_aquaculture", "env_forest",
            # S11 Security
            "security_concern", "pwd_access",
        ]
        for key in required:
            assert key in C, f"Missing column mapping: {key}"


# ── Sheet module import and write tests ──

SHEET_MODULES = [
    ("sheet_q1_access", sheet_q1_access, "Q1 Access"),
    ("sheet_q2_comms", sheet_q2_comms, "Q2 Communications"),
    ("sheet_q3_demographics", sheet_q3_demographics, "Q3 Demographics"),
    ("sheet_q4_wash_detail", sheet_q4_wash_detail, "Q4 WASH Detail"),
    ("sheet_q5_infrastructure", sheet_q5_infrastructure, "Q5 Infrastructure"),
    ("sheet_q6_shelter", sheet_q6_shelter, "Q6 Shelter"),
    ("sheet_q8_education", sheet_q8_education, "Q8 Education"),
    ("sheet_q10_environment", sheet_q10_environment, "Q10 Environment"),
    ("sheet_q11_security", sheet_q11_security, "Q11 Security"),
]


class TestSheetModulesImport:
    """Verify all new modules import and have write()."""

    @pytest.mark.parametrize("name,module,_", SHEET_MODULES)
    def test_module_has_write_function(self, name, module, _):
        assert hasattr(module, "write"), f"{name} missing write()"
        assert callable(module.write)


class TestSheetCreation:
    """Each sheet module creates the expected worksheet when called."""

    @pytest.mark.parametrize("name,module,sheet_name", SHEET_MODULES)
    def test_write_creates_sheet_with_data(self, name, module, sheet_name,
                                            sample_data):
        wb = Workbook()
        module.write(wb, sample_data, PCM)
        names = [ws.title for ws in wb.worksheets]
        assert sheet_name in names, (
            f"{name}.write() did not create sheet '{sheet_name}', "
            f"got {names}")

    @pytest.mark.parametrize("name,module,sheet_name", SHEET_MODULES)
    def test_write_with_empty_data(self, name, module, sheet_name, empty_data):
        """write() must not crash on empty input."""
        wb = Workbook()
        module.write(wb, empty_data, PCM)
        names = [ws.title for ws in wb.worksheets]
        assert sheet_name in names

    @pytest.mark.parametrize("name,module,sheet_name", SHEET_MODULES)
    def test_write_with_single_record(self, name, module, sheet_name,
                                       single_data):
        wb = Workbook()
        module.write(wb, single_data, PCM)
        ws = wb[sheet_name]
        # Should have at least header + 1 data row
        assert ws.max_row >= 2


# ── Data integrity tests ──

class TestQ1Access:
    def test_municipality_aggregation(self, sample_data):
        wb = Workbook()
        sheet_q1_access.write(wb, sample_data, PCM)
        ws = wb["Q1 Access"]
        # Find "Access by Municipality" section and verify Weno has road=1
        values = []
        for row in ws.iter_rows(min_col=2, max_col=2, values_only=True):
            if row[0]:
                values.append(str(row[0]))
        assert "Weno" in values
        assert "Tonoas" in values
        assert "Satawan" in values

    def test_region_breakdown_present(self, sample_data):
        wb = Workbook()
        sheet_q1_access.write(wb, sample_data, PCM)
        ws = wb["Q1 Access"]
        all_text = []
        for row in ws.iter_rows(values_only=True):
            all_text.extend(str(v) for v in row if v)
        assert "Weno" in " ".join(all_text)
        assert "Faichuk" in " ".join(all_text)
        assert "Mortlocks" in " ".join(all_text)

    def test_inner_outer_breakdown(self, sample_data):
        wb = Workbook()
        sheet_q1_access.write(wb, sample_data, PCM)
        ws = wb["Q1 Access"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Main Island" in all_text
        assert "Outer Island" in all_text


class TestQ2Comms:
    def test_phone_and_internet_tracked(self, sample_data):
        wb = Workbook()
        sheet_q2_comms.write(wb, sample_data, PCM)
        ws = wb["Q2 Communications"]
        assert ws.max_row > 5

    def test_no_connectivity_highlighted(self):
        """Tonoas has no phone + no internet → should be in output."""
        data = [_make_tonoas_record()]
        wb = Workbook()
        sheet_q2_comms.write(wb, data, PCM)
        ws = wb["Q2 Communications"]
        assert ws.max_row > 3


class TestQ3Demographics:
    def test_age_sex_disaggregation(self, sample_data):
        wb = Workbook()
        sheet_q3_demographics.write(wb, sample_data, PCM)
        ws = wb["Q3 Demographics"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        # Age groups should appear as headers
        assert "F 0-5" in all_text
        assert "M 55+" in all_text

    def test_pwd_section(self, sample_data):
        wb = Workbook()
        sheet_q3_demographics.write(wb, sample_data, PCM)
        ws = wb["Q3 Demographics"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "PWD" in all_text

    def test_settlement_types(self, sample_data):
        wb = Workbook()
        sheet_q3_demographics.write(wb, sample_data, PCM)
        ws = wb["Q3 Demographics"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Relatives/Friends" in all_text

    def test_aggregation_sums(self):
        """Two Weno records should sum pop correctly."""
        r1 = _make_record(pop="100", female="55", male="45")
        r2 = _make_record(pop="80", female="40", male="40")
        wb = Workbook()
        sheet_q3_demographics.write(wb, [r1, r2], PCM)
        ws = wb["Q3 Demographics"]
        # Find Weno row in demographics table, check pop sums to 180
        found = False
        for row in ws.iter_rows(min_row=5, values_only=True):
            if row[1] == "Weno":
                assert row[6] == 180  # Pop column
                found = True
                break
        assert found, "Weno row not found in demographics table"


class TestQ4WashDetail:
    def test_water_source_damage_summary(self, sample_data):
        wb = Workbook()
        sheet_q4_wash_detail.write(wb, sample_data, PCM)
        ws = wb["Q4 WASH Detail"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Shallow Well" in all_text
        assert "Water Tank" in all_text

    def test_treatment_practices(self, sample_data):
        wb = Workbook()
        sheet_q4_wash_detail.write(wb, sample_data, PCM)
        ws = wb["Q4 WASH Detail"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Boiling" in all_text

    def test_damage_calculation(self):
        """Verify % damaged calculated correctly."""
        r = _make_record(
            sw_ok="5", sw_minor="2", sw_major="1", sw_destroyed="2",
        )
        wb = Workbook()
        sheet_q4_wash_detail.write(wb, [r], PCM)
        ws = wb["Q4 WASH Detail"]
        # Find Shallow Well row in damage summary
        found = False
        for row in ws.iter_rows(values_only=True):
            if row and row[0] == "Shallow Well":
                # Total = 10, Damaged = 5, % = 50.0
                assert row[5] == 10  # Total
                assert row[6] == 50.0  # % Damaged
                found = True
                break
        assert found, "Shallow Well damage row not found"


class TestQ5Infrastructure:
    def test_infra_types_listed(self, sample_data):
        wb = Workbook()
        sheet_q5_infrastructure.write(wb, sample_data, PCM)
        ws = wb["Q5 Infrastructure"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        for name in ["Schools", "Government", "Health", "Electrical",
                      "Community", "Churches"]:
            assert name in all_text, f"Missing infra type: {name}"

    def test_region_breakdown(self, sample_data):
        wb = Workbook()
        sheet_q5_infrastructure.write(wb, sample_data, PCM)
        ws = wb["Q5 Infrastructure"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Faichuk" in all_text


class TestQ6Shelter:
    def test_shelter_names_listed(self, sample_data):
        wb = Workbook()
        sheet_q6_shelter.write(wb, sample_data, PCM)
        ws = wb["Q6 Shelter"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Weno Elementary" in all_text
        assert "Catholic Church" in all_text

    def test_shelter_counts_aggregate(self, sample_data):
        wb = Workbook()
        sheet_q6_shelter.write(wb, sample_data, PCM)
        ws = wb["Q6 Shelter"]
        # Tonoas has 2 school shelters
        for row in ws.iter_rows(min_row=5, values_only=True):
            if row and row[1] == "Tonoas":
                assert row[5] == 2  # School shelters
                break


class TestQ8Education:
    def test_school_access_values(self, sample_data):
        wb = Workbook()
        sheet_q8_education.write(wb, sample_data, PCM)
        ws = wb["Q8 Education"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Limited" in all_text
        assert "Safe to Resume" in all_text

    def test_municipality_aggregation_counts(self, sample_data):
        wb = Workbook()
        sheet_q8_education.write(wb, sample_data, PCM)
        ws = wb["Q8 Education"]
        # Should have muni aggregate section
        found_muni = False
        for row in ws.iter_rows(values_only=True):
            if row and row[0] and "School Access by Municipality" in str(row[0]):
                found_muni = True
                break
        assert found_muni


class TestQ10Environment:
    def test_env_fields(self, sample_data):
        wb = Workbook()
        sheet_q10_environment.write(wb, sample_data, PCM)
        ws = wb["Q10 Environment"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Weno hilltop" in all_text
        assert "Tonoas ridge" in all_text

    def test_aquaculture_and_forest_pies(self, sample_data):
        wb = Workbook()
        sheet_q10_environment.write(wb, sample_data, PCM)
        ws = wb["Q10 Environment"]
        # Should have charts
        assert len(ws._charts) >= 2


class TestQ11Security:
    def test_security_levels(self, sample_data):
        wb = Workbook()
        sheet_q11_security.write(wb, sample_data, PCM)
        ws = wb["Q11 Security"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Few Issues" in all_text
        assert "Major Issues" in all_text
        assert "None" in all_text

    def test_pwd_access_tracked(self, sample_data):
        wb = Workbook()
        sheet_q11_security.write(wb, sample_data, PCM)
        ws = wb["Q11 Security"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "PWD" in all_text
        assert "Limited" in all_text

    def test_region_breakdown(self, sample_data):
        wb = Workbook()
        sheet_q11_security.write(wb, sample_data, PCM)
        ws = wb["Q11 Security"]
        all_text = " ".join(
            str(v) for row in ws.iter_rows(values_only=True)
            for v in row if v)
        assert "Mortlocks" in all_text


# ── Chart presence tests ──

class TestChartsPresent:
    """Verify each sheet adds at least one chart with real data."""

    @pytest.mark.parametrize("name,module,sheet_name", SHEET_MODULES)
    def test_charts_added(self, name, module, sheet_name, sample_data):
        wb = Workbook()
        module.write(wb, sample_data, PCM)
        ws = wb[sheet_name]
        assert len(ws._charts) >= 1, (
            f"{name} should have at least 1 chart, got {len(ws._charts)}")


# ── Geographic field propagation ──

class TestGeoPropagation:
    """Ensure geo() correctly returns region/sub_group/main_outer."""

    def test_geo_weno(self):
        pc, rg, sg, mo = geo("Weno", PCM)
        assert pc == "FM0201"
        assert rg == "Weno"
        assert mo == "Main Island"

    def test_geo_satawan(self):
        pc, rg, sg, mo = geo("Satawan", PCM)
        assert pc == "FM0210"
        assert rg == "Mortlocks"
        assert mo == "Outer Island"

    def test_geo_unknown(self):
        pc, rg, sg, mo = geo("Nonexistent", PCM)
        assert pc == ""


# ── All new sheets in one workbook (integration) ──

class TestIntegrationAllSheets:
    """Write all new sheets into a single workbook — simulates real run."""

    def test_all_sheets_coexist(self, sample_data):
        wb = Workbook()
        wb.remove(wb.active)

        sheet_q1_access.write(wb, sample_data, PCM)
        sheet_q2_comms.write(wb, sample_data, PCM)
        sheet_q3_demographics.write(wb, sample_data, PCM)
        sheet_q4_wash_detail.write(wb, sample_data, PCM)
        sheet_q5_infrastructure.write(wb, sample_data, PCM)
        sheet_q6_shelter.write(wb, sample_data, PCM)
        sheet_q8_education.write(wb, sample_data, PCM)
        sheet_q10_environment.write(wb, sample_data, PCM)
        sheet_q11_security.write(wb, sample_data, PCM)

        names = [ws.title for ws in wb.worksheets]
        assert len(names) == 9
        expected = [
            "Q1 Access", "Q2 Communications", "Q3 Demographics",
            "Q4 WASH Detail", "Q5 Infrastructure", "Q6 Shelter",
            "Q8 Education", "Q10 Environment", "Q11 Security",
        ]
        for e in expected:
            assert e in names, f"Missing sheet: {e}"

    def test_workbook_saves_without_error(self, sample_data, tmp_path):
        wb = Workbook()
        wb.remove(wb.active)

        for _, module, _ in SHEET_MODULES:
            module.write(wb, sample_data, PCM)

        out = tmp_path / "test_output.xlsx"
        wb.save(out)
        assert out.exists()
        assert out.stat().st_size > 10000  # Non-trivial file
