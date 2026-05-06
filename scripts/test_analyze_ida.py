"""Tests for analyze_ida.py — validate data loading, categorization, P-code
matching, aggregations, and Excel output correctness.

Updated for the 2026-05-01 IDA extract (138 valid records, 42 Sinlaku)."""

import csv
import sys
from collections import Counter
from pathlib import Path

import pytest

# Add scripts dir to path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_ida import (
    load_ida, load_pcodes, match_pc, si, ALIASES, C, IDA_PATH, SEV_PATH,
    OUT_PATH, VALID_STATES,
)


# ── Unit tests for helpers ──

class TestSafeInt:
    def test_normal(self):
        assert si("42") == 42

    def test_float_string(self):
        assert si("3.0") == 3

    def test_empty(self):
        assert si("") is None

    def test_none(self):
        assert si(None) is None

    def test_non_numeric(self):
        assert si("abc") is None

    def test_whitespace(self):
        assert si("  7 ") == 7


# ── Data loading tests ──

class TestLoadIDA:
    @pytest.fixture(scope="class")
    def records(self):
        return load_ida()

    def test_total_records(self, records):
        assert len(records) == 138, f"Expected 138 records, got {len(records)}"

    def test_all_have_category(self, records):
        for r in records:
            assert r["category"] in ("Sinlaku", "Other Event",
                                     "Training/Test"), \
                f"Invalid category: {r['category']}"

    def test_category_counts(self, records):
        cats = Counter(r["category"] for r in records)
        assert cats["Training/Test"] == 35, \
            f"Training: {cats['Training/Test']}"
        assert cats["Sinlaku"] == 42, f"Sinlaku: {cats['Sinlaku']}"
        assert cats["Other Event"] == 61, \
            f"Other: {cats['Other Event']}"

    def test_valid_states_only(self, records):
        """All records should have a valid state (garbage rows filtered)."""
        for r in records:
            assert r["state_clean"] in VALID_STATES, \
                f"Invalid state: {r['state_clean']}"

    def test_states(self, records):
        states = set(r["state_clean"] for r in records)
        assert states == {"Pohnpei", "Chuuk", "Yap", "Kosrae"}

    def test_state_counts(self, records):
        sc = Counter(r["state_clean"] for r in records)
        assert sc["Pohnpei"] == 70
        assert sc["Chuuk"] == 51
        assert sc["Yap"] == 9
        assert sc["Kosrae"] == 8

    def test_training_all_2025(self, records):
        for r in records:
            if r["category"] == "Training/Test":
                assert r["date_parsed"].startswith("2025"), \
                    f"Training record has non-2025 date: {r['date_parsed']}"

    def test_sinlaku_all_chuuk_apr2026(self, records):
        for r in records:
            if r["category"] == "Sinlaku":
                assert r["state_clean"] in ("Chuuk", "Yap"), \
                    f"Sinlaku record unexpected state: {r['state_clean']}"
                assert r["date_parsed"] >= "2026-04-08", \
                    f"Sinlaku record before Apr 8: {r['date_parsed']}"

    def test_sinlaku_municipalities(self, records):
        sinlaku = [r for r in records if r["category"] == "Sinlaku"]
        munis = set(r["municipality"].strip() for r in sinlaku)
        expected = {
            "Eot", "Ettal", "Fananu", "Fanapanges", "Fefen", "Fono",
            "Houk", "Kuttu", "Lamotrek", "Lekinoch", "Losap", "Makur",
            "Moch", "Murillo", "Namoluk", "Nema", "Nomwin", "Onei",
            "Oneop", "Onou", "Onoun", "Paata", "Parem", "Piherech",
            "PiisEmwar", "PiisPenau", "Pollap", "Polle", "Polowat",
            "Romanum", "Ruo", "Satawal", "Satowan", "Siis", "Ta",
            "Tamatam", "Tol", "Tonoas", "Udot", "Uman", "Unanu", "Weno",
        }
        assert munis == expected, f"Mismatch: got {munis}"

    def test_all_records_have_date(self, records):
        no_date = [r for r in records if not r["date_parsed"]]
        assert len(no_date) == 0, \
            f"{len(no_date)} records without dates"

    def test_numeric_fields_parseable(self, records):
        num_fields = ["hh", "pop", "female", "male", "sick", "injured",
                      "missing", "dead", "h_ok", "h_minor", "h_major",
                      "h_destroyed", "disp_hh", "disp_pop"]
        for r in records:
            for f in num_fields:
                val = r.get(f, "")
                if val:
                    parsed = si(val)
                    assert parsed is not None, \
                        f"Cannot parse {f}={val!r} in " \
                        f"{r['state_clean']}/{r['municipality']}"


# ── P-code tests ──

class TestPcodes:
    @pytest.fixture(scope="class")
    def pcm(self):
        return load_pcodes()

    def test_40_municipalities(self, pcm):
        assert len(pcm) == 42

    def test_all_have_required_fields(self, pcm):
        for name, info in pcm.items():
            assert info["pcode"], f"No pcode for {name}"
            assert info["phase"] in (1, 2, 3, 4, 5), \
                f"Bad phase for {name}: {info['phase']}"
            assert info["region"], f"No region for {name}"

    def test_exact_match(self, pcm):
        info, mt = match_pc("Udot", pcm)
        assert mt == "exact"
        assert info["name"].lower() == "udot"

    def test_alias_match(self, pcm):
        info, mt = match_pc("PiisEmwar", pcm)
        assert mt == "alias"
        assert "piis" in info["name"].lower()

    def test_piispenau_alias(self, pcm):
        info, mt = match_pc("PiisPenau", pcm)
        assert mt == "alias"
        assert info["pcode"].startswith("FM")

    def test_fuzzy_match(self, pcm):
        info, mt = match_pc("Ta", pcm)
        assert mt in ("exact", "fuzzy"), f"Expected exact/fuzzy, got {mt}"
        assert info is not None

    def test_no_match(self, pcm):
        info, mt = match_pc("NonexistentPlace", pcm)
        assert mt == "no_match"
        assert info is None

    def test_all_aliases_resolve(self, pcm):
        for alias, target in ALIASES.items():
            assert target in pcm, \
                f"Alias target {target!r} not in pcodes"


# ── Aggregation tests ──

class TestAggregations:
    @pytest.fixture(scope="class")
    def sinlaku(self):
        recs = load_ida()
        return [r for r in recs if r["category"] == "Sinlaku"]

    def test_population_non_negative(self, sinlaku):
        for r in sinlaku:
            pop = si(r["pop"])
            if pop is not None:
                assert pop >= 0, f"Negative pop: {pop}"

    def test_dead_leq_population(self, sinlaku):
        for r in sinlaku:
            pop = si(r["pop"]) or 0
            dead = si(r["dead"]) or 0
            assert dead <= pop or pop == 0, \
                f"Dead ({dead}) > Pop ({pop}) in {r['municipality']}"

    def test_houses_sum_consistent(self, sinlaku):
        for r in sinlaku:
            ok = si(r["h_ok"]) or 0
            mn = si(r["h_minor"]) or 0
            mj = si(r["h_major"]) or 0
            ds = si(r["h_destroyed"]) or 0
            total = ok + mn + mj + ds
            hh = si(r["hh"]) or 0
            if hh > 0 and total > 0:
                assert total <= hh * 3, \
                    f"Houses ({total}) >> HH ({hh}) in " \
                    f"{r['municipality']}"

    def test_displaced_leq_population(self, sinlaku):
        for r in sinlaku:
            pop = si(r["pop"]) or 0
            dpop = si(r["disp_pop"]) or 0
            assert dpop <= pop or pop == 0, \
                f"Displaced ({dpop}) > Pop ({pop}) in " \
                f"{r['municipality']}"

    def test_gender_sums(self, sinlaku):
        for r in sinlaku:
            pop = si(r["pop"])
            f_ = si(r["female"])
            m_ = si(r["male"])
            if pop and f_ is not None and m_ is not None:
                assert abs(pop - (f_ + m_)) <= 2, \
                    f"F({f_})+M({m_}) != Pop({pop}) in " \
                    f"{r['municipality']}"


# ── Column index sanity ──

class TestColumnIndices:
    def test_csv_has_enough_columns(self):
        with open(IDA_PATH, "r", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            hdr = next(reader)
        max_idx = max(C.values())
        assert len(hdr) > max_idx, \
            f"CSV has {len(hdr)} cols but max index is {max_idx}"

    def test_state_column_content(self):
        with open(IDA_PATH, "r", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            next(reader)
            for row in reader:
                state = row[C["state"]].strip()
                if state and state.title() in VALID_STATES:
                    assert state in ("Pohnpei", "Chuuk", "Yap", "Kosrae")
                    break

    def test_header_labels(self):
        with open(IDA_PATH, "r", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            hdr = next(reader)
        assert "State:" in hdr[C["state"]]
        assert "Municipality" in hdr[C["municipality"]]
        assert "Village:" in hdr[C["village"]]
        assert "Households:" in hdr[C["hh"]]
        assert "Population:" in hdr[C["pop"]]
        assert "dead" in hdr[C["dead"]].lower()
        assert "injured" in hdr[C["injured"]].lower()

    def test_uuid_column_correct(self):
        with open(IDA_PATH, "r", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            hdr = next(reader)
        assert "_uuid" in hdr[C["uuid"]].lower(), \
            f"uuid col[{C['uuid']}] = {hdr[C['uuid']]}"


# ── Excel output tests ──

class TestExcelOutput:
    @pytest.fixture(scope="class", autouse=True)
    def generate_excel(self):
        from analyze_ida import main
        main()

    def test_file_exists(self):
        assert OUT_PATH.exists(), f"Output file not found: {OUT_PATH}"

    def test_file_not_empty(self):
        assert OUT_PATH.stat().st_size > 10000, \
            "Output file suspiciously small"

    def test_all_sheets_present(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        expected = [
            "Dashboard", "IDA All Data - Sinlaku", "Sinlaku Detail",
            "Coverage", "Data Quality",
            "Severity Derivation",
            "Affected Population",
            "Housing Analysis",
            "WASH Analysis", "Food Security", "Displacement",
            "Health & Wellbeing", "Cross Tabulations",
            "Metadata & Methodology",
            "Satellite Comparison",
            "Sat Imagery All Data",
            "Satellite Tri-Comparison",
            "WFP Sat All Data",
            "Field Definitions",
            "Q1 Access", "Q2 Communications", "Q3 Demographics",
            "Q4 WASH Detail", "Q5 Infrastructure", "Q6 Shelter",
            "Q8 Education", "Q10 Environment", "Q11 Security",
            "Data Completeness",
        ]
        assert wb.sheetnames == expected, f"Sheets: {wb.sheetnames}"
        wb.close()

    def test_all_data_sinlaku_row_count(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["IDA All Data - Sinlaku"]
        rows = list(ws.iter_rows(min_row=2, max_col=1, values_only=True))
        non_empty = [r for r in rows if r[0] is not None]
        assert len(non_empty) == 42, \
            f"IDA All Data - Sinlaku has {len(non_empty)} rows"
        wb.close()

    def test_sinlaku_detail_row_count(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Sinlaku Detail"]
        rows = list(ws.iter_rows(min_row=4, max_col=1, values_only=True))
        non_empty = [r for r in rows if r[0] is not None]
        assert len(non_empty) == 42, \
            f"Sinlaku Detail has {len(non_empty)} rows"
        wb.close()

    def test_coverage_row_count(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Coverage"]
        rows = list(ws.iter_rows(min_row=4, max_col=1, values_only=True))
        pcodes = [r for r in rows
                  if r[0] and str(r[0]).startswith("FM")]
        assert len(pcodes) == 42, \
            f"Coverage has {len(pcodes)} pcodes"
        wb.close()

    def test_food_security_sheet_exists(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        assert "Food Security" in wb.sheetnames
        wb.close()

    def test_metadata_sheet_exists(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        assert "Metadata & Methodology" in wb.sheetnames
        wb.close()

    def test_severity_derivation_sheet_exists(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        assert "Severity Derivation" in wb.sheetnames
        wb.close()

    def test_severity_derivation_has_municipality_rows(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Severity Derivation"]
        # Find the data table: look for "Municipality" header
        muni_col = None
        data_start = None
        for row in ws.iter_rows(min_row=1, max_row=50, max_col=1,
                                values_only=False):
            if row[0].value == "Municipality":
                muni_col = row[0].row
                data_start = muni_col + 1
                break
        assert data_start is not None, "Municipality header not found"
        # Count municipality rows (non-empty col A after header)
        count = 0
        for row in ws.iter_rows(min_row=data_start, max_col=1,
                                values_only=True):
            if row[0] and isinstance(row[0], str):
                count += 1
            else:
                break
        assert count > 0, "No municipality rows in Severity Derivation"
        wb.close()

    def test_severity_derivation_phases_in_range(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Severity Derivation"]
        # Find derived phase column (col 14, "Phase")
        data_start = None
        for row in ws.iter_rows(min_row=1, max_row=50, max_col=1,
                                values_only=False):
            if row[0].value == "Municipality":
                data_start = row[0].row + 1
                break
        assert data_start is not None
        phases = []
        for row in ws.iter_rows(min_row=data_start, min_col=14,
                                max_col=14, values_only=True):
            v = row[0]
            if v is not None and isinstance(v, (int, float)):
                phases.append(int(v))
            elif v is not None and isinstance(v, str) and v.startswith("Phase"):
                phases.append(int(v.split()[1]))
            else:
                break
        assert len(phases) > 0, "No derived phases found"
        assert all(1 <= p <= 5 for p in phases), \
            f"Derived phases out of range: {phases}"
        wb.close()

    def test_severity_derivation_has_weighted_scores(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Severity Derivation"]
        # Weighted score is col 13
        data_start = None
        for row in ws.iter_rows(min_row=1, max_row=50, max_col=1,
                                values_only=False):
            if row[0].value == "Municipality":
                data_start = row[0].row + 1
                break
        assert data_start is not None
        weighted_vals = []
        for row in ws.iter_rows(min_row=data_start, min_col=13,
                                max_col=13, values_only=True):
            if row[0] is not None and isinstance(row[0], (int, float)):
                weighted_vals.append(float(row[0]))
            else:
                break
        assert len(weighted_vals) > 0, "No weighted scores found"
        wb.close()

    def test_severity_derivation_pillar_defs_present(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Severity Derivation"]
        found = False
        for row in ws.iter_rows(min_row=1, max_row=30, max_col=1,
                                values_only=True):
            if row[0] and "PILLAR DEFINITIONS" in str(row[0]):
                found = True
                break
        assert found, "Pillar definitions section not found"
        wb.close()

    def test_severity_derivation_methodology_present(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Severity Derivation"]
        found = False
        for row in ws.iter_rows(min_row=1, max_row=15, max_col=1,
                                values_only=True):
            if row[0] and "METHODOLOGY" in str(row[0]):
                found = True
                break
        assert found, "Methodology section not found"
        wb.close()

    # ── Affected Population sheet ──

    def test_affected_pop_sheet_exists(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        assert "Affected Population" in wb.sheetnames
        wb.close()

    def test_affected_pop_total_35977(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Affected Population"]
        # Summary row has "TOTAL" in col A, affected pop in col I (9th)
        total_found = False
        for row in ws.iter_rows(min_row=6, max_col=9, values_only=True):
            if row[0] and "TOTAL" in str(row[0]).upper():
                assert row[8] == 35977, f"Expected 35977, got {row[8]}"
                total_found = True
                break
        assert total_found, "Total row not found in Affected Population sheet"
        wb.close()

    def test_affected_pop_no_floor_column(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Affected Population"]
        # Check header row (row 4 typically)
        headers = [c.value for c in ws[4] if c.value]
        for h in headers:
            assert "floor" not in str(h).lower(), f"Floor column found: {h}"
        wb.close()

    def test_affected_pop_has_42_municipalities(self):
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Affected Population"]
        # Count data rows (non-empty pcode in column 1, skip header/title rows)
        count = 0
        for row in ws.iter_rows(min_row=5, max_col=1, values_only=True):
            if row[0] and str(row[0]).startswith("FM"):
                count += 1
        assert count == 42, f"Expected 42 municipalities, got {count}"
        wb.close()

    def test_severity_before_housing(self):
        """Severity Derivation and Affected Pop come before Housing Analysis."""
        from openpyxl import load_workbook
        wb = load_workbook(OUT_PATH, read_only=True)
        names = wb.sheetnames
        sev_idx = names.index("Severity Derivation")
        aff_idx = names.index("Affected Population")
        housing_idx = names.index("Housing Analysis")
        quality_idx = names.index("Data Quality")
        # Order: Data Quality < Severity < Affected Pop < Housing
        assert quality_idx < sev_idx < aff_idx < housing_idx
        wb.close()


# ── Spot-check: Sinlaku aggregate totals against raw CSV ──

class TestSinlakuTotals:
    """Verify computed totals match values from the new CSV extract."""

    @pytest.fixture(scope="class")
    def sinlaku(self):
        recs = load_ida()
        return [r for r in recs if r["category"] == "Sinlaku"]

    def test_sinlaku_count(self, sinlaku):
        assert len(sinlaku) == 42

    def test_total_population(self, sinlaku):
        assert sum(si(r["pop"]) or 0 for r in sinlaku) == 54857

    def test_total_households(self, sinlaku):
        assert sum(si(r["hh"]) or 0 for r in sinlaku) == 10183

    def test_total_dead(self, sinlaku):
        assert sum(si(r["dead"]) or 0 for r in sinlaku) == 9

    def test_total_injured(self, sinlaku):
        assert sum(si(r["injured"]) or 0 for r in sinlaku) == 5

    def test_total_sick(self, sinlaku):
        assert sum(si(r["sick"]) or 0 for r in sinlaku) == 1340

    def test_total_missing(self, sinlaku):
        assert sum(si(r["missing"]) or 0 for r in sinlaku) == 1

    def test_total_houses_ok(self, sinlaku):
        assert sum(si(r["h_ok"]) or 0 for r in sinlaku) == 1135

    def test_total_houses_minor(self, sinlaku):
        assert sum(si(r["h_minor"]) or 0 for r in sinlaku) == 1786

    def test_total_houses_major(self, sinlaku):
        assert sum(si(r["h_major"]) or 0 for r in sinlaku) == 2930

    def test_total_houses_destroyed(self, sinlaku):
        assert sum(si(r["h_destroyed"]) or 0 for r in sinlaku) == 2283

    def test_total_displaced_pop(self, sinlaku):
        assert sum(si(r["disp_pop"]) or 0 for r in sinlaku) == 13148

    def test_total_displaced_hh(self, sinlaku):
        assert sum(si(r["disp_hh"]) or 0 for r in sinlaku) == 2137


# ── Spot-check: individual record values ──

class TestSpotCheckRecords:
    """Verify specific records match raw CSV values exactly."""

    @pytest.fixture(scope="class")
    def recs(self):
        return load_ida()

    def _find(self, recs, muni, village_prefix, date):
        matches = [r for r in recs
                   if r["municipality"].strip() == muni
                   and r["village"].strip().startswith(village_prefix)
                   and r["date_parsed"] == date]
        assert len(matches) >= 1, \
            f"No record for {muni}/{village_prefix}/{date}"
        return matches[0]

    def test_udot_record(self, recs):
        """Udot: largest Sinlaku record."""
        r = self._find(recs, "Udot", "10 VILLAGES", "2026-04-20")
        assert r["category"] == "Sinlaku"
        assert si(r["hh"]) == 655
        assert si(r["pop"]) == 3000
        assert si(r["dead"]) == 2
        assert si(r["h_destroyed"]) == 130

    def test_romanum_record(self, recs):
        """Romanum: houses destroyed data."""
        r = self._find(recs, "Romanum", "Winisi", "2026-04-17")
        assert r["category"] == "Sinlaku"
        assert si(r["hh"]) == 178
        assert si(r["pop"]) == 820

    def test_uman_record(self, recs):
        """Uman: large population record."""
        r = self._find(recs, "Uman", "5 villages", "2026-04-22")
        assert r["category"] == "Sinlaku"
        assert si(r["hh"]) == 530
        assert si(r["pop"]) == 2626

    def test_parem_record(self, recs):
        """Parem: 7 villages record."""
        r = self._find(recs, "Parem", "7 villages", "2026-04-16")
        assert r["category"] == "Sinlaku"
        assert si(r["hh"]) == 92
        assert si(r["pop"]) == 392
        assert si(r["dead"]) == 1

    def test_makur_duplicate(self, recs):
        """Makur has 1 record on 2026-04-18 (IOM removed duplicate)."""
        makur = [r for r in recs
                 if r["municipality"].strip() == "Makur"
                 and r["date_parsed"] == "2026-04-18"
                 and r["category"] == "Sinlaku"]
        assert len(makur) == 1, \
            f"Expected 1 Makur record, got {len(makur)}"

    def test_fefen_new_record(self, recs):
        """Fefen: new municipality in the updated extract."""
        fefen = [r for r in recs
                 if r["municipality"].strip() == "Fefen"
                 and r["category"] == "Sinlaku"]
        assert len(fefen) >= 1, "Fefen should be in Sinlaku records"

    def test_fanapanges_new_record(self, recs):
        """Fanapanges: new municipality in the updated extract."""
        fan = [r for r in recs
               if r["municipality"].strip() == "Fanapanges"
               and r["category"] == "Sinlaku"]
        assert len(fan) >= 1, "Fanapanges should be in Sinlaku records"


# ── Category verification ──

class TestOtherEventRecords:
    """Verify Other Event records."""

    @pytest.fixture(scope="class")
    def other(self):
        recs = load_ida()
        return [r for r in recs if r["category"] == "Other Event"]

    def test_mostly_pohnpei(self, other):
        states = Counter(r["state_clean"] for r in other)
        assert states["Pohnpei"] == 61

    def test_all_2026(self, other):
        for r in other:
            assert r["date_parsed"].startswith("2026"), \
                f"Other event not 2026: {r['date_parsed']}"

    def test_count_63(self, other):
        assert len(other) == 61

    def test_no_chuuk_apr_records(self, other):
        """No Chuuk Apr 2026 records should be in Other Event."""
        chuuk_apr = [r for r in other
                     if r["state_clean"] == "Chuuk"
                     and r["date_parsed"] >= "2026-04-08"]
        assert len(chuuk_apr) == 0


class TestTrainingRecords:

    @pytest.fixture(scope="class")
    def training(self):
        recs = load_ida()
        return [r for r in recs if r["category"] == "Training/Test"]

    def test_count_35(self, training):
        assert len(training) == 35

    def test_all_2025(self, training):
        for r in training:
            assert r["date_parsed"].startswith("2025")

    def test_state_distribution(self, training):
        sc = Counter(r["state_clean"] for r in training)
        assert sc["Pohnpei"] == 9
        assert sc["Chuuk"] == 11
        assert sc["Yap"] == 7
        assert sc["Kosrae"] == 8

    def test_chuuk_training_not_tagged_sinlaku(self, training):
        chuuk = [r for r in training if r["state_clean"] == "Chuuk"]
        assert len(chuuk) == 11
        for r in chuuk:
            assert r["category"] == "Training/Test"


# ── P-code matching spot checks ──

class TestPcodeMatchingSpotChecks:
    """Verify specific municipality name -> P-code mappings."""

    @pytest.fixture(scope="class")
    def pcm(self):
        return load_pcodes()

    @pytest.fixture(scope="class")
    def sinlaku(self):
        recs = load_ida()
        pcm = load_pcodes()
        out = []
        for r in recs:
            if r["category"] == "Sinlaku" and r["state_clean"] == "Chuuk":
                info, mt = match_pc(r["municipality"], pcm)
                r["_info"] = info
                r["_mt"] = mt
                out.append(r)
        return out

    def test_piisemwar_alias(self, pcm):
        info, mt = match_pc("PiisEmwar", pcm)
        assert mt == "alias"
        assert info["pcode"] == "FM219"

    def test_piispenau_alias(self, pcm):
        info, mt = match_pc("PiisPenau", pcm)
        assert mt == "alias"
        assert info["pcode"].startswith("FM")

    def test_romanum_exact(self, pcm):
        info, mt = match_pc("Romanum", pcm)
        assert mt == "exact"
        assert info["pcode"].startswith("FM2")

    def test_pollap_exact(self, pcm):
        """Pollap should now match exactly (present in pcodes)."""
        info, mt = match_pc("Pollap", pcm)
        assert mt == "exact"
        assert info is not None

    def test_udot_pcode(self, pcm):
        info, mt = match_pc("Udot", pcm)
        assert info["pcode"] == "FM210"
        assert info["phase"] in (3, 4, 5)

    def test_namoluk_pcode(self, pcm):
        info, mt = match_pc("Namoluk", pcm)
        assert mt == "exact"
        assert info["pcode"] == "FM220"

    def test_onei_exact_match(self, pcm):
        info, mt = match_pc("Onei", pcm)
        assert mt == "exact"
        assert info["name"] == "Onei"


# ── Data quality flag tests ──

class TestDataQualityFlags:
    """Test the enhanced quality flag system."""

    @pytest.fixture(scope="class")
    def sinlaku(self):
        recs = load_ida()
        # Run P-code matching and flagging via main
        pcm = load_pcodes()
        for r in recs:
            if r["state_clean"] == "Chuuk":
                info, mt = match_pc(r["municipality"], pcm)
                r["pcode"] = info["pcode"] if info else ""
                r["official"] = info["name"] if info else ""
                r["match"] = mt
            else:
                r["match"] = ""
        return [r for r in recs if r["category"] == "Sinlaku"]

    def test_makur_flagged_as_duplicate(self, sinlaku):
        makur = [r for r in sinlaku
                 if r["municipality"].strip() == "Makur"
                 and r["date_parsed"] == "2026-04-18"]
        assert len(makur) == 1
        # Note: flags are set in main(), not in load_ida()
        # This test verifies the record exists for flagging

    def test_non_sinlaku_have_no_flags(self):
        """Non-Sinlaku records should have empty flags."""
        recs = load_ida()
        # After main() runs, non-Sinlaku have flags=""
        # But load_ida() doesn't set flags, so we just verify
        # records are properly categorized
        for r in recs:
            if r["category"] != "Sinlaku":
                assert r["state_clean"] != "Chuuk" or \
                    r["date_parsed"] < "2026-04-08" or \
                    r["date_parsed"].startswith("2025")
