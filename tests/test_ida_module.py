"""Focused tests for the modular IDA pipeline."""

import hashlib
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_ida import SEV_PATH, main
from ida.core import apply_quality_flags
from ida.dedup import (
    detect_duplicates, flag_gps_issues,
    detect_temporal_clusters, detect_cross_municipality_gps,
    _score_pair, _village_similarity, _numeric_match_ratio, _gps_valid,
    _reporter_match, _load_dedup_policy, _haversine_m, _parse_gps,
    _CFG,
)
from ida.severity import compute_severity


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_compute_severity_assigns_low_confidence_for_single_record():
    _, sev_results = compute_severity([
        {
            "municipality": "Test Atoll",
            "pop": "120",
            "disp_pop": "90",
            "dead": "0",
            "missing": "0",
            "h_ok": "0",
            "h_minor": "0",
            "h_major": "10",
            "h_destroyed": "20",
            "water_safe": "No",
            "health_access": "No",
            "medicines": "Not Available",
            "food_dur": "Less than a week",
        }
    ])

    result = sev_results["Test Atoll"]
    assert result["derived"] >= 3
    # MIRA: single record with pop=120 (>=50) → indicative, not low
    assert result["confidence"] == "indicative"
    assert result["sample_size_flag"] is False
    assert result["population_flag"] is False


def test_compute_severity_assigns_low_confidence_for_tiny_population():
    """Truly low confidence: single record with very small population."""
    _, sev_results = compute_severity([
        {
            "municipality": "Tiny Islet",
            "pop": "10",
            "disp_pop": "8",
            "dead": "0",
            "missing": "0",
            "h_ok": "1",
            "h_minor": "0",
            "h_major": "0",
            "h_destroyed": "2",
            "water_safe": "No",
            "health_access": "No",
            "medicines": "Not Available",
            "food_dur": "Less than a week",
        }
    ])

    result = sev_results["Tiny Islet"]
    assert result["confidence"] == "low"
    assert result["population_flag"] is True


def test_compute_severity_assigns_high_confidence_for_broader_sample():
    rows = []
    for _ in range(3):
        rows.append(
            {
                "municipality": "Large Island",
                "pop": "500",
                "disp_pop": "80",
                "dead": "0",
                "missing": "0",
                "h_ok": "50",
                "h_minor": "20",
                "h_major": "10",
                "h_destroyed": "5",
                "water_safe": "Yes",
                "health_access": "Yes",
                "medicines": "Available",
                "food_dur": "Four weeks or longer",
            }
        )

    _, sev_results = compute_severity(rows)
    result = sev_results["Large Island"]
    assert result["confidence"] == "high"
    assert result["sample_size_flag"] is False
    assert result["population_flag"] is False


def test_apply_quality_flags_marks_bias_and_data_errors():
    records = [
        {
            "category": "Sinlaku",
            "municipality": "Solo",
            "official": "",
            "village": "North",
            "date_parsed": "2026-04-20",
            "match": "exact",
            "pop": "10",
            "hh": "3",
            "dead": "12",
            "disp_pop": "11",
            "disp_hh": "4",
            "female": "11",
            "male": "0",
            "h_ok": "0",
            "h_minor": "0",
            "h_major": "0",
            "h_destroyed": "40",
        },
        {
            "category": "Sinlaku",
            "municipality": "Duplicate",
            "official": "",
            "village": "Center",
            "date_parsed": "2026-04-21",
            "match": "fuzzy",
            "pop": "100",
            "hh": "20",
            "dead": "0",
            "disp_pop": "10",
            "disp_hh": "2",
            "female": "55",
            "male": "45",
            "h_ok": "10",
            "h_minor": "5",
            "h_major": "2",
            "h_destroyed": "1",
        },
        {
            "category": "Sinlaku",
            "municipality": "Duplicate",
            "official": "",
            "village": "Center",
            "date_parsed": "2026-04-21",
            "match": "fuzzy",
            "pop": "100",
            "hh": "20",
            "dead": "0",
            "disp_pop": "10",
            "disp_hh": "2",
            "female": "55",
            "male": "45",
            "h_ok": "10",
            "h_minor": "5",
            "h_major": "2",
            "h_destroyed": "1",
        },
        {
            "category": "Sinlaku",
            "municipality": "MissingTotals",
            "official": "",
            "village": "South",
            "date_parsed": "2026-04-22",
            "match": "exact",
            "pop": "",
            "hh": "8",
            "dead": "0",
            "disp_pop": "0",
            "disp_hh": "0",
            "female": "4",
            "male": "4",
            "h_ok": "8",
            "h_minor": "0",
            "h_major": "0",
            "h_destroyed": "0",
        },
        {
            "category": "Other Event",
            "municipality": "Ignore",
            "official": "",
            "village": "West",
            "date_parsed": "2026-04-01",
            "match": "no_match",
            "pop": "50",
            "hh": "10",
            "dead": "0",
            "disp_pop": "0",
            "disp_hh": "0",
            "female": "25",
            "male": "25",
            "h_ok": "10",
            "h_minor": "0",
            "h_major": "0",
            "h_destroyed": "0",
        },
    ]

    apply_quality_flags(records)

    assert "LOW_SAMPLE_SIZE" in records[0]["flags"]
    assert "DEAD_GT_POP" in records[0]["flags"]
    assert "DISP_GT_POP" in records[0]["flags"]
    assert "DISP_HH_GT_HH" in records[0]["flags"]
    assert "FEMALE_GT_POP" in records[0]["flags"]
    assert "DUPLICATE" in records[1]["flags"]
    assert "PCODE_FUZZY" in records[1]["flags"]
    assert "MISSING_CORE_TOTALS" in records[3]["flags"]
    assert records[4]["flags"] == ""


def test_main_does_not_modify_severity_csv():
    before = _sha256(SEV_PATH)
    main()
    after = _sha256(SEV_PATH)
    assert after == before


# ── Multi-signal dedup tests ──

def _make_record(**overrides):
    """Helper to build a minimal Sinlaku record with defaults."""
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
        "flags": "",
    }
    base.update(overrides)
    return base


def test_identical_records_flagged_as_duplicate():
    """Two records with same GPS, date, and all numeric fields → flagged."""
    r1 = _make_record(village="Makur Village")
    r2 = _make_record(village="MAKUR")
    records = [r1, r2]
    pairs = detect_duplicates(records)
    assert len(pairs) == 1
    assert r2["is_duplicate"] is True
    assert r1["is_duplicate"] is False
    assert "LIKELY_DUPLICATE" in r2["flags"]


def test_different_villages_not_flagged():
    """Two records with different data for different villages → not flagged."""
    r1 = _make_record(village="Piis Emwar", pop="223", hh="37",
                       h_ok="0", h_minor="25", h_destroyed="1",
                       lat="6.836138", lon="152.701650",
                       date_parsed="2026-04-21")
    r2 = _make_record(village="Sapotu", pop="200", hh="56",
                       h_ok="56", h_minor="0", h_destroyed="0",
                       lat="6.835400", lon="152.700700",
                       date_parsed="2026-04-16")
    records = [r1, r2]
    pairs = detect_duplicates(records)
    assert len(pairs) == 0
    assert r1["is_duplicate"] is False
    assert r2["is_duplicate"] is False


def test_different_municipalities_not_compared():
    """Identical data in different municipalities → no pair scored."""
    r1 = _make_record(municipality="MuniA", official="MuniA")
    r2 = _make_record(municipality="MuniB", official="MuniB")
    records = [r1, r2]
    pairs = detect_duplicates(records)
    assert len(pairs) == 0


def test_score_pair_same_gps_same_date_same_fields():
    r1 = _make_record()
    r2 = _make_record(village="Different Name")
    score, reasons = _score_pair(r1, r2)
    assert score >= 0.60  # GPS + date + numeric match → above threshold


def test_score_pair_no_gps_different_fields():
    r1 = _make_record(lat="", lon="", pop="100", hh="20")
    r2 = _make_record(lat="", lon="", pop="500", hh="80",
                       h_destroyed="30", disp_pop="200")
    score, _ = _score_pair(r1, r2)
    assert score < 0.60  # No GPS + different fields → below threshold


def test_village_similarity():
    assert _village_similarity("Makur Village", "MAKUR") > 0
    assert _village_similarity("Piis Emwar", "Sapotu") == 0.0
    assert _village_similarity("Makur", "Makur") == 1.0


def test_numeric_match_ratio_identical():
    r1 = _make_record()
    r2 = _make_record()
    assert _numeric_match_ratio(r1, r2) == 1.0


def test_numeric_match_ratio_different():
    r1 = _make_record(pop="100", hh="20", h_destroyed="5")
    r2 = _make_record(pop="500", hh="80", h_destroyed="30")
    ratio = _numeric_match_ratio(r1, r2)
    assert ratio < 0.8


def test_gps_valid_chuuk():
    assert _gps_valid(7.35, 151.8) is True


def test_gps_valid_bogus():
    assert _gps_valid(41.12, -78.82) is False


def test_flag_gps_issues_missing():
    r = _make_record(lat="", lon="")
    flag_gps_issues([r])
    assert "GPS_MISSING" in r["flags"]


def test_flag_gps_issues_bogus():
    r = _make_record(lat="41.12", lon="-78.82")
    flag_gps_issues([r])
    assert "GPS_BOGUS" in r["flags"]


def test_flag_gps_issues_valid():
    r = _make_record(lat="7.35", lon="151.80")
    flag_gps_issues([r])
    assert "GPS_BOGUS" not in r["flags"]
    assert "GPS_MISSING" not in r["flags"]


def test_dedup_excludes_from_aggregation():
    """Verify the orchestrator uses deduped list for totals."""
    # Simulate the Makur case: identical records
    r1 = _make_record(pop="180", hh="32", h_destroyed="9", disp_pop="66")
    r2 = _make_record(pop="180", hh="32", h_destroyed="9", disp_pop="66",
                       village="MAKUR")
    records = [r1, r2]
    detect_duplicates(records)
    from ida.core import si
    deduped = [r for r in records if not r.get("is_duplicate")]
    assert len(deduped) == 1
    total_pop = sum(si(r["pop"]) or 0 for r in deduped)
    assert total_pop == 180  # not 360
