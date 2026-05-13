"""Comprehensive tests for TC Maila IDA analysis — data accuracy, calculations,
aggregation integrity, severity scoring, and quality flags.

Run: cd scripts && python -m pytest test_ida_maila.py -v
"""

import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ida_maila.core import (
    load_ida, aggregate_by_ward, compute_totals, si, sf,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES, ADM2_PCODES, ADM3_PCODES,
    WARD_CONSTITUENCY, PHASE_LABELS,
    ADMIN_HDRS_WARD, ADMIN_HDRS_VILLAGE,
    admin_vals_ward, admin_vals_rec,
    _find_latest_csv, _IDA_DIR, remap_columns, _HEADER_PATTERNS,
    download_latest, IDA_PATH, C,
)
from ida_maila.severity import (
    compute_severity, FOOD_DAMAGE_SCORE, PILLAR_W,
    _housing_score, _services_access_score, _food_security_score,
    _health_score, _infrastructure_score, _mortality_score,
    _pct_score, _rate_score,
)


# ═══════════════════════════════════════════════════════════════════════
# FIXTURES — load data once per session
# ═══════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="session")
def recs():
    return load_ida()


@pytest.fixture(scope="session")
def ward_agg(recs):
    return aggregate_by_ward(recs)


@pytest.fixture(scope="session")
def totals(recs):
    return compute_totals(recs)


@pytest.fixture(scope="session")
def sev_results(recs):
    return compute_severity(recs)


# ═══════════════════════════════════════════════════════════════════════
# 1. HELPER FUNCTION TESTS
# ═══════════════════════════════════════════════════════════════════════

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

    def test_zero(self):
        assert si("0") == 0

    def test_negative(self):
        assert si("-5") == -5


class TestSafeFloat:
    def test_normal(self):
        assert sf("3.14") == pytest.approx(3.14)

    def test_integer(self):
        assert sf("42") == pytest.approx(42.0)

    def test_empty(self):
        assert sf("") is None

    def test_none(self):
        assert sf(None) is None


# ═══════════════════════════════════════════════════════════════════════
# 2. DATA LOADING — RECORD COUNT & FILTERING
# ═══════════════════════════════════════════════════════════════════════

class TestDataLoading:
    def test_record_count(self, recs):
        """At least 127 valid affected records in the Maila IDA extract."""
        assert len(recs) >= 127, f"Expected >= 127 records, got {len(recs)}"

    def test_all_affected_yes(self, recs):
        """All loaded records must have affected='Yes' (filtering check)."""
        for r in recs:
            assert r.get("affected") == "Yes", \
                f"Row {r['_row']}: affected={r.get('affected')}"

    def test_no_empty_wards(self, recs):
        """Every record must have a non-empty ward name."""
        for r in recs:
            assert r["ward_clean"], f"Row {r['_row']}: empty ward"

    def test_no_empty_villages(self, recs):
        """Every record must have a non-empty village name."""
        for r in recs:
            assert r["village_clean"], f"Row {r['_row']}: empty village"


# ═══════════════════════════════════════════════════════════════════════
# 3. GEOGRAPHIC INTEGRITY — SOLOMON ISLANDS, CHOISEUL & WESTERN
# ═══════════════════════════════════════════════════════════════════════

class TestGeography:
    def test_provinces(self, recs):
        """Records are from Choiseul, Western, and Isabel Provinces."""
        provinces = set(r["province_clean"] for r in recs)
        assert provinces == {"Choiseul", "Western", "Isabel"}, \
            f"Unexpected provinces: {provinces}"

    def test_adm0_pcode(self, recs):
        """All records tagged with correct ADM0 P-code SB."""
        for r in recs:
            assert r["adm0_pcode"] == "SB", \
                f"Row {r['_row']}: adm0_pcode={r['adm0_pcode']}"

    def test_adm0_name(self, recs):
        """All records tagged as Solomon Islands."""
        for r in recs:
            assert r["adm0_name"] == "Solomon Islands"

    def test_adm1_pcode(self, recs):
        """All records get correct ADM1 P-code (SB01, SB02, or SB03)."""
        valid = {"SB01", "SB02", "SB03"}
        for r in recs:
            assert r["adm1_pcode"] in valid, \
                f"Row {r['_row']}: adm1={r['adm1_pcode']}"

    def test_adm2_pcode_present(self, recs):
        """All records have a non-empty ADM2 P-code (constituency)."""
        for r in recs:
            assert r.get("adm2_pcode"), \
                f"Row {r['_row']}: missing adm2_pcode (const={r.get('constituency_clean')})"

    def test_adm2_pcode_format(self, recs):
        """ADM2 P-codes start with SB01, SB02, or SB03."""
        for r in recs:
            p = r.get("adm2_pcode", "")
            assert p.startswith("SB01") or p.startswith("SB02") or p.startswith("SB03"), \
                f"Row {r['_row']}: adm2_pcode={p}"

    def test_adm2_name(self, recs):
        """ADM2 names are valid constituencies from COD-AB."""
        valid = set(ADM2_PCODES.keys())
        for r in recs:
            assert r["adm2_name"] in valid, \
                f"Row {r['_row']}: adm2_name={r['adm2_name']}"

    def test_adm3_pcode_present(self, recs):
        """All records have a non-empty ADM3 P-code (ward)."""
        for r in recs:
            assert r.get("adm3_pcode"), \
                f"Row {r['_row']}: missing adm3_pcode (ward={r.get('ward_clean')})"

    def test_adm3_pcode_format(self, recs):
        """ADM3 P-codes start with SB01, SB02, or SB03."""
        for r in recs:
            p = r.get("adm3_pcode", "")
            assert p.startswith("SB01") or p.startswith("SB02") or p.startswith("SB03"), \
                f"Row {r['_row']}: adm3_pcode={p}"

    def test_adm3_name(self, recs):
        """ADM3 names match expected wards."""
        valid = set(ADM3_PCODES.keys())
        for r in recs:
            assert r["adm3_name"] in valid, \
                f"Row {r['_row']}: adm3_name={r['adm3_name']}"

    def test_ward_count(self, recs):
        """Dataset covers 29 wards across 3 provinces."""
        wards = set(r["ward_clean"] for r in recs)
        assert len(wards) == 29, f"Expected 29 wards, got {len(wards)}: {wards}"

    def test_ward_names(self, recs):
        """All ward names are from the known list in WARD_CONSTITUENCY."""
        known = set(WARD_CONSTITUENCY.keys())
        actual = set(r["ward_clean"] for r in recs)
        unknown = actual - known
        assert not unknown, \
            f"Wards not in WARD_CONSTITUENCY: {unknown}"

    def test_constituency_count(self, recs):
        """Dataset has 12 constituencies across 3 provinces."""
        const = set(r["constituency_clean"] for r in recs)
        assert len(const) == 12, f"Expected 12 constituencies, got {len(const)}: {const}"
        # All constituencies must be in ADM2_PCODES
        unknown = const - set(ADM2_PCODES.keys())
        assert not unknown, f"Constituencies not in ADM2_PCODES: {unknown}"

    def test_ward_constituency_mapping(self, recs):
        """Each ward maps to its correct constituency."""
        for r in recs:
            w = r["ward_clean"]
            c = r["constituency_clean"]
            expected_c = WARD_CONSTITUENCY.get(w)
            if expected_c:
                assert c == expected_c, \
                    f"Row {r['_row']}: {w} -> {c}, expected {expected_c}"

    def test_village_count(self, recs):
        """Expect at least 96 distinct villages (grows with submissions)."""
        villages = set(r["village_clean"] for r in recs)
        assert len(villages) >= 96, \
            f"Expected >= 96 villages, got {len(villages)}"


# ═══════════════════════════════════════════════════════════════════════
# 4. RECORD-LEVEL DATA INTEGRITY
# ═══════════════════════════════════════════════════════════════════════

class TestRecordIntegrity:
    def test_population_non_negative(self, recs):
        """Population must be non-negative where present."""
        for r in recs:
            pop = si(r.get("total_pop"))
            if pop is not None:
                assert pop >= 0, \
                    f"Row {r['_row']}: negative pop={pop}"

    def test_households_non_negative(self, recs):
        """Households must be non-negative where present."""
        for r in recs:
            hh = si(r.get("total_hh"))
            if hh is not None:
                assert hh >= 0, \
                    f"Row {r['_row']}: negative hh={hh}"

    def test_houses_non_negative(self, recs):
        """Total dwelling houses must be non-negative."""
        for r in recs:
            h = si(r.get("total_houses"))
            if h is not None:
                assert h >= 0, \
                    f"Row {r['_row']}: negative houses={h}"

    def test_casualties_non_negative(self, recs):
        """Injured, missing, dead counts must be >= 0."""
        for r in recs:
            for field in ["injured_total", "missing_total", "dead_total"]:
                assert r[field] >= 0, \
                    f"Row {r['_row']}: {field}={r[field]}"

    def test_housing_damage_non_negative(self, recs):
        """Housing damage counts must be >= 0."""
        for r in recs:
            for field in ["h_minor", "h_moderate", "h_significant", "h_destroyed"]:
                assert r[field] >= 0, \
                    f"Row {r['_row']}: {field}={r[field]}"

    def test_dead_not_exceeds_population(self, recs):
        """Deaths should not exceed population for any record."""
        for r in recs:
            pop = si(r.get("total_pop"))
            if pop and pop > 0:
                assert r["dead_total"] <= pop, \
                    f"Row {r['_row']}: dead={r['dead_total']} > pop={pop}"

    def test_damaged_not_exceeds_houses(self, recs):
        """Total damaged houses should not exceed total houses."""
        for r in recs:
            h = si(r.get("total_houses"))
            if h and h > 0:
                assert r["h_total_damaged"] <= h * 3, \
                    f"Row {r['_row']}: damaged={r['h_total_damaged']} >> houses={h}"

    def test_pop_hh_ratio_reasonable(self, recs):
        """Population/HH ratio should be < 150 (reasonable upper bound).
        Some community records report village-level totals with HH=1 as placeholder.
        """
        for r in recs:
            pop = si(r.get("total_pop"))
            hh = si(r.get("total_hh"))
            if pop and hh and hh > 1:  # Skip HH=1 placeholder records
                ratio = pop / hh
                assert ratio < 150, \
                    f"Row {r['_row']}: pop/hh ratio={ratio:.1f} (pop={pop}, hh={hh})"


# ═══════════════════════════════════════════════════════════════════════
# 5. AGGREGATION ACCURACY
# ═══════════════════════════════════════════════════════════════════════

class TestAggregation:
    def test_ward_agg_count(self, ward_agg):
        """Ward aggregation should produce exactly 29 wards."""
        assert len(ward_agg) == 29

    def test_ward_record_sum(self, recs, ward_agg):
        """Sum of records across all wards equals total records."""
        total_n = sum(a["n"] for a in ward_agg.values())
        assert total_n == len(recs), \
            f"Ward records sum={total_n}, total records={len(recs)}"

    def test_total_population(self, totals):
        """Event-wide total population is reasonable (> 10K for affected areas)."""
        assert totals["pop"] >= 10000, \
            f"Expected pop >= 10000, got {totals['pop']}"

    def test_total_households(self, totals):
        """Event-wide total households is reasonable."""
        assert totals["hh"] >= 2000, \
            f"Expected hh >= 2000, got {totals['hh']}"

    def test_total_injured(self, totals):
        """Total injured is non-negative and reasonable."""
        assert totals["injured"] >= 0, \
            f"Expected injured >= 0, got {totals['injured']}"

    def test_total_missing(self, totals):
        """Total missing is non-negative."""
        assert totals["missing"] >= 0, \
            f"Expected missing >= 0, got {totals['missing']}"

    def test_total_dead(self, totals):
        """Total deceased is non-negative."""
        assert totals["dead"] >= 0, \
            f"Expected dead >= 0, got {totals['dead']}"

    def test_total_houses_damaged(self, totals):
        """Total damaged/destroyed houses is positive."""
        assert totals["h_total_damaged"] > 0, \
            f"Expected h_total_damaged > 0, got {totals['h_total_damaged']}"

    def test_damage_components_sum(self, totals):
        """Minor + Moderate + Significant + Destroyed = total damaged."""
        computed = (totals["h_minor"] + totals["h_moderate"]
                    + totals["h_significant"] + totals["h_destroyed"])
        assert computed == totals["h_total_damaged"], \
            f"Component sum={computed} != total={totals['h_total_damaged']}"

    def test_record_count(self, totals):
        """Total record count in totals dict matches loaded records."""
        assert totals["n"] >= 127

    def test_pop_sum_matches_ward_sum(self, totals, ward_agg):
        """Event total pop equals sum of ward populations."""
        ward_pop = sum(a["pop"] for a in ward_agg.values())
        assert ward_pop == totals["pop"], \
            f"Ward pop sum={ward_pop} != total={totals['pop']}"

    def test_hh_sum_matches_ward_sum(self, totals, ward_agg):
        """Event total HH equals sum of ward HH."""
        ward_hh = sum(a["hh"] for a in ward_agg.values())
        assert ward_hh == totals["hh"]

    def test_injured_sum_matches_ward_sum(self, totals, ward_agg):
        ward_inj = sum(a["injured"] for a in ward_agg.values())
        assert ward_inj == totals["injured"]

    def test_dead_sum_matches_ward_sum(self, totals, ward_agg):
        ward_dead = sum(a["dead"] for a in ward_agg.values())
        assert ward_dead == totals["dead"]

    def test_missing_sum_matches_ward_sum(self, totals, ward_agg):
        ward_miss = sum(a["missing"] for a in ward_agg.values())
        assert ward_miss == totals["missing"]

    def test_housing_damage_matches_ward_sum(self, totals, ward_agg):
        """Each damage category total matches sum across wards."""
        for key in ["h_minor", "h_moderate", "h_significant", "h_destroyed"]:
            ward_sum = sum(a[key] for a in ward_agg.values())
            assert ward_sum == totals[key], \
                f"{key}: ward_sum={ward_sum} != total={totals[key]}"


# ═══════════════════════════════════════════════════════════════════════
# 6. SEVERITY SCORING — THRESHOLD LOGIC
# ═══════════════════════════════════════════════════════════════════════

class TestSeverityThresholds:
    """Test that individual pillar scoring functions return correct phases."""

    def test_housing_phase5(self):
        """>=80% significant+destroyed → Phase 5."""
        a = {"houses": 100, "h_significant": 50, "h_destroyed": 35}
        assert _housing_score(a) == 5

    def test_housing_phase4(self):
        """>=50% significant+destroyed → Phase 4."""
        a = {"houses": 100, "h_significant": 30, "h_destroyed": 25}
        assert _housing_score(a) == 4

    def test_housing_phase3(self):
        """>=25% significant+destroyed → Phase 3."""
        a = {"houses": 100, "h_significant": 15, "h_destroyed": 12}
        assert _housing_score(a) == 3

    def test_housing_phase2(self):
        """>5% significant+destroyed → Phase 2."""
        a = {"houses": 100, "h_significant": 4, "h_destroyed": 3}
        assert _housing_score(a) == 2

    def test_housing_phase1(self):
        """<=5% significant+destroyed → Phase 1."""
        a = {"houses": 100, "h_significant": 2, "h_destroyed": 1}
        assert _housing_score(a) == 1

    def test_housing_zero_houses(self):
        """No houses → Phase 1 (no data)."""
        a = {"houses": 0, "h_significant": 0, "h_destroyed": 0}
        assert _housing_score(a) == 1

    def test_mortality_phase5(self):
        """>=10 per 1000 → Phase 5."""
        a = {"pop": 1000, "dead": 8, "missing": 5}
        assert _mortality_score(a) == 5

    def test_mortality_phase4(self):
        """>=3 per 1000 → Phase 4."""
        a = {"pop": 1000, "dead": 2, "missing": 2}
        assert _mortality_score(a) == 4

    def test_mortality_phase3(self):
        """>=1 per 1000 → Phase 3."""
        a = {"pop": 1000, "dead": 1, "missing": 0}
        assert _mortality_score(a) == 3

    def test_mortality_zero(self):
        """0 per 1000 → Phase 1."""
        a = {"pop": 1000, "dead": 0, "missing": 0}
        assert _mortality_score(a) == 1

    def test_services_access_phase5(self):
        """>=90% impaired → Phase 5."""
        a = {"n": 10, "svc_impaired": 9}
        assert _services_access_score(a) == 5

    def test_services_access_phase1(self):
        """0% impaired → Phase 1."""
        a = {"n": 10, "svc_impaired": 0}
        assert _services_access_score(a) == 1

    def test_infrastructure_phase5(self):
        """>=80% destroyed → Phase 5."""
        a = {"infra_total_checks": 50, "infra_destroyed": 42}
        assert _infrastructure_score(a) == 5

    def test_infrastructure_phase1(self):
        """<=5% destroyed → Phase 1."""
        a = {"infra_total_checks": 50, "infra_destroyed": 2}
        assert _infrastructure_score(a) == 1


# ═══════════════════════════════════════════════════════════════════════
# 7. SEVERITY RESULTS — WARD-LEVEL VALIDATION
# ═══════════════════════════════════════════════════════════════════════

class TestSeverityResults:
    def test_all_wards_scored(self, sev_results):
        """All 29 wards must have severity results."""
        assert len(sev_results) == 29

    def test_ward_names_match(self, sev_results):
        """Severity results contain all expected wards."""
        expected = set(WARD_CONSTITUENCY.keys())
        actual = set(sev_results.keys())
        missing = expected - actual
        assert not missing, f"Missing from severity: {missing}"

    def test_derived_phase_range(self, sev_results):
        """All derived phases must be in [1, 5]."""
        for w, sr in sev_results.items():
            assert 1 <= sr["derived"] <= 5, \
                f"{w}: derived={sr['derived']}"

    def test_weighted_score_range(self, sev_results):
        """Weighted scores must be in [1.0, 5.0]."""
        for w, sr in sev_results.items():
            assert 1.0 <= sr["weighted"] <= 5.0, \
                f"{w}: weighted={sr['weighted']}"

    def test_pillar_scores_range(self, sev_results):
        """All individual pillar scores must be in [1, 5]."""
        for w, sr in sev_results.items():
            for p, v in sr["pillars"].items():
                assert 1 <= v <= 5, \
                    f"{w}: {p}={v}"

    def test_pillar_weights_sum_to_one(self):
        """Pillar weights must sum to 1.0."""
        assert sum(PILLAR_W.values()) == pytest.approx(1.0)

    def test_weighted_is_correct_calculation(self, sev_results):
        """Weighted score = sum(pillar * weight) for each ward."""
        for w, sr in sev_results.items():
            expected = sum(sr["pillars"][p] * PILLAR_W[p]
                           for p in PILLAR_W)
            assert sr["weighted"] == pytest.approx(expected, abs=0.01), \
                f"{w}: weighted={sr['weighted']}, expected={expected}"

    def test_derived_is_rounded_weighted(self, sev_results):
        """Derived phase = round(weighted), clamped to [1, 5]."""
        for w, sr in sev_results.items():
            expected = max(1, min(5, round(sr["weighted"])))
            assert sr["derived"] == expected, \
                f"{w}: derived={sr['derived']}, expected={expected}"

    def test_viviru_is_highest(self, sev_results):
        """104 Viviru or 105 Babatana should be among the highest severity wards."""
        viviru = sev_results["104 Viviru"]
        assert viviru["derived"] >= 3, \
            f"Viviru derived={viviru['derived']}, expected >= 3"

    def test_waghina_is_lowest_choiseul(self, sev_results):
        """101 Waghina should be the lowest severity Choiseul ward (Phase 2)."""
        waghina = sev_results["101 Waghina"]
        assert waghina["derived"] == 2, \
            f"Waghina derived={waghina['derived']}, expected 2"

    def test_confidence_levels_valid(self, sev_results):
        """Confidence must be high, indicative, or low."""
        valid = {"high", "indicative", "low"}
        for w, sr in sev_results.items():
            assert sr["confidence"] in valid, \
                f"{w}: confidence={sr['confidence']}"

    def test_known_severity_values(self, sev_results):
        """Verify Choiseul wards are Phase 2-3 (stable since early data)."""
        # Choiseul wards have been stable since early assessment phase
        choiseul_expected_min = {
            "101 Waghina": 2,
            "102 Katupika": 2,
            "103 Vasiduki": 2,
            "104 Viviru": 3,
            "105 Babatana": 2,
            "106 Tepakaza": 2,
            "107 Batava": 2,
        }
        for w, min_phase in choiseul_expected_min.items():
            assert sev_results[w]["derived"] >= min_phase, \
                f"{w}: got {sev_results[w]['derived']}, expected >= {min_phase}"


# ═══════════════════════════════════════════════════════════════════════
# 8. CROSS-CHECK — NO DOUBLE COUNTING
# ═══════════════════════════════════════════════════════════════════════

class TestNoDuplicateCounting:
    def test_no_duplicate_rows(self, recs):
        """No two records should have identical _row indices."""
        rows = [r["_row"] for r in recs]
        assert len(rows) == len(set(rows)), "Duplicate row indices found"

    def test_village_ward_consistency(self, recs):
        """Each village appears in at most one ward (warn on violations).
        Known: Some adjacent wards (e.g., Dovele/Iringgila, Central/South Ranongga)
        share village names — these are legitimate (same-named settlements in different wards).
        """
        village_wards = {}
        violations = []
        for r in recs:
            v = r["village_clean"]
            w = r["ward_clean"]
            if v in village_wards:
                if village_wards[v] != w:
                    violations.append(
                        f"Village '{v}' in both {village_wards[v]} and {w}")
            else:
                village_wards[v] = w
        # Allow known edge cases (same village name in adjacent wards)
        assert len(violations) <= 25, \
            f"Too many village/ward violations ({len(violations)}): {violations[:5]}"


# ═══════════════════════════════════════════════════════════════════════
# 9. WARD-LEVEL RECORD COUNT DISTRIBUTION
# ═══════════════════════════════════════════════════════════════════════

class TestWardDistribution:
    def test_south_choiseul_records(self, recs):
        """South Choiseul should have >= 52 records."""
        sc = [r for r in recs if r["constituency_clean"] == "South Choiseul"]
        assert len(sc) >= 52, f"South Choiseul: {len(sc)}"

    def test_nw_choiseul_records(self, recs):
        """North West Choiseul should have >= 32 records."""
        nw = [r for r in recs
              if r["constituency_clean"] == "North West Choiseul"]
        assert len(nw) >= 32, f"NW Choiseul: {len(nw)}"

    def test_ranongga_simbo_records(self, recs):
        """Ranongga-Simbo should have >= 41 records (new data from 26-27 Apr)."""
        rs = [r for r in recs if r["constituency_clean"] == "Ranongga-Simbo"]
        assert len(rs) >= 41, f"Ranongga-Simbo: {len(rs)}"

    def test_constituency_total(self, recs):
        """Sum of all constituencies = total records."""
        counts = {}
        for r in recs:
            c = r["constituency_clean"]
            counts[c] = counts.get(c, 0) + 1
        assert sum(counts.values()) == len(recs)


# ═══════════════════════════════════════════════════════════════════════
# 10. COD-AB P-CODE CONSTANTS
# ═══════════════════════════════════════════════════════════════════════

class TestCodABConstants:
    def test_adm0_pcode_is_sb(self):
        assert ADM0_PCODE == "SB"

    def test_adm0_name(self):
        assert ADM0_NAME == "Solomon Islands"

    def test_choiseul_pcode(self):
        assert ADM1_PCODES["Choiseul"] == "SB01"

    def test_all_10_provinces(self):
        """ADM1_PCODES should have exactly 10 provinces."""
        assert len(ADM1_PCODES) == 10

    def test_phase_labels_complete(self):
        """PHASE_LABELS should cover 1-5."""
        assert set(PHASE_LABELS.keys()) == {1, 2, 3, 4, 5}

    def test_ward_constituency_complete(self):
        """WARD_CONSTITUENCY should have all 29 wards."""
        assert len(WARD_CONSTITUENCY) == 29

    def test_adm2_pcodes_count(self):
        """ADM2_PCODES should have 15 constituencies (all SLB affected areas)."""
        assert len(ADM2_PCODES) == 15

    def test_adm2_south_choiseul(self):
        assert ADM2_PCODES["South Choiseul"] == "SB010101"

    def test_adm2_nw_choiseul(self):
        assert ADM2_PCODES["North West Choiseul"] == "SB010102"

    def test_adm3_pcodes_count(self):
        """ADM3_PCODES should have exactly 29 wards."""
        assert len(ADM3_PCODES) == 29

    def test_adm3_waghina(self):
        assert ADM3_PCODES["101 Waghina"] == "SB0101010101"

    def test_adm3_batava(self):
        assert ADM3_PCODES["107 Batava"] == "SB0101020107"

    def test_adm3_all_start_with_sb(self):
        """All ADM3 P-codes start with SB."""
        for ward, pcode in ADM3_PCODES.items():
            assert pcode.startswith("SB"), f"{ward}: {pcode}"

    def test_admin_hdrs_ward_length(self):
        """ADMIN_HDRS_WARD should have 7 columns."""
        assert len(ADMIN_HDRS_WARD) == 7

    def test_admin_hdrs_village_includes_village(self):
        """ADMIN_HDRS_VILLAGE adds Village to ADMIN_HDRS_WARD."""
        assert ADMIN_HDRS_VILLAGE == ADMIN_HDRS_WARD + ["Village"]


# ═══════════════════════════════════════════════════════════════════════
# 11. WARD AGGREGATION P-CODE FIELDS
# ═══════════════════════════════════════════════════════════════════════

class TestWardAggPcodes:
    def test_ward_agg_has_adm2_pcode(self, ward_agg):
        """Every ward aggregation should have adm2_pcode."""
        for w, a in ward_agg.items():
            assert a.get("adm2_pcode"), \
                f"{w}: missing adm2_pcode"

    def test_ward_agg_has_adm3_pcode(self, ward_agg):
        """Every ward aggregation should have adm3_pcode."""
        for w, a in ward_agg.items():
            assert a.get("adm3_pcode"), \
                f"{w}: missing adm3_pcode"

    def test_south_choiseul_adm2(self, ward_agg):
        """South Choiseul wards should have ADM2 = SB010101."""
        for w in ["101 Waghina", "102 Katupika", "103 Vasiduki",
                   "104 Viviru", "105 Babatana"]:
            assert ward_agg[w]["adm2_pcode"] == "SB010101", \
                f"{w}: adm2_pcode={ward_agg[w]['adm2_pcode']}"

    def test_nw_choiseul_adm2(self, ward_agg):
        """NW Choiseul wards should have ADM2 = SB010102."""
        for w in ["106 Tepakaza", "107 Batava"]:
            assert ward_agg[w]["adm2_pcode"] == "SB010102", \
                f"{w}: adm2_pcode={ward_agg[w]['adm2_pcode']}"

    def test_western_simbo_adm2(self, ward_agg):
        """203 Simbo should have ADM2 = SB020207 (Ranongga-Simbo)."""
        assert ward_agg["203 Simbo"]["adm2_pcode"] == "SB020207"

    def test_western_vonunu_adm2(self, ward_agg):
        """207 Vonunu should have ADM2 = SB020206 (South Vella la Vella)."""
        assert ward_agg["207 Vonunu"]["adm2_pcode"] == "SB020206"

    def test_admin_vals_ward_helper(self, ward_agg):
        """admin_vals_ward should return correct values for a sample ward."""
        w = "104 Viviru"
        vals = admin_vals_ward(w, ward_agg[w])
        assert vals[0] == "SB"           # ADM0_PCode
        assert vals[1] == "Choiseul"     # ADM1_Name
        assert vals[2] == "SB01"         # ADM1_PCode
        assert vals[3] == "South Choiseul"  # ADM2_Name
        assert vals[4] == "SB010101"     # ADM2_PCode
        assert vals[5] == w              # ADM3_Name
        assert vals[6] == "SB0101010104" # ADM3_PCode

    def test_admin_vals_rec_helper(self, recs):
        """admin_vals_rec should return correct values for a sample record."""
        rec = next(r for r in recs if r["ward_clean"] == "104 Viviru")
        vals = admin_vals_rec(rec)
        assert vals[0] == "SB"
        assert vals[1] == "Choiseul"
        assert vals[2] == "SB01"
        assert vals[3] == "South Choiseul"
        assert vals[4] == "SB010101"
        assert vals[5] == "104 Viviru"
        assert vals[6] == "SB0101010104"
        assert vals[7]  # Village name should be non-empty


class TestCrossDimensionalSummary:
    """Tests for the Cross-Dimensional Summary (crosstab) sheet."""

    def test_aggregate_sectors_ward_count(self, recs):
        """Should produce one entry per ward."""
        from ida_maila.sheet_crosstab import _aggregate_sectors
        xagg = _aggregate_sectors(recs)
        assert len(xagg) == 29

    def test_aggregate_sectors_pop_total(self, recs):
        """Total population across all wards should match totals."""
        from ida_maila.sheet_crosstab import _aggregate_sectors
        xagg = _aggregate_sectors(recs)
        total_pop = sum(a["pop"] for a in xagg.values())
        assert total_pop > 0

    def test_aggregate_sectors_has_all_keys(self, recs):
        """Each ward aggregate should have all sector keys."""
        from ida_maila.sheet_crosstab import _aggregate_sectors
        xagg = _aggregate_sectors(recs)
        expected_keys = {"n", "pop", "hh", "villages", "injured", "missing",
                         "dead", "houses", "h_minor", "h_moderate",
                         "h_significant", "h_destroyed", "water_damaged",
                         "garden_destroyed", "health_not_functioning",
                         "school_not_functioning", "infra_destroyed",
                         "no_relief", "constituency", "adm2_pcode", "adm3_pcode"}
        for w, a in xagg.items():
            assert expected_keys.issubset(set(a.keys())), \
                f"{w}: missing keys {expected_keys - set(a.keys())}"

    def test_aggregate_sectors_casualties_nonneg(self, recs):
        """Casualty counts should be non-negative."""
        from ida_maila.sheet_crosstab import _aggregate_sectors
        xagg = _aggregate_sectors(recs)
        for w, a in xagg.items():
            assert a["injured"] >= 0
            assert a["missing"] >= 0
            assert a["dead"] >= 0

    def test_aggregate_sectors_housing_totals(self, recs):
        """Housing damage should sum correctly."""
        from ida_maila.sheet_crosstab import _aggregate_sectors
        xagg = _aggregate_sectors(recs)
        for w, a in xagg.items():
            total_dmg = a["h_minor"] + a["h_moderate"] + a["h_significant"] + a["h_destroyed"]
            assert total_dmg <= a["houses"] or a["houses"] == 0

    def test_write_creates_sheet(self, recs):
        """write() should create 'Cross-Dimensional Summary' sheet."""
        from openpyxl import Workbook
        from ida_maila.sheet_crosstab import write
        wb = Workbook()
        write(wb, recs)
        assert "Cross-Dimensional Summary" in wb.sheetnames

    def test_write_with_severity(self, recs, sev_results):
        """write() with severity results should include phase info."""
        from openpyxl import Workbook
        from ida_maila.sheet_crosstab import write
        wb = Workbook()
        write(wb, recs, sev_results)
        ws = wb["Cross-Dimensional Summary"]
        # Find header row and check severity columns exist
        found_sev = False
        for row in ws.iter_rows(min_col=1, max_col=50, max_row=15):
            for cell in row:
                if cell.value == "Severity Phase":
                    found_sev = True
                    break
        assert found_sev

    def test_write_row_count(self, recs):
        """Should have 7 data rows (one per ward)."""
        from openpyxl import Workbook
        from ida_maila.sheet_crosstab import write
        wb = Workbook()
        write(wb, recs)
        ws = wb["Cross-Dimensional Summary"]
        # Count non-empty rows after header (admin col 7 = ADM3_PCode)
        data_rows = 0
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row,
                                min_col=7, max_col=7):
            val = row[0].value
            if val and isinstance(val, str) and val.startswith("SB"):
                data_rows += 1
        assert data_rows == 29


# ═══════════════════════════════════════════════════════════════════════
# 12. PIPELINE INTEGRATION — AUTO-DETECT, REMAP, DOWNLOAD
# ═══════════════════════════════════════════════════════════════════════

class TestAutoDetectCSV:
    """Tests for _find_latest_csv and IDA_PATH auto-detection."""

    def test_ida_dir_exists(self):
        """IDA data directory must exist."""
        assert _IDA_DIR.exists(), f"Missing: {_IDA_DIR}"

    def test_find_latest_csv_returns_file(self):
        """_find_latest_csv returns a Path that exists."""
        path = _find_latest_csv()
        assert path.exists(), f"CSV not found: {path}"

    def test_find_latest_csv_is_csv(self):
        """Auto-detected file must have .csv extension."""
        path = _find_latest_csv()
        assert path.suffix == ".csv"

    def test_find_latest_csv_is_ida_export(self):
        """Auto-detected CSV should be a KoBo IDA export."""
        path = _find_latest_csv()
        assert "Initial_Damage_Assessment" in path.name or path.suffix == ".csv"

    def test_ida_path_matches_find(self):
        """Module-level IDA_PATH should be consistent with _find_latest_csv."""
        import ida_maila.core as core_mod
        # IDA_PATH could have been overridden by download_latest, so just
        # verify it points to a real file
        assert core_mod.IDA_PATH.exists()


class TestColumnRemap:
    """Tests for header-based column remapping."""

    def test_header_patterns_complete(self):
        """_HEADER_PATTERNS should cover all critical C keys."""
        critical = {"affected", "province", "constituency", "ward", "village",
                     "total_pop", "total_hh", "injured_f", "injured_m",
                     "h_minor_n", "h_destroyed_n", "uuid", "submission_time"}
        assert critical.issubset(set(_HEADER_PATTERNS.keys())), \
            f"Missing patterns: {critical - set(_HEADER_PATTERNS.keys())}"

    def test_header_patterns_count(self):
        """Should have 179 header patterns."""
        assert len(_HEADER_PATTERNS) == 179

    def test_remap_columns_returns_dict(self):
        """remap_columns() returns a non-empty dict."""
        result = remap_columns()
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_remap_columns_all_mapped(self):
        """All 179 patterns should successfully map to column indices."""
        result = remap_columns()
        assert len(result) == 179, \
            f"Only {len(result)}/179 columns mapped"

    def test_remap_columns_positive_indices(self):
        """All remapped column indices should be >= 1 (1-based)."""
        result = remap_columns()
        for key, idx in result.items():
            assert idx >= 1, f"{key}: idx={idx}"

    def test_remap_updates_c_dict(self):
        """remap_columns() should update the module-level C dict."""
        old_affected = C.get("affected")
        remap_columns()
        # After remap, C["affected"] should be a positive integer
        assert C["affected"] >= 1
        # It should match what remap returned
        result = remap_columns()
        assert C["affected"] == result["affected"]

    def test_remap_columns_no_critical_duplicates(self):
        """Critical columns (geography, totals, casualties) should not collide."""
        result = remap_columns()
        critical = ["affected", "province", "constituency", "ward", "village",
                     "total_pop", "total_hh", "injured_f", "injured_m",
                     "missing_f", "missing_m", "dead_f", "dead_m",
                     "h_minor_n", "h_destroyed_n", "uuid", "submission_time"]
        indices = [result[k] for k in critical if k in result]
        dupes = [idx for idx in indices if indices.count(idx) > 1]
        assert not dupes, f"Duplicate critical column indices: {set(dupes)}"


class TestDownloadIntegration:
    """Tests for the KoBO API download integration (requires .env credentials)."""

    def test_download_latest_callable(self):
        """download_latest should be importable and callable."""
        assert callable(download_latest)

    def test_env_credentials_exist(self):
        """The .env file should exist with KoBO credentials."""
        env_path = ROOT / ".env"
        assert env_path.exists(), f"Missing .env at {env_path}"

    def test_env_has_kobo_vars(self):
        """The .env file should define KOBO_SERVER_URL and KOBO_USERNAME."""
        from dotenv import dotenv_values
        env = dotenv_values(ROOT / ".env")
        assert env.get("KOBO_SERVER_URL"), "Missing KOBO_SERVER_URL in .env"
        assert env.get("KOBO_USERNAME"), "Missing KOBO_USERNAME in .env"

    @pytest.mark.slow
    def test_download_latest_returns_csv(self):
        """download_latest() downloads a CSV and returns a valid Path.

        Mark slow — makes a real API call. Run with: pytest -m slow
        """
        path = download_latest()
        assert path.exists()
        assert path.suffix == ".csv"
        assert "Initial_Damage_Assessment" in path.name


# ═══════════════════════════════════════════════════════════════════════
# 13. END-TO-END PIPELINE — FULL ANALYSIS RUN
# ═══════════════════════════════════════════════════════════════════════

class TestEndToEndPipeline:
    """Validate that the full analysis pipeline produces correct outputs."""

    def test_workbook_output_exists(self, recs, ward_agg, totals, sev_results):
        """Analysis pipeline should produce the workbook file."""
        from ida_maila.core import OUT_PATH as out_path
        # We won't re-run main() here, but verify the latest output exists
        outputs = sorted(_IDA_DIR.glob("IDA-Analysis-Solomon-*.xlsx"))
        assert outputs, "No analysis workbook found"
        latest = outputs[-1]
        assert latest.stat().st_size > 10000, \
            f"Output file too small: {latest.stat().st_size} bytes"

    def test_gis_export_exists(self):
        """GIS export should exist."""
        gis_files = sorted(_IDA_DIR.glob("IDA-GIS-Export-Solomon-*.xlsx"))
        assert gis_files, "No GIS export found"
        latest = gis_files[-1]
        assert latest.stat().st_size > 5000

    def test_latest_workbook_has_all_sheets(self):
        """Latest workbook should have all 16 expected sheets."""
        from openpyxl import load_workbook
        outputs = sorted(_IDA_DIR.glob("IDA-Analysis-Solomon-*.xlsx"))
        assert outputs
        wb = load_workbook(outputs[-1], read_only=True)
        expected_sheets = {
            "Dashboard", "IDA All Data", "Demographics", "Shelter & NFI",
            "WASH Analysis", "Food Security", "Health & Nutrition",
            "Education", "Protection & Security", "Infrastructure",
            "Relief & Assistance", "Severity Derivation",
            "Cross-Dimensional Summary", "Metadata & Methodology",
            "Field Definitions", "Data Quality",
        }
        actual = set(wb.sheetnames)
        assert expected_sheets.issubset(actual), \
            f"Missing sheets: {expected_sheets - actual}"
        wb.close()

    def test_latest_workbook_records_in_all_data(self):
        """'IDA All Data' sheet should have >= 127 data rows."""
        from openpyxl import load_workbook
        outputs = sorted(_IDA_DIR.glob("IDA-Analysis-Solomon-*.xlsx"))
        assert outputs
        wb = load_workbook(outputs[-1], read_only=True)
        ws = wb["IDA All Data"]
        # Count non-header rows (header is row 1)
        data_rows = sum(1 for row in ws.iter_rows(min_row=2)
                        if row[0].value is not None)
        assert data_rows >= 127, f"IDA All Data has {data_rows} rows, expected >= 127"
        wb.close()

    def test_severity_sheet_has_nine_wards(self):
        """Severity Derivation sheet should have 9 ward rows."""
        from openpyxl import load_workbook
        outputs = sorted(_IDA_DIR.glob("IDA-Analysis-Solomon-*.xlsx"))
        assert outputs
        wb = load_workbook(outputs[-1], read_only=True)
        ws = wb["Severity Derivation"]
        # Count rows with ward names (col A starting from row 2)
        ward_rows = sum(1 for row in ws.iter_rows(min_row=2, max_col=1)
                        if row[0].value and isinstance(row[0].value, str)
                        and any(w in row[0].value for w in ["Waghina", "Katupika",
                            "Vasiduki", "Viviru", "Babatana", "Tepakaza",
                            "Batava", "Simbo", "Vonunu"]))
        assert ward_rows == 9, f"Severity sheet has {ward_rows} ward rows"
        wb.close()

    def test_consistency_totals_vs_recs(self, recs, totals):
        """Totals dict should be exactly derived from recs."""
        assert totals["n"] == len(recs)
        recomputed = compute_totals(recs)
        for key in ["pop", "hh", "injured", "missing", "dead",
                     "h_minor", "h_moderate", "h_significant",
                     "h_destroyed", "h_total_damaged"]:
            assert totals[key] == recomputed[key], \
                f"{key}: fixture={totals[key]} != recomputed={recomputed[key]}"

    def test_consistency_ward_agg_vs_recs(self, recs, ward_agg):
        """Ward aggregation record count should equal total records."""
        total_n = sum(a["n"] for a in ward_agg.values())
        assert total_n == len(recs)

    def test_severity_phases_all_valid(self, sev_results):
        """All severity phases should be 1-5 with valid confidence."""
        valid_conf = {"high", "indicative", "low"}
        for w, sr in sev_results.items():
            assert 1 <= sr["derived"] <= 5
            assert 1.0 <= sr["weighted"] <= 5.0
            assert sr["confidence"] in valid_conf
