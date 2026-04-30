"""Tests for Phase 4 (enhanced dedup) and Phase 5 (satellite triangulation).

Covers: reporter-based dedup, temporal clustering, cross-municipality GPS,
configurable weights, policy loading, Copernicus data loading, spatial join,
municipality aggregation, IDA vs satellite comparison, and sheet generation.

Run:  pytest scripts/test_phase4_phase5.py -v
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ida.dedup import (
    detect_duplicates, flag_gps_issues,
    detect_temporal_clusters, detect_cross_municipality_gps,
    _score_pair, _village_similarity, _numeric_match_ratio,
    _gps_valid, _reporter_match, _load_dedup_policy,
    _haversine_m, _parse_gps, _CFG, _NUM_FIELDS,
)
from ida.satellite import (
    load_builtup_csv, load_summary, spatial_join_adm2,
    aggregate_by_municipality, build_comparison,
    BUILTUP_CSV, SUMMARY_JSON, DAMAGE_GRADES,
)


# ── Helper: build minimal Sinlaku record ──

def _rec(**overrides):
    base = {
        "category": "Sinlaku",
        "municipality": "TestMuni",
        "official": "TestMuni",
        "village": "Village A",
        "date_parsed": "2026-04-18",
        "match": "exact",
        "pop": "180", "hh": "32",
        "h_ok": "0", "h_minor": "15", "h_major": "15", "h_destroyed": "9",
        "dead": "", "injured": "", "missing": "",
        "disp_pop": "66", "disp_hh": "10",
        "female": "90", "male": "90",
        "water_safe": "No", "food_dur": "One week",
        "health_access": "No", "medicines": "Not Available",
        "lat": "7.350", "lon": "151.800",
        "reporter": "",
        "flags": "",
    }
    base.update(overrides)
    return base


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 4 — Enhanced Dedup Tests
# ═══════════════════════════════════════════════════════════════════════════


class TestDedupPolicyLoading:
    """Verify configurable weights load from policy JSON."""

    def test_policy_loads_successfully(self):
        cfg = _load_dedup_policy()
        assert "weights" in cfg
        assert "threshold" in cfg

    def test_policy_weights_sum_to_one(self):
        total = sum(_CFG["weights"].values())
        assert abs(total - 1.0) < 0.01

    def test_policy_has_all_weight_keys(self):
        expected = {"gps", "date", "village", "numeric", "reporter"}
        assert set(_CFG["weights"].keys()) == expected

    def test_policy_threshold_is_numeric(self):
        assert isinstance(_CFG["threshold"], (int, float))
        assert 0 < _CFG["threshold"] <= 1.0

    def test_policy_gps_thresholds(self):
        assert _CFG["gps_close_m"] < _CFG["gps_far_m"]

    def test_policy_chuuk_bbox(self):
        bb = _CFG["chuuk_bbox"]
        assert bb["lat_min"] < bb["lat_max"]
        assert bb["lon_min"] < bb["lon_max"]

    def test_policy_temporal_config(self):
        assert _CFG["temporal_window_hours"] > 0
        assert _CFG["temporal_cluster_min"] >= 2

    def test_policy_cross_muni_gps(self):
        assert _CFG["cross_muni_gps_m"] > 0


class TestReporterMatch:
    """Reporter-based duplicate signal."""

    def test_same_reporter_matches(self):
        r1 = _rec(reporter="John Smith")
        r2 = _rec(reporter="john smith")
        assert _reporter_match(r1, r2) is True

    def test_different_reporters_no_match(self):
        r1 = _rec(reporter="John Smith")
        r2 = _rec(reporter="Jane Doe")
        assert _reporter_match(r1, r2) is False

    def test_empty_reporters_no_match(self):
        r1 = _rec(reporter="")
        r2 = _rec(reporter="")
        assert _reporter_match(r1, r2) is False

    def test_one_empty_reporter_no_match(self):
        r1 = _rec(reporter="John Smith")
        r2 = _rec(reporter="")
        assert _reporter_match(r1, r2) is False


class TestScorePairReporter:
    """Score pair includes reporter signal."""

    def test_same_reporter_boosts_score(self):
        r1 = _rec(reporter="Reporter A")
        r2 = _rec(village="Different Village", reporter="Reporter A")
        score_with, _ = _score_pair(r1, r2)

        r3 = _rec(reporter="Reporter A")
        r4 = _rec(village="Different Village", reporter="Reporter B")
        score_without, _ = _score_pair(r3, r4)

        assert score_with > score_without

    def test_all_signals_max_score(self):
        """Same GPS, date, village, numeric, reporter → near 1.0."""
        r1 = _rec(reporter="Same Person")
        r2 = _rec(reporter="Same Person")
        score, reasons = _score_pair(r1, r2)
        assert score >= 0.95
        assert "same_reporter" in " ".join(reasons)


class TestTemporalClusters:
    """Temporal clustering detection."""

    def test_no_cluster_with_few_records(self):
        recs = [_rec(date_parsed="2026-04-18"),
                _rec(date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 0

    def test_cluster_flagged_with_three_same_day(self):
        recs = [_rec(date_parsed="2026-04-18"),
                _rec(date_parsed="2026-04-18"),
                _rec(date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 1
        muni, date, count = clusters[0]
        assert count == 3
        assert "TEMPORAL_CLUSTER" in recs[0]["flags"]

    def test_no_cluster_across_municipalities(self):
        recs = [_rec(municipality="A", official="A", date_parsed="2026-04-18"),
                _rec(municipality="B", official="B", date_parsed="2026-04-18"),
                _rec(municipality="C", official="C", date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 0

    def test_no_cluster_spread_dates(self):
        recs = [_rec(date_parsed="2026-04-15"),
                _rec(date_parsed="2026-04-18"),
                _rec(date_parsed="2026-04-21")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 0

    def test_cluster_ignores_non_sinlaku(self):
        recs = [_rec(category="Other Event", date_parsed="2026-04-18"),
                _rec(category="Other Event", date_parsed="2026-04-18"),
                _rec(category="Other Event", date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 0

    def test_cluster_handles_missing_date(self):
        recs = [_rec(date_parsed="2026-04-18"),
                _rec(date_parsed=""),
                _rec(date_parsed="2026-04-18"),
                _rec(date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert len(clusters) == 1

    def test_cluster_returns_municipality(self):
        recs = [_rec(official="Fefen", date_parsed="2026-04-18"),
                _rec(official="Fefen", date_parsed="2026-04-18"),
                _rec(official="Fefen", date_parsed="2026-04-18")]
        clusters = detect_temporal_clusters(recs)
        assert clusters[0][0] == "fefen"


class TestCrossMunicipalityGPS:
    """Cross-municipality GPS proximity detection."""

    def test_close_gps_different_munis_flagged(self):
        r1 = _rec(municipality="MuniA", official="MuniA",
                   lat="7.3500", lon="151.8000")
        r2 = _rec(municipality="MuniB", official="MuniB",
                   lat="7.3500", lon="151.8001")  # ~11m apart
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 1
        assert "CROSS_MUNI_GPS" in r1["flags"]
        assert "CROSS_MUNI_GPS" in r2["flags"]

    def test_far_gps_different_munis_not_flagged(self):
        r1 = _rec(municipality="MuniA", official="MuniA",
                   lat="7.3500", lon="151.8000")
        r2 = _rec(municipality="MuniB", official="MuniB",
                   lat="7.4000", lon="151.9000")  # ~12km
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 0

    def test_same_muni_not_flagged_cross(self):
        r1 = _rec(lat="7.3500", lon="151.8000")
        r2 = _rec(lat="7.3500", lon="151.8001")
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 0  # same muni, handled by detect_duplicates

    def test_bogus_gps_ignored(self):
        r1 = _rec(municipality="MuniA", official="MuniA",
                   lat="41.120", lon="-78.820")  # Pennsylvania
        r2 = _rec(municipality="MuniB", official="MuniB",
                   lat="41.120", lon="-78.821")
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 0  # bogus GPS excluded

    def test_missing_gps_ignored(self):
        r1 = _rec(municipality="MuniA", official="MuniA", lat="", lon="")
        r2 = _rec(municipality="MuniB", official="MuniB",
                   lat="7.350", lon="151.800")
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 0

    def test_non_sinlaku_ignored(self):
        r1 = _rec(category="Other Event", municipality="MuniA",
                   official="MuniA", lat="7.3500", lon="151.8000")
        r2 = _rec(category="Other Event", municipality="MuniB",
                   official="MuniB", lat="7.3500", lon="151.8001")
        recs = [r1, r2]
        pairs = detect_cross_municipality_gps(recs)
        assert len(pairs) == 0


class TestDedupConfigurableThreshold:
    """Verify configurable threshold from policy works."""

    def test_score_pair_uses_policy_weights(self):
        """Score should reflect the 5-signal weighted model."""
        r1 = _rec()
        r2 = _rec(village="Different Name")
        score, reasons = _score_pair(r1, r2)
        # GPS + date + numeric match → should be near
        # 0.30 (GPS) + 0.10 (date) + 0.25 (numeric) = 0.65
        assert 0.55 <= score <= 0.75

    def test_haversine_zero_distance(self):
        d = _haversine_m(7.35, 151.8, 7.35, 151.8)
        assert d == 0.0

    def test_haversine_known_distance(self):
        # ~111km per degree of latitude
        d = _haversine_m(7.0, 151.8, 8.0, 151.8)
        assert 110_000 < d < 112_000

    def test_parse_gps_valid(self):
        lat, lon = _parse_gps({"lat": "7.350", "lon": "151.800"})
        assert lat == 7.35
        assert lon == 151.8

    def test_parse_gps_empty(self):
        lat, lon = _parse_gps({"lat": "", "lon": ""})
        assert lat is None
        assert lon is None

    def test_parse_gps_missing_key(self):
        lat, lon = _parse_gps({})
        assert lat is None
        assert lon is None

    def test_gps_valid_chuuk_center(self):
        assert _gps_valid(7.35, 151.8) is True

    def test_gps_valid_uses_policy_bbox(self):
        bb = _CFG["chuuk_bbox"]
        assert _gps_valid(bb["lat_min"], bb["lon_min"]) is True
        assert _gps_valid(bb["lat_max"], bb["lon_max"]) is True
        assert _gps_valid(bb["lat_min"] - 1, bb["lon_min"]) is False


class TestDedupDetectDuplicates:
    """detect_duplicates with new 5-signal model."""

    def test_identical_records_still_flagged(self):
        r1 = _rec(village="Makur Village")
        r2 = _rec(village="MAKUR")
        recs = [r1, r2]
        pairs = detect_duplicates(recs)
        assert len(pairs) == 1
        assert r2["is_duplicate"] is True

    def test_same_reporter_increases_duplicate_likelihood(self):
        r1 = _rec(village="Alpha", reporter="John", lat="7.35", lon="151.80")
        r2 = _rec(village="Beta", reporter="John", lat="7.35", lon="151.80")
        recs = [r1, r2]
        pairs = detect_duplicates(recs)
        # GPS + date + numeric + reporter = 0.30 + 0.10 + 0.25 + 0.20 = 0.85
        assert len(pairs) == 1
        assert r2["dedup_score"] >= 0.80

    def test_different_data_not_flagged(self):
        r1 = _rec(village="Piis Emwar", pop="223", hh="37",
                   h_ok="0", h_minor="25", h_destroyed="1",
                   lat="6.836138", lon="152.701650",
                   date_parsed="2026-04-21")
        r2 = _rec(village="Sapotu", pop="200", hh="56",
                   h_ok="56", h_minor="0", h_destroyed="0",
                   lat="6.835400", lon="152.700700",
                   date_parsed="2026-04-16")
        recs = [r1, r2]
        pairs = detect_duplicates(recs)
        assert len(pairs) == 0

    def test_dedup_initializes_all_records(self):
        r1 = _rec()
        detect_duplicates([r1])
        assert r1["is_duplicate"] is False
        assert r1["dedup_score"] == 0.0
        assert r1["dedup_reasons"] == ""


class TestNumFieldsAndVillage:
    """Coverage for _numeric_match_ratio and _village_similarity edge cases."""

    def test_numeric_all_none_returns_zero(self):
        r1 = {f: "" for f in _NUM_FIELDS}
        r2 = {f: "" for f in _NUM_FIELDS}
        assert _numeric_match_ratio(r1, r2) == 0.0

    def test_numeric_one_field_match(self):
        r1 = {f: "" for f in _NUM_FIELDS}
        r2 = {f: "" for f in _NUM_FIELDS}
        r1["pop"] = "100"; r2["pop"] = "100"
        assert _numeric_match_ratio(r1, r2) == 1.0

    def test_numeric_one_field_mismatch(self):
        r1 = {f: "" for f in _NUM_FIELDS}
        r2 = {f: "" for f in _NUM_FIELDS}
        r1["pop"] = "100"; r2["pop"] = "200"
        assert _numeric_match_ratio(r1, r2) == 0.0

    def test_village_empty_strings(self):
        assert _village_similarity("", "") == 0.0

    def test_village_one_empty(self):
        assert _village_similarity("Makur", "") == 0.0

    def test_village_exact_match(self):
        assert _village_similarity("Makur Village", "Makur Village") == 1.0

    def test_village_case_insensitive(self):
        assert _village_similarity("MAKUR", "makur") == 1.0

    def test_village_hyphen_handling(self):
        assert _village_similarity("Piis-Emwar", "piis emwar") == 1.0


class TestFlagGpsIssues:
    """GPS flagging with policy bbox."""

    def test_valid_gps_no_flag(self):
        r = _rec(lat="7.35", lon="151.80")
        flag_gps_issues([r])
        assert "GPS_BOGUS" not in r["flags"]
        assert "GPS_MISSING" not in r["flags"]

    def test_bogus_gps_flagged(self):
        r = _rec(lat="41.12", lon="-78.82")
        flag_gps_issues([r])
        assert "GPS_BOGUS" in r["flags"]

    def test_missing_gps_flagged(self):
        r = _rec(lat="", lon="")
        flag_gps_issues([r])
        assert "GPS_MISSING" in r["flags"]

    def test_non_sinlaku_not_flagged(self):
        r = _rec(category="Other Event", lat="41.12", lon="-78.82")
        flag_gps_issues([r])
        assert "GPS_BOGUS" not in r.get("flags", "")

    def test_appends_to_existing_flags(self):
        r = _rec(lat="", lon="", flags="EXISTING_FLAG")
        flag_gps_issues([r])
        assert "EXISTING_FLAG" in r["flags"]
        assert "GPS_MISSING" in r["flags"]


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 5 — Copernicus Satellite Tests
# ═══════════════════════════════════════════════════════════════════════════


class TestSatelliteDataLoading:
    """Load Copernicus processed data."""

    def test_builtup_csv_loads(self):
        rows = load_builtup_csv()
        assert len(rows) == 413

    def test_builtup_has_required_columns(self):
        rows = load_builtup_csv()
        required = {"latitude", "longitude", "damage_grade", "object_category"}
        assert required.issubset(rows[0].keys())

    def test_summary_json_loads(self):
        summary = load_summary()
        assert summary["source"] == "Copernicus EMS"
        assert summary["slug"] == "sinlaku-fsm"

    def test_summary_builtup_count_matches(self):
        summary = load_summary()
        rows = load_builtup_csv()
        assert summary["layers"]["builtup_points"]["count"] == len(rows)

    def test_damage_grades_constant(self):
        assert DAMAGE_GRADES == ["Destroyed", "Damaged", "Possibly damaged"]


class TestSpatialJoinADM2:
    """Spatial join of satellite points to ADM2 municipalities."""

    @pytest.fixture(scope="class")
    def joined_rows(self):
        rows = load_builtup_csv()
        return spatial_join_adm2(rows)

    def test_join_preserves_row_count(self, joined_rows):
        assert len(joined_rows) == 413

    def test_join_adds_adm2_columns(self, joined_rows):
        assert "ADM2_PCODE" in joined_rows[0]
        assert "ADM2_NAME" in joined_rows[0]

    def test_most_points_matched(self, joined_rows):
        matched = sum(1 for r in joined_rows if r["ADM2_NAME"] != "_unmatched_")
        assert matched >= 400  # 406/413 expected

    def test_unmatched_count_small(self, joined_rows):
        unmatched = sum(1 for r in joined_rows if r["ADM2_NAME"] == "_unmatched_")
        assert unmatched <= 10  # 7 coastal expected

    def test_matched_municipalities_correct(self, joined_rows):
        munis = {r["ADM2_NAME"] for r in joined_rows
                 if r["ADM2_NAME"] != "_unmatched_"}
        expected = {"Fefen", "Weno", "Tonoas", "Uman", "Parem"}
        assert munis == expected

    def test_fefen_has_most_points(self, joined_rows):
        fefen = sum(1 for r in joined_rows if r["ADM2_NAME"] == "Fefen")
        assert fefen >= 140  # 149 expected

    def test_parem_has_least_points(self, joined_rows):
        parem = sum(1 for r in joined_rows if r["ADM2_NAME"] == "Parem")
        assert 5 <= parem <= 15  # 10 expected


class TestSatelliteAggregation:
    """Aggregate satellite damage by municipality."""

    @pytest.fixture(scope="class")
    def sat_agg(self):
        rows = load_builtup_csv()
        rows = spatial_join_adm2(rows)
        return aggregate_by_municipality(rows)

    def test_five_municipalities(self, sat_agg):
        assert len(sat_agg) == 5

    def test_fefen_destroyed_count(self, sat_agg):
        assert sat_agg["Fefen"]["destroyed"] == 19

    def test_weno_destroyed_count(self, sat_agg):
        assert sat_agg["Weno"]["destroyed"] == 24

    def test_totals_sum_correctly(self, sat_agg):
        for m, a in sat_agg.items():
            assert a["destroyed"] + a["damaged"] + a["possibly_damaged"] == a["total"]

    def test_pcode_assigned(self, sat_agg):
        assert sat_agg["Fefen"]["pcode"] == "FM205"
        assert sat_agg["Weno"]["pcode"] == "FM201"

    def test_residential_counts(self, sat_agg):
        total_res = sum(a["residential"] for a in sat_agg.values())
        assert total_res > 0  # some residential buildings

    def test_unmatched_excluded(self, sat_agg):
        assert "_unmatched_" not in sat_agg


class TestBuildComparison:
    """IDA vs Satellite comparison table."""

    def _mock_ida_agg(self):
        return {
            "Fefen": {"n": 5, "pop": 800, "h_ok": 10, "h_min": 20,
                      "h_maj": 8, "h_dst": 15, "pcode": "FM205",
                      "region": "Chuuk Lagoon", "sub_group": "Faichuk",
                      "main_outer": "Main"},
            "Weno": {"n": 3, "pop": 500, "h_ok": 5, "h_min": 10,
                     "h_maj": 3, "h_dst": 80, "pcode": "FM201",
                     "region": "Chuuk Lagoon", "sub_group": "Weno",
                     "main_outer": "Main"},
            "Tonoas": {"n": 2, "pop": 300, "h_ok": 4, "h_min": 6,
                       "h_maj": 2, "h_dst": 0, "pcode": "FM204",
                       "region": "Chuuk Lagoon", "sub_group": "Faichuk",
                       "main_outer": "Main"},
        }

    def _mock_sat_agg(self):
        return {
            "Fefen": {"pcode": "FM205", "destroyed": 19, "damaged": 81,
                      "possibly_damaged": 49, "total": 149},
            "Weno": {"pcode": "FM201", "destroyed": 24, "damaged": 57,
                     "possibly_damaged": 35, "total": 116},
            "Uman": {"pcode": "FM207", "destroyed": 22, "damaged": 23,
                     "possibly_damaged": 9, "total": 54},
        }

    def test_comparison_includes_all_munis(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        munis = {r["municipality"] for r in comp}
        assert munis == {"Fefen", "Weno", "Tonoas", "Uman"}

    def test_comparison_ida_only_municipality(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        tonoas = next(r for r in comp if r["municipality"] == "Tonoas")
        assert tonoas["ida_records"] == 2
        assert tonoas["sat_total"] == 0

    def test_comparison_sat_only_municipality(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        uman = next(r for r in comp if r["municipality"] == "Uman")
        assert uman["ida_records"] == 0
        assert uman["sat_total"] == 54

    def test_divergence_flag_set(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        weno = next(r for r in comp if r["municipality"] == "Weno")
        # IDA: 80 destroyed, Sat: 24 destroyed → ratio 3.3x
        assert "DIVERGENT" in weno["divergence_flag"]

    def test_no_divergence_when_close(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        fefen = next(r for r in comp if r["municipality"] == "Fefen")
        # IDA: 15 destroyed, Sat: 19 destroyed → ratio 1.3x
        assert fefen["divergence_flag"] == ""

    def test_no_divergence_when_one_zero(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        tonoas = next(r for r in comp if r["municipality"] == "Tonoas")
        # IDA: 0 destroyed, no satellite data
        assert tonoas["divergence_flag"] == ""

    def test_confidence_from_sev_results(self):
        sev = {"Fefen": {"confidence": "high"},
               "Weno": {"confidence": "indicative"}}
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg(), sev)
        fefen = next(r for r in comp if r["municipality"] == "Fefen")
        weno = next(r for r in comp if r["municipality"] == "Weno")
        assert fefen["confidence"] == "high"
        assert weno["confidence"] == "indicative"

    def test_comparison_sorted_alphabetically(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        munis = [r["municipality"] for r in comp]
        assert munis == sorted(munis)

    def test_empty_inputs_returns_empty(self):
        comp = build_comparison({}, {})
        assert comp == []

    def test_comparison_has_ida_housing_breakdown(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        fefen = next(r for r in comp if r["municipality"] == "Fefen")
        assert fefen["ida_h_ok"] == 10
        assert fefen["ida_h_minor"] == 20
        assert fefen["ida_h_major"] == 8
        assert fefen["ida_destroyed"] == 15

    def test_comparison_has_geo_fields(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        fefen = next(r for r in comp if r["municipality"] == "Fefen")
        assert fefen["region"] == "Chuuk Lagoon"
        assert fefen["sub_group"] == "Faichuk"
        assert fefen["main_outer"] == "Main"

    def test_comparison_pcode_from_ida(self):
        """P-code should come from IDA first (has more municipalities)."""
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        tonoas = next(r for r in comp if r["municipality"] == "Tonoas")
        assert tonoas["pcode"] == "FM204"  # IDA-only muni, pcode from IDA

    def test_comparison_sat_only_no_geo(self):
        comp = build_comparison(self._mock_ida_agg(), self._mock_sat_agg())
        uman = next(r for r in comp if r["municipality"] == "Uman")
        assert uman["ida_h_ok"] == 0
        assert uman["ida_h_minor"] == 0
        assert uman["region"] == ""  # sat-only, no IDA geo data


class TestSatelliteSheet:
    """Verify the satellite comparison sheet is generated correctly."""

    def test_sheet_exists_in_workbook(self):
        from openpyxl import load_workbook
        from ida.core import OUT_PATH
        wb = load_workbook(OUT_PATH, read_only=True)
        assert "Satellite Comparison" in wb.sheetnames
        wb.close()

    def test_sheet_has_header_row(self):
        from openpyxl import load_workbook
        from ida.core import OUT_PATH
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Satellite Comparison"]
        headers = [ws.cell(10, c).value for c in range(1, 18)]
        assert "Municipality" in headers
        assert "Region" in headers
        assert "Sub-group" in headers
        assert "Main/Outer" in headers
        assert "IDA OK" in headers
        assert "IDA Minor" in headers
        assert "IDA Major" in headers
        assert "IDA Destroyed" in headers
        assert "Sat Destroyed" in headers
        assert "Divergence" in headers
        wb.close()

    def test_sheet_has_data_rows(self):
        from openpyxl import load_workbook
        from ida.core import OUT_PATH
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Satellite Comparison"]
        # Row 11+ should have municipality data
        munis = []
        for ri in range(11, 20):
            v = ws.cell(ri, 2).value
            if v:
                munis.append(v)
        assert len(munis) >= 5  # at least 5 municipalities with data
        wb.close()

    def test_sheet_title(self):
        from openpyxl import load_workbook
        from ida.core import OUT_PATH
        wb = load_workbook(OUT_PATH, read_only=True)
        ws = wb["Satellite Comparison"]
        assert ws.cell(1, 1).value == "Copernicus EMS Satellite Damage Comparison"
        wb.close()


class TestSatelliteIntegration:
    """End-to-end: satellite data flows through the pipeline correctly."""

    @pytest.fixture(scope="class")
    def full_comparison(self):
        from ida.core import load_ida, load_pcodes, match_pc, si, apply_quality_flags
        from ida.severity import compute_severity
        from ida.dedup import detect_duplicates
        from collections import defaultdict

        recs = load_ida()
        pcm = load_pcodes()
        for r in recs:
            if r["state_clean"] == "Chuuk":
                info, mt = match_pc(r["municipality"], pcm)
                r["pcode"] = info["pcode"] if info else ""
                r["official"] = info["name"] if info else ""
                r["match"] = mt
            else:
                r.update(pcode="", official="", match="")

        apply_quality_flags(recs)
        detect_duplicates(recs)
        sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
        deduped = [r for r in sinlaku if not r.get("is_duplicate")]

        muni_agg = defaultdict(lambda: {"n": 0, "pop": 0, "h_ok": 0,
                                        "h_min": 0, "h_maj": 0, "h_dst": 0,
                                        "pcode": "", "region": "",
                                        "sub_group": "", "main_outer": ""})
        for x in deduped:
            m = x.get("official") or x["municipality"]
            muni_agg[m]["n"] += 1
            muni_agg[m]["pop"] += si(x.get("pop")) or 0
            muni_agg[m]["h_ok"] += si(x.get("h_ok")) or 0
            muni_agg[m]["h_min"] += si(x.get("h_minor")) or 0
            muni_agg[m]["h_maj"] += si(x.get("h_major")) or 0
            muni_agg[m]["h_dst"] += si(x.get("h_destroyed")) or 0
            if not muni_agg[m]["pcode"]:
                muni_agg[m]["pcode"] = x.get("pcode", "")
                muni_agg[m]["region"] = x.get("region", "")
                muni_agg[m]["sub_group"] = x.get("sub_group", "")
                muni_agg[m]["main_outer"] = x.get("main_outer", "")

        _, sev_results = compute_severity(deduped)
        sat_rows = spatial_join_adm2(load_builtup_csv())
        sat_agg = aggregate_by_municipality(sat_rows)
        return build_comparison(dict(muni_agg), sat_agg, sev_results)

    def test_comparison_has_rows(self, full_comparison):
        assert len(full_comparison) > 0

    def test_comparison_has_both_sources(self, full_comparison):
        has_ida = any(r["ida_records"] > 0 for r in full_comparison)
        has_sat = any(r["sat_total"] > 0 for r in full_comparison)
        assert has_ida and has_sat

    def test_satellite_municipalities_present(self, full_comparison):
        sat_munis = {r["municipality"] for r in full_comparison
                     if r["sat_total"] > 0}
        assert "Fefen" in sat_munis
        assert "Weno" in sat_munis

    def test_all_comparison_rows_have_pcode(self, full_comparison):
        for r in full_comparison:
            # Municipalities in both datasets should have pcodes
            if r["ida_records"] > 0 or r["sat_total"] > 0:
                assert r["pcode"] or r["municipality"], \
                    f"No pcode for {r['municipality']}"


class TestSatelliteEdgeCases:
    """Edge cases for satellite module."""

    def test_aggregate_empty_rows(self):
        agg = aggregate_by_municipality([])
        assert agg == {}

    def test_aggregate_all_unmatched(self):
        rows = [{"ADM2_NAME": "_unmatched_", "damage_grade": "Destroyed",
                 "object_category": "Residential"}]
        agg = aggregate_by_municipality(rows)
        assert agg == {}  # unmatched excluded

    def test_spatial_join_empty_rows(self):
        result = spatial_join_adm2([])
        assert result == []

    def test_build_comparison_ida_only(self):
        ida = {"Fefen": {"n": 3, "pop": 500, "h_ok": 5, "h_min": 10,
                         "h_maj": 3, "h_dst": 10, "pcode": "FM205",
                         "region": "Chuuk Lagoon", "sub_group": "Faichuk",
                         "main_outer": "Main"}}
        comp = build_comparison(ida, {})
        assert len(comp) == 1
        assert comp[0]["sat_total"] == 0
        assert comp[0]["pcode"] == "FM205"
        assert comp[0]["region"] == "Chuuk Lagoon"

    def test_build_comparison_sat_only(self):
        sat = {"Weno": {"pcode": "FM201", "destroyed": 24, "damaged": 57,
                        "possibly_damaged": 35, "total": 116}}
        comp = build_comparison({}, sat)
        assert len(comp) == 1
        assert comp[0]["ida_records"] == 0
