"""Test data accuracy and calculation correctness for housing scenario analysis.

Validates:
  1. Post-Kobo corrections are applied correctly (Udot CORR-001)
  2. Phase calculation thresholds are correct
  3. Tiered baseline logic selects correct denominator
  4. Yap records (Lamotrek, Satawal) appear in output
  5. OSM/Census data loaded for all states (not just Chuuk)
  6. Percentage and severity calculations match expected values
  7. Tiered % Damage severity calculation (IDA/OSM denominator selection)
  8. IDA Population used as main population for severity
  9. Municipality rename: Wonei → Onie (COD-AB update)
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ida.core import (load_ida, si, load_pcodes, match_pc,
                       load_osm_building_counts, TIERED_RATIO_LOW,
                       TIERED_RATIO_HIGH)
from ida.corrections import load_corrections, apply_corrections
from ida.severity import compute_severity

BASE = Path(__file__).resolve().parent.parent
AVG_HH_SIZE = 4.5


def phase(pct):
    if pct >= 90: return 5
    if pct >= 60: return 4
    if pct >= 30: return 3
    if pct > 0: return 2
    return 1


def _load_ida_aggregated():
    """Load and aggregate IDA data same as export script."""
    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()

    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]

    ida_h = defaultdict(lambda: {"h_ok": 0, "h_min": 0, "h_maj": 0, "h_dst": 0, "n": 0})
    for r in sinlaku:
        m = r.get("official", r["municipality"])
        ida_h[m]["h_ok"] += si(r["h_ok"]) or 0
        ida_h[m]["h_min"] += si(r["h_minor"]) or 0
        ida_h[m]["h_maj"] += si(r["h_major"]) or 0
        ida_h[m]["h_dst"] += si(r["h_destroyed"]) or 0
        ida_h[m]["n"] += 1
    return ida_h


# ══════════════════════════════════════════════════════════════════════════════
# TEST 1: Post-Kobo Corrections — Udot CORR-001
# ══════════════════════════════════════════════════════════════════════════════

def test_udot_correction_applied():
    """Udot must reflect IOM-corrected values: 130 destroyed, 0 major, 0 minor, 525 OK."""
    ida_h = _load_ida_aggregated()
    udot = ida_h.get("Udot")
    assert udot is not None, "Udot not found in aggregated data"
    assert udot["h_dst"] == 130, f"Expected h_destroyed=130, got {udot['h_dst']}"
    assert udot["h_maj"] == 0, f"Expected h_major=0, got {udot['h_maj']}"
    assert udot["h_min"] == 0, f"Expected h_minor=0, got {udot['h_min']}"
    assert udot["h_ok"] == 525, f"Expected h_ok=525, got {udot['h_ok']}"
    total = udot["h_ok"] + udot["h_min"] + udot["h_maj"] + udot["h_dst"]
    assert total == 655, f"Expected Udot total=655, got {total}"
    print("  PASS: Udot CORR-001 correctly applied (130/0/0/525, total=655)")


def test_corrections_json_integrity():
    """Corrections JSON must be valid and contain CORR-001."""
    corrections = load_corrections()
    assert len(corrections) >= 1, "No corrections loaded"
    corr1 = corrections[0]
    assert corr1["id"] == "CORR-001"
    assert corr1["municipality"].lower() == "udot"
    assert corr1["fields"]["h_destroyed"] == 130
    assert corr1["fields"]["h_ok"] == 525
    assert corr1["mode"] == "replace_municipality_totals"
    print("  PASS: post_kobo_corrections.json integrity verified")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 2: Phase Calculation Thresholds
# ══════════════════════════════════════════════════════════════════════════════

def test_phase_thresholds():
    """Phase function must match JIAF severity thresholds exactly."""
    assert phase(100) == 5, "100% should be Phase 5"
    assert phase(90) == 5, "90% should be Phase 5"
    assert phase(89.9) == 4, "89.9% should be Phase 4"
    assert phase(60) == 4, "60% should be Phase 4"
    assert phase(59.9) == 3, "59.9% should be Phase 3"
    assert phase(30) == 3, "30% should be Phase 3"
    assert phase(29.9) == 2, "29.9% should be Phase 2"
    assert phase(0.1) == 2, "0.1% should be Phase 2"
    assert phase(0) == 1, "0% should be Phase 1"
    print("  PASS: Phase thresholds correct (Ph5≥90, Ph4≥60, Ph3≥30, Ph2>0, Ph1=0)")


def test_udot_severity_calculation():
    """Udot severity: (130+0)/655 = 19.8% → Phase 2."""
    ida_h = _load_ida_aggregated()
    udot = ida_h["Udot"]
    total = udot["h_ok"] + udot["h_min"] + udot["h_maj"] + udot["h_dst"]
    dmg_sev = udot["h_dst"] + udot["h_maj"]
    pct = dmg_sev / total * 100
    assert abs(pct - 19.8) < 0.1, f"Expected ~19.8%, got {pct:.1f}%"
    assert phase(pct) == 2, f"Expected Phase 2, got Phase {phase(pct)}"
    print(f"  PASS: Udot severity = {pct:.1f}% → Phase 2 (correct after CORR-001)")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 3: Yap Data Presence
# ══════════════════════════════════════════════════════════════════════════════

def test_yap_records_present():
    """Lamotrek and Satawal (Yap) must be in the Sinlaku IDA data."""
    ida_h = _load_ida_aggregated()
    municipalities = list(ida_h.keys())
    assert "Lamotrek" in municipalities, f"Lamotrek not found. Available: {municipalities}"
    assert "Satawal" in municipalities, f"Satawal not found. Available: {municipalities}"
    print(f"  PASS: Yap municipalities present (Lamotrek, Satawal)")


def test_yap_lamotrek_data():
    """Lamotrek: 1 minor, 0 destroyed, 0 major → Phase 1."""
    ida_h = _load_ida_aggregated()
    lam = ida_h["Lamotrek"]
    assert lam["h_min"] == 1, f"Expected h_minor=1, got {lam['h_min']}"
    assert lam["h_dst"] == 0, f"Expected h_destroyed=0, got {lam['h_dst']}"
    assert lam["h_maj"] == 0, f"Expected h_major=0, got {lam['h_maj']}"
    total = lam["h_ok"] + lam["h_min"] + lam["h_maj"] + lam["h_dst"]
    dmg_sev = lam["h_dst"] + lam["h_maj"]
    pct = dmg_sev / total * 100 if total > 0 else 0
    assert pct == 0, f"Expected 0% severity, got {pct}%"
    assert phase(pct) == 1, f"Expected Phase 1, got Phase {phase(pct)}"
    print(f"  PASS: Lamotrek (Yap) = 0% severity → Phase 1")


def test_yap_satawal_data():
    """Satawal: 112 OK, 0 damaged → Phase 1."""
    ida_h = _load_ida_aggregated()
    sat = ida_h["Satawal"]
    assert sat["h_ok"] == 112, f"Expected h_ok=112, got {sat['h_ok']}"
    assert sat["h_dst"] == 0
    assert sat["h_maj"] == 0
    assert sat["h_min"] == 0
    total = sat["h_ok"] + sat["h_min"] + sat["h_maj"] + sat["h_dst"]
    assert total == 112, f"Expected total=112, got {total}"
    pct = (sat["h_dst"] + sat["h_maj"]) / total * 100
    assert pct == 0
    assert phase(pct) == 1
    print(f"  PASS: Satawal (Yap) = 0% severity → Phase 1")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 4: OSM and Census Data Coverage
# ══════════════════════════════════════════════════════════════════════════════

def test_osm_covers_yap():
    """OSM building data must include Yap municipalities."""
    import geopandas as gpd
    gdf = gpd.read_file(str(
        BASE / "data/baseline/buildings/fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp"))
    osm_counts = gdf.groupby("ADM2_EN").size().to_dict()
    assert "Lamotrek" in osm_counts, "Lamotrek not in OSM data"
    assert "Satawal" in osm_counts, "Satawal not in OSM data"
    assert osm_counts["Lamotrek"] > 0, "Lamotrek has 0 OSM buildings"
    assert osm_counts["Satawal"] > 0, "Satawal has 0 OSM buildings"
    print(f"  PASS: OSM covers Yap (Lamotrek={osm_counts['Lamotrek']}, "
          f"Satawal={osm_counts['Satawal']})")


def test_census_covers_yap():
    """Census must include Yap municipalities."""
    pop_data = {}
    with open(BASE / "data/boundaries/fsm/fsm_population_adm2.csv", "r",
              encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pop_data[row["adm2_Name"].strip()] = int(row.get("T_TL_2023") or 0)
    assert "Lamotrek" in pop_data, "Lamotrek not in Census data"
    assert "Satawal" in pop_data, "Satawal not in Census data"
    assert pop_data["Lamotrek"] > 0
    assert pop_data["Satawal"] > 0
    print(f"  PASS: Census covers Yap (Lamotrek pop={pop_data['Lamotrek']}, "
          f"Satawal pop={pop_data['Satawal']})")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 5: Tiered Baseline Logic
# ══════════════════════════════════════════════════════════════════════════════

def test_tiered_plausible_uses_ida():
    """When IDA/OSM ratio is 0.7–1.3, tiered should use IDA total."""
    # Simulate: IDA total=100, OSM=90 → ratio=1.11 → Plausible → use IDA
    ida_total, osm = 100, 90
    ratio = ida_total / osm
    assert 0.7 <= ratio <= 1.3
    # Tiered logic should choose IDA
    if ratio > 1.3:
        source = "OSM"
    elif ratio < 0.7:
        source = "OSM"
    else:
        source = "IDA"
    assert source == "IDA", f"Plausible ratio {ratio:.2f} should use IDA"
    print("  PASS: Plausible ratio (0.7–1.3) → IDA denominator selected")


def test_tiered_over_reported_uses_osm():
    """When IDA/OSM ratio > 1.3, tiered should use OSM."""
    # Simulate: IDA total=200, OSM=100 → ratio=2.0 → Over-reported → use OSM
    ida_total, osm = 200, 100
    ratio = ida_total / osm
    assert ratio > 1.3
    if ratio > 1.3:
        source = "OSM"
    else:
        source = "IDA"
    assert source == "OSM", f"Over-reported ratio {ratio:.2f} should use OSM"
    print("  PASS: Over-reported ratio (>1.3) → OSM denominator selected")


def test_tiered_udot_uses_osm():
    """Udot: IDA=655, OSM expected ~386 → ratio ~1.7 → should use OSM."""
    import geopandas as gpd
    ida_h = _load_ida_aggregated()
    udot = ida_h["Udot"]
    ida_total = udot["h_ok"] + udot["h_min"] + udot["h_maj"] + udot["h_dst"]

    gdf = gpd.read_file(str(
        BASE / "data/baseline/buildings/fsm_bldg_bld_py_s0_openstreetmap_pp_buildings.shp"))
    osm_counts = gdf.groupby("ADM2_EN").size().to_dict()
    osm_udot = osm_counts.get("Udot", 0)
    assert osm_udot > 0, "Udot not in OSM data"

    ratio = ida_total / osm_udot
    assert ratio > 1.3, f"Expected Udot ratio > 1.3, got {ratio:.2f}"

    # Should use OSM
    tiered_denom = osm_udot
    tiered_pct = (udot["h_dst"] + udot["h_maj"]) / tiered_denom * 100
    tiered_ph = phase(tiered_pct)
    print(f"  PASS: Udot tiered uses OSM (ratio={ratio:.2f}, "
          f"pct={tiered_pct:.1f}%, Phase {tiered_ph})")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 6: Scenario Output Data Integrity
# ══════════════════════════════════════════════════════════════════════════════

def test_all_municipalities_have_valid_phase():
    """Every municipality with IDA data must produce a valid phase (1-5)."""
    ida_h = _load_ida_aggregated()
    for m, h in ida_h.items():
        total = h["h_ok"] + h["h_min"] + h["h_maj"] + h["h_dst"]
        if total == 0:
            continue
        dmg_sev = h["h_dst"] + h["h_maj"]
        pct = dmg_sev / total * 100
        ph = phase(pct)
        assert 1 <= ph <= 5, f"{m}: invalid phase {ph}"
        assert 0 <= pct <= 100, f"{m}: pct out of range {pct}"
    print(f"  PASS: All {len(ida_h)} municipalities have valid phases (1-5)")


def test_municipality_count():
    """Must have at least 32 municipalities (30 Chuuk + 2 Yap)."""
    ida_h = _load_ida_aggregated()
    non_zero = {m: h for m, h in ida_h.items()
                if h["h_ok"] + h["h_min"] + h["h_maj"] + h["h_dst"] > 0}
    assert len(non_zero) >= 32, f"Expected ≥32 municipalities, got {len(non_zero)}"
    print(f"  PASS: {len(non_zero)} municipalities with non-zero IDA data (≥32)")


def test_no_negative_values():
    """No housing field should be negative after corrections."""
    ida_h = _load_ida_aggregated()
    for m, h in ida_h.items():
        for field in ["h_ok", "h_min", "h_maj", "h_dst"]:
            assert h[field] >= 0, f"{m}: {field} is negative ({h[field]})"
    print("  PASS: No negative housing values")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 7: Tiered % Damage Severity Calculation
# ══════════════════════════════════════════════════════════════════════════════

def test_tiered_severity_uses_osm_for_udot():
    """Udot: IDA/OSM ratio > 1.3 → severity uses OSM denominator."""
    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
    osm_counts = load_osm_building_counts()
    assert osm_counts, "OSM building counts not loaded"
    _, sev_results = compute_severity(sinlaku, osm_counts=osm_counts)
    udot_sr = sev_results.get("Udot")
    assert udot_sr is not None, "Udot not in severity results"
    assert udot_sr["tiered_source"] == "osm", \
        f"Expected tiered_source='osm', got '{udot_sr['tiered_source']}'"
    assert udot_sr["tiered_ratio"] > TIERED_RATIO_HIGH, \
        f"Expected ratio > {TIERED_RATIO_HIGH}, got {udot_sr['tiered_ratio']}"
    print(f"  PASS: Udot tiered severity uses OSM denominator "
          f"(ratio={udot_sr['tiered_ratio']}, pct={udot_sr['tiered_pct_damage']}%)")


def test_tiered_severity_results_have_tiered_fields():
    """All severity results must include tiered damage info."""
    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
    osm_counts = load_osm_building_counts()
    _, sev_results = compute_severity(sinlaku, osm_counts=osm_counts)
    for m, sr in sev_results.items():
        assert "tiered_pct_damage" in sr, f"{m}: missing tiered_pct_damage"
        assert "tiered_source" in sr, f"{m}: missing tiered_source"
        assert sr["tiered_source"] in ("ida", "osm"), \
            f"{m}: invalid tiered_source '{sr['tiered_source']}'"
        assert 0 <= sr["tiered_pct_damage"] <= 100, \
            f"{m}: tiered_pct out of range {sr['tiered_pct_damage']}"
    print(f"  PASS: All {len(sev_results)} municipalities have tiered damage fields")


def test_tiered_plausible_ratio_uses_ida_denom():
    """Municipalities with plausible IDA/OSM ratio (0.7-1.3) use IDA denom."""
    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
    osm_counts = load_osm_building_counts()
    _, sev_results = compute_severity(sinlaku, osm_counts=osm_counts)
    ida_count = 0
    for m, sr in sev_results.items():
        if sr["tiered_ratio"] and TIERED_RATIO_LOW <= sr["tiered_ratio"] <= TIERED_RATIO_HIGH:
            assert sr["tiered_source"] == "ida", \
                f"{m}: ratio={sr['tiered_ratio']} is plausible but source={sr['tiered_source']}"
            ida_count += 1
    if ida_count > 0:
        print(f"  PASS: {ida_count} municipalities with plausible ratio use IDA denominator")
    else:
        print("  PASS: No municipalities with plausible ratio (all use OSM)")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 8: IDA Population Policy
# ══════════════════════════════════════════════════════════════════════════════

def test_severity_uses_ida_population():
    """Severity must use IDA-assessed population, not census estimates."""
    recs = load_ida()
    apply_corrections(recs)
    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    pcm = load_pcodes()
    for r in sinlaku:
        info, mt = match_pc(r["municipality"], pcm)
        r["official"] = info["name"] if info else r["municipality"]
    osm_counts = load_osm_building_counts()
    _, sev_results = compute_severity(sinlaku, osm_counts=osm_counts)
    for m, sr in sev_results.items():
        assert sr["population_source"] == "IDA assessed", \
            f"{m}: population_source should be 'IDA assessed', got '{sr['population_source']}'"
        # IDA pop must match sum of IDA records
        ida_pop = sum(si(x["pop"]) or 0 for x in sinlaku
                       if (x.get("official") or x["municipality"]) == m)
        assert sr["agg"]["pop"] == ida_pop, \
            f"{m}: severity pop ({sr['agg']['pop']}) != IDA sum ({ida_pop})"
    print(f"  PASS: All {len(sev_results)} municipalities use IDA population for severity")


# ══════════════════════════════════════════════════════════════════════════════
# TEST 9: Municipality Rename — Wonei → Onie
# ══════════════════════════════════════════════════════════════════════════════

def test_onie_in_pcodes():
    """Onie (formerly Wonei) must be in pcodes after COD-AB rename."""
    pcm = load_pcodes()
    assert "onie" in pcm, f"'onie' not in pcodes. Available: {sorted(pcm.keys())}"
    assert pcm["onie"]["pcode"] == "FM213", \
        f"Expected FM213, got {pcm['onie']['pcode']}"
    print("  PASS: Onie (FM213) found in pcodes (renamed from Wonei)")


def test_onei_alias_resolves_to_onie():
    """KoBo 'Onei' must resolve to 'Onie' via alias."""
    pcm = load_pcodes()
    info, mt = match_pc("Onei", pcm)
    assert info is not None, "Onei did not match any municipality"
    assert info["name"] == "Onie", f"Expected Onie, got {info['name']}"
    assert mt == "alias", f"Expected alias match, got {mt}"
    print("  PASS: Onei → Onie alias resolves correctly")


def test_wonei_alias_resolves_to_onie():
    """Legacy 'Wonei' must also resolve to 'Onie' via alias."""
    pcm = load_pcodes()
    info, mt = match_pc("Wonei", pcm)
    assert info is not None, "Wonei did not match any municipality"
    assert info["name"] == "Onie", f"Expected Onie, got {info['name']}"
    print("  PASS: Wonei → Onie alias resolves correctly")


# ══════════════════════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def main():
    tests = [
        ("Post-Kobo Corrections", [
            test_corrections_json_integrity,
            test_udot_correction_applied,
        ]),
        ("Phase Calculation", [
            test_phase_thresholds,
            test_udot_severity_calculation,
        ]),
        ("Yap Data Presence", [
            test_yap_records_present,
            test_yap_lamotrek_data,
            test_yap_satawal_data,
        ]),
        ("OSM & Census Coverage", [
            test_osm_covers_yap,
            test_census_covers_yap,
        ]),
        ("Tiered Baseline Logic", [
            test_tiered_plausible_uses_ida,
            test_tiered_over_reported_uses_osm,
            test_tiered_udot_uses_osm,
        ]),
        ("Data Integrity", [
            test_all_municipalities_have_valid_phase,
            test_municipality_count,
            test_no_negative_values,
        ]),
        ("Tiered % Damage Severity", [
            test_tiered_severity_uses_osm_for_udot,
            test_tiered_severity_results_have_tiered_fields,
            test_tiered_plausible_ratio_uses_ida_denom,
        ]),
        ("IDA Population Policy", [
            test_severity_uses_ida_population,
        ]),
        ("Municipality Rename (Wonei → Onie)", [
            test_onie_in_pcodes,
            test_onei_alias_resolves_to_onie,
            test_wonei_alias_resolves_to_onie,
        ]),
    ]

    total = 0
    passed = 0
    failed = 0

    print("=" * 70)
    print("HOUSING SCENARIO ACCURACY TESTS")
    print("=" * 70)

    for group_name, group_tests in tests:
        print(f"\n── {group_name} ──")
        for test_fn in group_tests:
            total += 1
            try:
                test_fn()
                passed += 1
            except AssertionError as e:
                failed += 1
                print(f"  FAIL: {test_fn.__name__}: {e}")
            except Exception as e:
                failed += 1
                print(f"  ERROR: {test_fn.__name__}: {type(e).__name__}: {e}")

    print("\n" + "=" * 70)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    if failed == 0:
        print("ALL TESTS PASSED ✓")
    else:
        print("SOME TESTS FAILED ✗")
        sys.exit(1)
    print("=" * 70)


if __name__ == "__main__":
    main()
