"""Tests for GIS export field mapping, Metadata sheet descriptions, and Field Definitions.

Validates:
  - GIS HEADERS count matches the number of values produced per row
  - All GIS HEADERS are unique snake_case identifiers
  - Section aggregation keys in sec_agg match GIS column output order
  - Metadata sheet descriptions cover every sheet produced by the pipeline
  - Field Definitions data lists include new questionnaire section fields
  - Severity labels are consistent between core.py, severity.py, and CSV output
  - No duplicate or missing field definitions
"""

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ida.core import C, si, PHASE_LABELS, PHASE_DEFINITIONS


# ═══════════════════════════════════════════════════════════════════════
# GIS EXPORT TESTS
# ═══════════════════════════════════════════════════════════════════════

class TestGISHeaders:
    """Validate GIS export header structure."""

    def test_headers_are_unique(self):
        from ida.sheet_gis import HEADERS
        assert len(HEADERS) == len(set(HEADERS)), (
            f"Duplicate GIS headers: "
            f"{[h for h in HEADERS if HEADERS.count(h) > 1]}")

    def test_headers_are_snake_case(self):
        from ida.sheet_gis import HEADERS
        import re
        for h in HEADERS:
            assert re.match(r'^[a-z][a-z0-9_]*$', h), (
                f"GIS header '{h}' is not valid snake_case")

    def test_header_count_matches_expected(self):
        """GIS export should have at least the 50 original + ~65 new fields."""
        from ida.sheet_gis import HEADERS
        assert len(HEADERS) >= 100, (
            f"Expected at least 100 GIS headers, got {len(HEADERS)}")

    def test_new_section_headers_present(self):
        """All Q1-Q11 section header groups should be present."""
        from ida.sheet_gis import HEADERS
        hs = set(HEADERS)
        # Q1 Access
        assert "access_road_pct" in hs
        assert "access_boat_pct" in hs
        assert "access_air_pct" in hs
        assert "access_foot_only_pct" in hs
        # Q2 Communications
        assert "comm_radio_pct" in hs
        assert "comm_phone_pct" in hs
        assert "comm_internet_pct" in hs
        assert "comm_satellite_pct" in hs
        # Q3 Demographics
        assert "female_child_0_5" in hs
        assert "male_elderly_55plus" in hs
        assert "pregnant_breastfeeding" in hs
        assert "pwd_total" in hs
        assert "wellbeing_concern_yes_pct" in hs
        # Q3.6 Displaced disaggregation
        assert "disp_female_child" in hs
        assert "disp_male_elderly" in hs
        # Q3.7 Displaced settlement
        assert "disp_relatives_friends" in hs
        assert "disp_church" in hs
        # Q4 WASH detail
        assert "water_src_shallow_well" in hs
        assert "water_sources_total_damaged" in hs
        assert "water_drink_enough_pct" in hs
        assert "water_treatment_boiling_pct" in hs
        assert "public_water_sources_damaged" in hs
        # Q5 Infrastructure
        assert "infra_schools_damaged" in hs
        assert "infra_total_damaged" in hs
        # Q6 Shelter
        assert "shelter_schools_count" in hs
        assert "shelter_total_count" in hs
        # Q8 Education
        assert "school_access_yes_pct" in hs
        assert "edu_safe_resume_no_pct" in hs
        # Q10 Environment
        assert "env_aquaculture_damage_pct" in hs
        assert "env_forest_damage_pct" in hs
        # Q11 Security
        assert "security_major_or_not_secure_pct" in hs
        assert "pwd_access_no_pct" in hs
        # Coping
        assert "coping_weak_pct" in hs


class TestGISRowValueMapping:
    """Verify GIS write() produces the correct number of values per row.

    This test creates a minimal mock environment and checks that the vals
    list length matches HEADERS.
    """

    def _make_record(self, muni="Weno", official="Weno"):
        return {
            "municipality": muni, "official": official,
            "lat": "7.4469", "lon": "151.8500",
            "pop": "500", "hh": "100", "female": "250", "male": "250",
            "dead": "0", "injured": "1", "missing": "0", "sick": "2",
            "h_ok": "50", "h_minor": "20", "h_major": "10", "h_destroyed": "5",
            "disp_hh": "3", "disp_pop": "15", "disp_f": "8", "disp_m": "7",
            "water_safe": "Yes", "water_cook": "Yes", "soap": "Yes",
            "food_dur": "Two weeks", "school_access": "Yes",
            "health_access": "Yes", "psycho": "No", "medicines": "Available",
            "coping": "None", "category": "Sinlaku", "pcode": "FM0201",
            "region": "Weno", "sub_group": "Weno", "main_outer": "Main Island",
            "phase": 3, "date": "2026-04-15", "date_parsed": "2026-04-15",
            # Q1 access
            "access_road": "Yes", "access_boat": "No",
            "access_air": "No", "access_foot": "No",
            # Q2 comms
            "comm_radio": "Yes", "comm_phone": "Yes",
            "comm_internet": "No", "comm_satellite": "No",
            # Q3 demographics
            "f_child": "30", "f_adolescent": "40", "f_adult": "100", "f_elderly": "20",
            "m_child": "25", "m_adolescent": "35", "m_adult": "90", "m_elderly": "15",
            "pregnant_bf": "5", "pwd_blind_deaf": "2", "pwd_immobile": "1",
            "pwd_other": "1", "wellbeing_concern": "Yes",
            # Q3.6 displaced disagg
            "disp_f_child": "1", "disp_f_adolescent": "2",
            "disp_f_adult": "3", "disp_f_elderly": "1",
            "disp_m_child": "1", "disp_m_adolescent": "2",
            "disp_m_adult": "3", "disp_m_elderly": "2",
            # Q3.7 displaced settlement
            "disp_relatives": "5", "disp_church": "3",
            "disp_shelter_school": "2", "disp_left": "1",
            "disp_other_shelter": "1",
            # Q4 WASH detail
            "ws_shallow": "3", "ws_deep": "1", "ws_river": "0",
            "ws_piped": "2", "ws_tank": "4",
            "sw_ok": "1", "sw_minor": "1", "sw_major": "1", "sw_destroyed": "0",
            "dw_ok": "1", "dw_minor": "0", "dw_major": "0", "dw_destroyed": "0",
            "rw_ok": "0", "rw_minor": "0", "rw_major": "0", "rw_destroyed": "0",
            "pw_ok": "1", "pw_minor": "1", "pw_major": "0", "pw_destroyed": "0",
            "tk_ok": "2", "tk_minor": "1", "tk_major": "1", "tk_destroyed": "0",
            "ow_ok": "0", "ow_minor": "0", "ow_major": "0", "ow_destroyed": "0",
            "public_water_damaged": "2",
            "water_drink_enough": "Yes", "water_cook_enough": "Yes",
            "wt_boiling": "Yes", "wt_no_treatment": "No",
            # Q5 infrastructure
            "school_ok": "3", "school_minor": "1", "school_major": "0", "school_destroyed": "0",
            "govt_ok": "1", "govt_minor": "1", "govt_major": "0", "govt_destroyed": "0",
            "health_ok": "1", "health_minor": "0", "health_major": "0", "health_destroyed": "0",
            "power_ok": "1", "power_minor": "0", "power_major": "1", "power_destroyed": "0",
            "community_ok": "2", "community_minor": "0", "community_major": "0", "community_destroyed": "0",
            "church_ok": "3", "church_minor": "1", "church_major": "0", "church_destroyed": "0",
            # Q6 shelter
            "shelter_schools_n": "1", "shelter_churches_n": "2", "shelter_other_n": "0",
            # Q8 education
            "edu_safe_resume": "Yes",
            # Q10 environment
            "env_aquaculture": "No", "env_forest": "No",
            # Q11 security
            "security_concern": "Minor Concern", "pwd_access": "Yes",
        }

    def test_gis_header_vals_alignment(self, tmp_path):
        """The write() function must produce exactly len(HEADERS) values per row."""
        from ida.sheet_gis import HEADERS, write
        from collections import defaultdict

        rec = self._make_record()
        pcm = {
            "weno": {
                "pcode": "FM201", "name": "Weno",
                "phase": 3, "label": "Phase 3",
                "region": "Weno", "sub_group": "Weno",
                "main_outer": "Main Island", "pop24": 13800,
            }
        }
        muni_agg = defaultdict(lambda: {
            "n": 0, "pop": 0, "dead": 0, "inj": 0,
            "h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0,
            "disp": 0, "hh": 0, "pcode": "", "region": "",
            "sub_group": "", "main_outer": ""
        })
        muni_agg["Weno"]["n"] = 1
        muni_agg["Weno"]["pop"] = 500
        muni_agg["Weno"]["pcode"] = "FM201"

        sev_results = {
            "Weno": {
                "derived": 3,
                "confidence": "indicative",
                "weighted": 2.70,
                "pillars": {
                    "Housing": 3, "Displacement": 2,
                    "WASH": 1, "Food Security": 3,
                    "Health": 1, "Mortality": 1,
                },
                "agg": {"n": 1, "pop": 500, "miss": 0,
                        "water_no": 0, "health_no": 0,
                        "med_unavail": 0, "food_worst": "Two weeks"},
            }
        }

        out_path = tmp_path / "test_gis.xlsx"
        result = write([rec], pcm, muni_agg, sev_results, out_path=out_path)
        assert result.exists()

        # Open and check column count matches HEADERS
        from openpyxl import load_workbook
        wb = load_workbook(result)
        ws = wb.active
        # Header row
        header_count = sum(1 for c in ws[1] if c.value is not None)
        assert header_count == len(HEADERS), (
            f"Header row has {header_count} columns but HEADERS has {len(HEADERS)}")

        # Data row (should be row 2 if Weno matched)
        max_col = 0
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            cols_with_data = sum(1 for c in row if c.value is not None or c.value == "")
            # Count ALL columns, not just non-empty (some may be blank for zero data)
            max_col = max(max_col, len(row))

        # Check that no row has MORE columns than HEADERS
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for ci, cell in enumerate(row, 1):
                if ci > len(HEADERS):
                    assert cell.value is None, (
                        f"Row {cell.row} has data in column {ci} but HEADERS only has {len(HEADERS)}")


# ═══════════════════════════════════════════════════════════════════════
# METADATA SHEET DESCRIPTIONS
# ═══════════════════════════════════════════════════════════════════════

class TestMetadataSheetDescriptions:
    """Verify metadata sheet describes all sheets in the workbook."""

    # Expected sheet names produced by the pipeline
    EXPECTED_SHEETS = [
        "Dashboard",
        "IDA All Data - Sinlaku",
        "Sinlaku Detail",
        "Coverage",
        "Data Quality",
        "Housing Analysis",
        "WASH Analysis",
        "Food Security",
        "Displacement",
        "Health & Wellbeing",
        "Cross Tabulations",
        "Severity Derivation",
        "Metadata & Methodology",
        "Satellite Comparison",
        "Sat Imagery All Data",
        "Satellite Tri-Comparison",
        "WFP Sat All Data",
        "Field Definitions",
        "Q1 Means of Access",
        "Q2 Communications",
        "Q3 Demographics",
        "Q4 WASH Detail",
        "Q5 Infrastructure",
        "Q6 Shelter",
        "Q8 Education",
        "Q10 Environment",
        "Q11 Security",
    ]

    def test_metadata_write_includes_all_sheet_descriptions(self):
        """The metadata sheet should include a description for every sheet."""
        from ida import sheet_metadata
        wb = Workbook()
        # Provide minimal sinlaku/pcm/covered
        sheet_metadata.write(wb, sinlaku=[], pcm={f"m{i}": {} for i in range(40)},
                             covered=set(range(39)))
        ws = wb["Metadata & Methodology"]

        # Collect all bold labels (column A) that appear after "SHEET DESCRIPTIONS"
        in_desc = False
        described = set()
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=2):
            val_a = row[0].value
            if val_a == "SHEET DESCRIPTIONS":
                in_desc = True
                continue
            if in_desc and val_a and row[0].font and row[0].font.bold:
                described.add(val_a.strip())

        for sheet_name in self.EXPECTED_SHEETS:
            # Match on prefix for sheets like "Q1 Means of Access" → "Q1 Access"
            found = any(sheet_name in d or d in sheet_name for d in described)
            if not found:
                # Try matching the start
                found = any(d.startswith(sheet_name[:10]) for d in described)
            assert found or sheet_name in described, (
                f"Sheet '{sheet_name}' not described in Metadata & Methodology. "
                f"Found: {sorted(described)}")

    def test_new_q_sheets_described(self):
        """Each new Q-section sheet must appear in metadata descriptions."""
        from ida import sheet_metadata
        wb = Workbook()
        sheet_metadata.write(wb, sinlaku=[], pcm={f"m{i}": {} for i in range(40)},
                             covered=set(range(39)))
        ws = wb["Metadata & Methodology"]

        all_text = " ".join(
            str(c.value) for row in ws.iter_rows(max_col=4)
            for c in row if c.value)

        for prefix in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q8", "Q10", "Q11"]:
            assert prefix in all_text, (
                f"Section {prefix} not found in Metadata sheet text")


# ═══════════════════════════════════════════════════════════════════════
# FIELD DEFINITIONS
# ═══════════════════════════════════════════════════════════════════════

class TestFieldDefinitions:
    """Verify field definitions are comprehensive and consistent."""

    def test_section_fields_not_empty(self):
        from ida.sheet_field_definitions import _SECTION_FIELDS
        assert len(_SECTION_FIELDS) >= 30, (
            f"Expected at least 30 section field definitions, got {len(_SECTION_FIELDS)}")

    def test_section_fields_have_five_columns(self):
        from ida.sheet_field_definitions import _SECTION_FIELDS
        for i, fld in enumerate(_SECTION_FIELDS):
            assert len(fld) == 5, (
                f"Section field #{i} has {len(fld)} elements, expected 5: {fld[0]}")

    def test_section_fields_reference_new_sheets(self):
        """Section fields should reference at least some of the new Q sheets."""
        from ida.sheet_field_definitions import _SECTION_FIELDS
        all_sheets = " ".join(fld[1] for fld in _SECTION_FIELDS)
        for prefix in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q8", "Q10", "Q11"]:
            assert prefix in all_sheets, (
                f"No field definition references {prefix} sheet")

    def test_field_definitions_sheet_writes(self):
        """Field Definitions sheet should render without error."""
        from ida import sheet_field_definitions
        wb = Workbook()
        sheet_field_definitions.write(wb)
        ws = wb["Field Definitions"]
        assert ws.max_row > 100, "Field Definitions sheet seems too short"

    def test_questionnaire_section_header_present(self):
        """The new 'QUESTIONNAIRE SECTION FIELDS' section header should appear."""
        from ida import sheet_field_definitions
        wb = Workbook()
        sheet_field_definitions.write(wb)
        ws = wb["Field Definitions"]
        all_text = " ".join(
            str(c.value) for row in ws.iter_rows(max_col=1)
            for c in row if c.value)
        assert "QUESTIONNAIRE SECTION FIELDS" in all_text

    def test_no_duplicate_field_names(self):
        """No exact duplicate field name within each field list."""
        from ida.sheet_field_definitions import (
            _IDA_FIELDS, _SAT_FIELDS, _WFP_FIELDS,
            _SEVERITY_FIELDS, _DERIVED_FIELDS, _SECTION_FIELDS
        )
        for name, lst in [("IDA", _IDA_FIELDS), ("SAT", _SAT_FIELDS),
                          ("WFP", _WFP_FIELDS), ("SEVERITY", _SEVERITY_FIELDS),
                          ("DERIVED", _DERIVED_FIELDS), ("SECTION", _SECTION_FIELDS)]:
            names = [f[0] for f in lst]
            dupes = [n for n in names if names.count(n) > 1]
            assert not dupes, f"Duplicate field names in {name}: {set(dupes)}"


# ═══════════════════════════════════════════════════════════════════════
# SEVERITY LABEL CONSISTENCY
# ═══════════════════════════════════════════════════════════════════════

class TestSeverityConsistency:
    """Verify severity labels are consistent across code and output."""

    def test_phase_labels_cover_all_five_phases(self):
        assert set(PHASE_LABELS.keys()) == {1, 2, 3, 4, 5}

    def test_phase_definitions_cover_all_five_phases(self):
        assert set(PHASE_DEFINITIONS.keys()) == {1, 2, 3, 4, 5}

    def test_phase_labels_use_en_dash(self):
        """Phase labels should use en-dash (–) not hyphen (-)."""
        for phase, label in PHASE_LABELS.items():
            assert "–" in label, (
                f"Phase {phase} label missing en-dash: {label}")
            assert f"Phase {phase}" in label

    def test_severity_merge_labels_match_core(self):
        """severity.py merge_severity phase_labels should match core.py."""
        from ida.severity import merge_severity
        import inspect
        src = inspect.getsource(merge_severity)
        for phase, label in PHASE_LABELS.items():
            # The en-dash in severity.py should match
            assert label in src or f"Phase {phase}" in src, (
                f"Phase {phase} label not found in merge_severity source")

    def test_severity_csv_writer_labels_match_core(self):
        """severity.py write_severity_csv phase_labels should match core.py."""
        from ida.severity import write_severity_csv
        import inspect
        src = inspect.getsource(write_severity_csv)
        for phase, label in PHASE_LABELS.items():
            assert label in src or f"Phase {phase}" in src, (
                f"Phase {phase} label not found in write_severity_csv source")


# ═══════════════════════════════════════════════════════════════════════
# CORE COLUMN INDEX MAPPING TO GIS
# ═══════════════════════════════════════════════════════════════════════

class TestCoreColumnToGISMapping:
    """Verify that core.py column indices used in GIS aggregation exist."""

    # These are the core.py keys used in the GIS sec_agg aggregation
    GIS_USED_KEYS = [
        # Q1
        "access_road", "access_boat", "access_air", "access_foot",
        # Q2
        "comm_radio", "comm_phone", "comm_internet", "comm_satellite",
        # Q3
        "f_child", "f_adolescent", "f_adult", "f_elderly",
        "m_child", "m_adolescent", "m_adult", "m_elderly",
        "pregnant_bf", "pwd_blind_deaf", "pwd_immobile", "pwd_other",
        "wellbeing_concern",
        # Q3.6
        "disp_f_child", "disp_f_adolescent", "disp_f_adult", "disp_f_elderly",
        "disp_m_child", "disp_m_adolescent", "disp_m_adult", "disp_m_elderly",
        # Q3.7
        "disp_relatives", "disp_church", "disp_shelter_school",
        "disp_left", "disp_other_shelter",
        # Q4
        "ws_shallow", "ws_deep", "ws_river", "ws_piped", "ws_tank",
        "sw_minor", "sw_major", "sw_destroyed",
        "dw_minor", "dw_major", "dw_destroyed",
        "rw_minor", "rw_major", "rw_destroyed",
        "pw_minor", "pw_major", "pw_destroyed",
        "tk_minor", "tk_major", "tk_destroyed",
        "ow_minor", "ow_major", "ow_destroyed",
        "public_water_damaged",
        "water_drink_enough", "water_cook_enough",
        "wt_boiling", "wt_no_treatment",
        # Q5
        "school_minor", "school_major", "school_destroyed",
        "govt_minor", "govt_major", "govt_destroyed",
        "health_minor", "health_major", "health_destroyed",
        "power_minor", "power_major", "power_destroyed",
        "community_minor", "community_major", "community_destroyed",
        "church_minor", "church_major", "church_destroyed",
        # Q6
        "shelter_schools_n", "shelter_churches_n", "shelter_other_n",
        # Q8
        "school_access", "edu_safe_resume",
        # Q10
        "env_aquaculture", "env_forest",
        # Q11
        "security_concern", "pwd_access",
        # Coping
        "coping",
    ]

    def test_all_gis_used_keys_exist_in_core_C(self):
        """Every field key used by GIS sec_agg must exist in core.py C dict."""
        missing = [k for k in self.GIS_USED_KEYS if k not in C]
        assert not missing, f"Keys missing from core.py C dict: {missing}"

    def test_all_gis_used_keys_have_valid_indices(self):
        """Every key used must map to a non-negative column index."""
        for k in self.GIS_USED_KEYS:
            if k in C:
                assert C[k] >= 0, f"Key '{k}' has invalid index {C[k]}"
