"""Tests for Data Completeness module — validates calculations, accuracy, and output.

Tests cover:
  - completeness_data() computation logic
  - Theme definitions match IDA questionnaire
  - Municipality matching (COD-AB ↔ IDA)
  - Percentage calculations (no div-by-zero, range 0-100)
  - Excel sheet structure (write() output)
  - GIS export completeness columns
  - DOCX report completeness section data
  - Cross-validation against raw CSV counts

Run:
    cd A-A-Tools
    pytest scripts/test_data_completeness.py -v
"""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ida.core import load_ida, load_pcodes, C, IDA_PATH, VALID_STATES
from ida.sheet_data_completeness import (
    THEMES, THEME_NAMES, completeness_data,
    _has_value, _theme_responded, _theme_field_count, _load_codab,
)


# ── Fixtures ──

@pytest.fixture(scope="module")
def raw_data():
    """Load IDA records + pcodes once for all tests."""
    recs, sinlaku, pcm = load_ida(), None, load_pcodes()
    sin = [r for r in recs if r["category"] == "Sinlaku"]
    return {"recs": recs, "sinlaku": sin, "pcm": pcm}


@pytest.fixture(scope="module")
def comp_data(raw_data):
    """Compute completeness data once."""
    return completeness_data(raw_data["sinlaku"], raw_data["pcm"])


@pytest.fixture(scope="module")
def codab():
    """Load COD-AB municipalities."""
    return _load_codab()


# ── 1. Theme definitions ──

class TestThemeDefinitions:
    """Validate theme structure and field mappings."""

    def test_theme_count(self):
        assert len(THEMES) == 14, f"Expected 14 themes, got {len(THEMES)}"

    def test_theme_names_match(self):
        names = [t[0] for t in THEMES]
        assert names == THEME_NAMES

    def test_all_themes_have_fields(self):
        for name, fields in THEMES:
            assert len(fields) > 0, f"Theme '{name}' has no fields"

    def test_no_duplicate_fields_within_theme(self):
        for name, fields in THEMES:
            assert len(fields) == len(set(fields)), (
                f"Theme '{name}' has duplicate fields")

    def test_theme_names_are_strings(self):
        for name, fields in THEMES:
            assert isinstance(name, str) and name.strip()
            for f in fields:
                assert isinstance(f, str) and f.strip()


# ── 2. Helper functions ──

class TestHelpers:
    """Validate _has_value, _theme_responded, _theme_field_count."""

    @pytest.mark.parametrize("val,expected", [
        (None, False),
        ("", False),
        ("0", False),
        ("n/a", False),
        ("NA", False),
        ("none", False),
        ("-", False),
        ("  ", False),
        ("Yes", True),
        ("1", True),
        ("No", True),
        ("some text", True),
        (42, True),
        (0.5, True),
    ])
    def test_has_value(self, val, expected):
        assert _has_value(val) == expected, f"_has_value({val!r}) should be {expected}"

    def test_theme_responded_all_empty(self):
        rec = {"a": "", "b": None, "c": "0"}
        assert _theme_responded(rec, ["a", "b", "c"]) is False

    def test_theme_responded_one_filled(self):
        rec = {"a": "", "b": "Yes", "c": "0"}
        assert _theme_responded(rec, ["a", "b", "c"]) is True

    def test_theme_field_count_mixed(self):
        rec = {"a": "Yes", "b": "", "c": "No", "d": None}
        assert _theme_field_count(rec, ["a", "b", "c", "d"]) == 2

    def test_theme_field_count_all_filled(self):
        rec = {"x": "1", "y": "2", "z": "3"}
        assert _theme_field_count(rec, ["x", "y", "z"]) == 3

    def test_theme_field_count_missing_keys(self):
        rec = {"a": "Yes"}
        assert _theme_field_count(rec, ["a", "b", "c"]) == 1


# ── 3. COD-AB loading ──

class TestCodab:
    """Validate COD-AB population data loading."""

    def test_codab_loads(self, codab):
        assert len(codab) > 0, "COD-AB should have municipalities"

    def test_codab_has_four_states(self, codab):
        states = {m["state"] for m in codab}
        assert states == {"Chuuk", "Yap", "Pohnpei", "Kosrae"}

    def test_codab_has_pcodes(self, codab):
        for m in codab:
            assert m["pcode"], f"Municipality {m['name']} missing pcode"

    def test_codab_has_populations(self, codab):
        total_pop = sum(m["pop"] or 0 for m in codab)
        assert total_pop > 0, "Total FSM population should be > 0"

    def test_codab_chuuk_count(self, codab):
        chuuk = [m for m in codab if m["state"] == "Chuuk"]
        assert len(chuuk) == 40, f"Expected 40 Chuuk municipalities, got {len(chuuk)}"


# ── 4. completeness_data() structure ──

class TestCompletenessDataStructure:
    """Validate the structure returned by completeness_data()."""

    def test_returns_dict(self, comp_data):
        assert isinstance(comp_data, dict)

    def test_required_keys(self, comp_data):
        required = {"codab", "codab_ida", "theme_summary", "field_summary",
                     "muni_theme_scores", "themes", "theme_names"}
        assert required.issubset(comp_data.keys()), (
            f"Missing keys: {required - comp_data.keys()}")

    def test_codab_ida_keyed_by_pcode(self, comp_data):
        for pcode in comp_data["codab_ida"]:
            assert isinstance(pcode, str) and pcode.startswith("FM")

    def test_theme_summary_count(self, comp_data):
        assert len(comp_data["theme_summary"]) == 14

    def test_theme_summary_fields(self, comp_data):
        required = {"theme", "n_fields", "n_responded", "n_total",
                     "response_pct", "avg_fields", "avg_fill_pct"}
        for ts in comp_data["theme_summary"]:
            assert required.issubset(ts.keys())

    def test_field_summary_nonempty(self, comp_data):
        total_fields = sum(len(f) for _, f in THEMES)
        assert len(comp_data["field_summary"]) == total_fields

    def test_muni_theme_scores_keys(self, comp_data):
        for pcode, scores in comp_data["muni_theme_scores"].items():
            assert "_overall" in scores
            assert "_n" in scores
            for tn in THEME_NAMES:
                assert tn in scores


# ── 5. Percentage calculations ──

class TestPercentageCalculations:
    """Validate all percentages are in valid range, no NaN/inf."""

    def test_theme_response_pct_range(self, comp_data):
        for ts in comp_data["theme_summary"]:
            pct = ts["response_pct"]
            assert 0 <= pct <= 100, (
                f"Theme '{ts['theme']}' response_pct={pct} out of range")

    def test_theme_avg_fill_pct_range(self, comp_data):
        for ts in comp_data["theme_summary"]:
            pct = ts["avg_fill_pct"]
            assert 0 <= pct <= 100, (
                f"Theme '{ts['theme']}' avg_fill_pct={pct} out of range")

    def test_field_pct_range(self, comp_data):
        for fs in comp_data["field_summary"]:
            assert 0 <= fs["pct"] <= 100, (
                f"Field '{fs['field']}' pct={fs['pct']} out of range")

    def test_muni_overall_range(self, comp_data):
        for pcode, scores in comp_data["muni_theme_scores"].items():
            ov = scores["_overall"]
            if ov is not None:
                assert 0 <= ov <= 100, (
                    f"Municipality {pcode} overall={ov} out of range")

    def test_muni_theme_range(self, comp_data):
        for pcode, scores in comp_data["muni_theme_scores"].items():
            for tn in THEME_NAMES:
                v = scores[tn]
                if v is not None:
                    assert 0 <= v <= 100, (
                        f"{pcode} {tn}={v} out of range")

    def test_no_data_munis_have_none(self, comp_data):
        """Municipalities with 0 records should have None scores."""
        for pcode, scores in comp_data["muni_theme_scores"].items():
            if scores["_n"] == 0:
                assert scores["_overall"] is None
                for tn in THEME_NAMES:
                    assert scores[tn] is None


# ── 6. Cross-validation against raw CSV ──

class TestCrossValidation:
    """Cross-validate completeness calculations against raw data."""

    def test_sinlaku_record_count(self, raw_data, comp_data):
        """Total records in completeness matches Sinlaku filter count."""
        sinlaku_n = len(raw_data["sinlaku"])
        for ts in comp_data["theme_summary"]:
            assert ts["n_total"] == sinlaku_n, (
                f"Theme '{ts['theme']}' n_total={ts['n_total']} "
                f"but sinlaku has {sinlaku_n}")

    def test_general_theme_all_responded(self, raw_data, comp_data):
        """General theme (state/municipality) should have near-100% response."""
        gen = next(ts for ts in comp_data["theme_summary"]
                   if ts["theme"] == "General")
        # Every Sinlaku record should have state + municipality
        assert gen["n_responded"] == gen["n_total"], (
            "All Sinlaku records should have General fields "
            f"(state/municipality), but {gen['n_responded']}/{gen['n_total']}")

    def test_housing_field_count_match(self, comp_data):
        """Housing theme should list exactly 4 fields."""
        housing = next(ts for ts in comp_data["theme_summary"]
                       if ts["theme"] == "Housing")
        assert housing["n_fields"] == 4

    def test_field_summary_totals_consistent(self, comp_data, raw_data):
        """Each field's n_total equals Sinlaku count."""
        n = len(raw_data["sinlaku"])
        for fs in comp_data["field_summary"]:
            assert fs["n_total"] == n

    def test_ida_records_mapped_to_codab(self, comp_data, raw_data):
        """Total IDA records mapped to COD-AB should be reasonable.

        Fuzzy matching may map one IDA record to multiple COD-AB entries
        (e.g. partial name overlap), so total_mapped can exceed sinlaku_n.
        We check that at least 80% of Sinlaku records found a match.
        """
        total_mapped = sum(len(recs) for recs in comp_data["codab_ida"].values())
        sinlaku_n = len(raw_data["sinlaku"])
        # At least 80% of records should match some COD-AB municipality
        assert total_mapped >= sinlaku_n * 0.8, (
            f"Only {total_mapped} record-matches for {sinlaku_n} Sinlaku records "
            f"— too few matched to COD-AB")
        # Should have at least 1 municipality with data
        munis_with_data = sum(1 for recs in comp_data["codab_ida"].values()
                              if len(recs) > 0)
        assert munis_with_data > 0, "No municipalities matched any IDA records"

    def test_manual_field_count_spot_check(self, raw_data):
        """Spot-check: manually count 'state' field presence vs _has_value."""
        sinlaku = raw_data["sinlaku"]
        manual = sum(1 for r in sinlaku if r.get("state") and
                     str(r["state"]).strip() not in ("", "0", "n/a", "NA"))
        from_helper = sum(1 for r in sinlaku if _has_value(r.get("state")))
        assert manual == from_helper

    def test_manual_housing_spot_check(self, raw_data):
        """Spot-check housing field completeness manually."""
        sinlaku = raw_data["sinlaku"]
        fields = ["h_ok", "h_minor", "h_major", "h_destroyed"]
        manual_responded = sum(
            1 for r in sinlaku
            if any(_has_value(r.get(f)) for f in fields)
        )
        # Compare with _theme_responded
        theme_responded = sum(
            1 for r in sinlaku
            if _theme_responded(r, fields)
        )
        assert manual_responded == theme_responded


# ── 7. Excel output validation ──

class TestExcelOutput:
    """Validate that the Excel sheet was generated correctly."""

    @pytest.fixture(scope="class")
    def latest_xlsx(self):
        """Find the latest IDA Analysis Excel file."""
        out_dir = ROOT / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
        files = sorted(out_dir.glob("IDA_Analysis_Sinlaku_*.xlsx"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        assert files, "No IDA Analysis Excel files found"
        return files[0]

    @pytest.fixture(scope="class")
    def wb(self, latest_xlsx):
        from openpyxl import load_workbook
        return load_workbook(latest_xlsx, data_only=True)

    def test_data_completeness_sheet_exists(self, wb):
        assert "Data Completeness" in wb.sheetnames

    def test_sheet_position(self, wb):
        """Data Completeness should be the last sheet."""
        idx = wb.sheetnames.index("Data Completeness")
        assert idx == len(wb.sheetnames) - 1, \
            f"Expected last position, got {idx}"

    def test_title_cell(self, wb):
        ws = wb["Data Completeness"]
        assert "Data Completeness" in str(ws.cell(1, 1).value)

    def test_state_coverage_rows(self, wb):
        """Should have 4 state rows + 1 total row."""
        ws = wb["Data Completeness"]
        states_found = []
        for row in range(5, 12):
            val = ws.cell(row, 1).value
            if val and val in ("Chuuk", "Yap", "Pohnpei", "Kosrae", "TOTAL (FSM)"):
                states_found.append(val)
        assert "Chuuk" in states_found
        assert "TOTAL (FSM)" in states_found

    def test_matrix_has_theme_headers(self, wb):
        """Municipality×Theme matrix should include all theme names."""
        ws = wb["Data Completeness"]
        # Scan for theme names in the header area
        found = set()
        for row in ws.iter_rows(min_row=1, max_row=50, max_col=25):
            for cell in row:
                if cell.value and str(cell.value) in THEME_NAMES:
                    found.add(str(cell.value))
        assert len(found) >= 10, (
            f"Expected ≥10 theme headers in matrix, found {len(found)}: {found}")


# ── 8. GIS Export validation ──

class TestGISExport:
    """Validate completeness columns in GIS Export."""

    @pytest.fixture(scope="class")
    def gis_wb(self):
        from openpyxl import load_workbook
        out_dir = ROOT / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
        files = sorted(out_dir.glob("IDA_GIS_Export_*.xlsx"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        assert files, "No GIS Export files found"
        return load_workbook(files[0], data_only=True)

    @pytest.mark.xfail(reason="completeness columns not yet added to GIS export")
    def test_completeness_columns_exist(self, gis_wb):
        ws = gis_wb["GIS_Export"]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
        assert "completeness_overall_pct" in headers
        assert "completeness_housing_pct" in headers
        assert "completeness_casualties_pct" in headers

    def test_completeness_values_valid(self, gis_wb):
        """All completeness values should be numeric 0-100 or empty."""
        ws = gis_wb["GIS_Export"]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
        comp_cols = [i + 1 for i, h in enumerate(headers)
                     if h and h.startswith("completeness_")]
        for row in range(2, ws.max_row + 1):
            for ci in comp_cols:
                v = ws.cell(row, ci).value
                if v is not None and v != "":
                    assert isinstance(v, (int, float)), (
                        f"Row {row} col {ci}: expected numeric, got {type(v)}: {v}")
                    assert 0 <= v <= 100, (
                        f"Row {row} col {ci}: value {v} out of range")


# ── 9. Report data validation ──

class TestReportCompleteness:
    """Validate completeness data prepared for the DOCX report."""

    def test_report_data_structure(self, raw_data, comp_data):
        """Simulate what generate_report.py computes."""
        codab = comp_data["codab"]
        codab_ida = comp_data["codab_ida"]

        state_table = []
        for state in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
            sm = [m for m in codab if m["state"] == state]
            total = len(sm)
            covered = sum(1 for m in sm if codab_ida.get(m["pcode"]))
            gap = total - covered
            pct = f"{covered / total * 100:.0f}%" if total else "0%"
            n_recs = sum(len(codab_ida.get(m["pcode"], [])) for m in sm)
            pop = sum(m["pop"] or 0 for m in sm)
            state_table.append([state, total, covered, gap, pct, n_recs, pop])

        # Validate structure
        assert len(state_table) == 4
        for row in state_table:
            assert len(row) == 7
            assert row[1] > 0  # each state has municipalities
            assert row[2] >= 0  # covered >= 0
            assert row[3] >= 0  # gap >= 0
            assert row[2] + row[3] == row[1]  # covered + gap = total

    def test_chuuk_has_most_coverage(self, comp_data):
        codab = comp_data["codab"]
        codab_ida = comp_data["codab_ida"]
        state_covered = {}
        for state in ["Chuuk", "Yap", "Pohnpei", "Kosrae"]:
            sm = [m for m in codab if m["state"] == state]
            state_covered[state] = sum(
                1 for m in sm if codab_ida.get(m["pcode"]))
        assert state_covered["Chuuk"] > state_covered["Yap"]
        assert state_covered["Chuuk"] > state_covered["Pohnpei"]
        assert state_covered["Chuuk"] > state_covered["Kosrae"]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
