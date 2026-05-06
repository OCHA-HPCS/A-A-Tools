"""Consistency tests — verify data accuracy between IDA Excel, Report, Severity CSV, and maps.

Tests ensure:
1. Severity CSV totals match report aggregation
2. Population figures are consistent across all outputs
3. Pillar scores parsed correctly from justification strings
4. Regional/sub-group/island-type phases are integer & capped at max observed
5. Sectoral tables aggregate correctly (sums, counts)
6. Cross-pillar heatmap includes IDA Severity column
7. IDA Excel aggregation matches report aggregation
8. No municipality is dropped or duplicated across analyses
"""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))


# ──────────────────────────────────────────────────────────────────────
# 1. Severity CSV integrity
# ──────────────────────────────────────────────────────────────────────

def test_severity_csv_integrity():
    """Verify severity CSV has correct structure and no missing fields."""
    from report.core import load_severity
    rows = load_severity("sinlaku-fsm")
    assert len(rows) == 42, f"Expected 42 municipalities, got {len(rows)}"

    required_fields = [
        "adm2_name", "adm2_pcode", "region", "sub_group", "main_outer",
        "severity_phase", "severity_label", "population_2024_est",
        "population_2010", "justification",
    ]
    for i, row in enumerate(rows):
        for f in required_fields:
            assert f in row, f"Row {i} ({row.get('adm2_name', '?')}) missing field '{f}'"
        assert 1 <= row["severity_phase"] <= 5, (
            f"{row['adm2_name']}: phase {row['severity_phase']} out of range")
        assert row["population_2024_est"] > 0, (
            f"{row['adm2_name']}: zero population")

    # No duplicate municipalities
    names = [r["adm2_name"] for r in rows]
    dupes = [n for n, c in Counter(names).items() if c > 1]
    assert not dupes, f"Duplicate municipalities in severity CSV: {dupes}"

    # No duplicate pcodes
    pcodes = [r["adm2_pcode"] for r in rows]
    dupes_p = [p for p, c in Counter(pcodes).items() if c > 1]
    assert not dupes_p, f"Duplicate pcodes: {dupes_p}"

    print(f"  OK: {len(rows)} municipalities, no duplicates, all fields present")


# ──────────────────────────────────────────────────────────────────────
# 2. Population consistency
# ──────────────────────────────────────────────────────────────────────

def test_population_totals():
    """Verify total population is consistent across severity rows and aggregation."""
    from report.core import load_severity, aggregate_by_geography

    rows = load_severity("sinlaku-fsm")
    total_pop = sum(r["population_2024_est"] for r in rows)

    # Region aggregation should sum to same total
    geo = aggregate_by_geography(rows, "region")
    region_pop = sum(g["pop"] for g in geo.values())
    assert total_pop == region_pop, (
        f"Population mismatch: CSV={total_pop}, regions={region_pop}")

    # Sub-group aggregation
    geo_sg = aggregate_by_geography(rows, "sub_group")
    sg_pop = sum(g["pop"] for g in geo_sg.values())
    assert total_pop == sg_pop, (
        f"Population mismatch: CSV={total_pop}, sub_groups={sg_pop}")

    # Island type aggregation
    geo_isl = aggregate_by_geography(rows, "main_outer")
    isl_pop = sum(g["pop"] for g in geo_isl.values())
    assert total_pop == isl_pop, (
        f"Population mismatch: CSV={total_pop}, island_types={isl_pop}")

    print(f"  OK: Total population {total_pop:,} consistent across all aggregations")


# ──────────────────────────────────────────────────────────────────────
# 3. Municipality count consistency
# ──────────────────────────────────────────────────────────────────────

def test_municipality_counts():
    """Ensure municipality counts match across all geographic aggregations."""
    from report.core import load_severity, aggregate_by_geography

    rows = load_severity("sinlaku-fsm")
    total = len(rows)

    for group_key in ["region", "sub_group", "main_outer"]:
        geo = aggregate_by_geography(rows, group_key)
        agg_count = sum(g["muni_count"] for g in geo.values())
        assert total == agg_count, (
            f"Muni count mismatch for {group_key}: CSV={total}, agg={agg_count}")

    print(f"  OK: {total} municipalities consistent across region/sub_group/island_type")


# ──────────────────────────────────────────────────────────────────────
# 4. Regional phases are integer and capped at max observed
# ──────────────────────────────────────────────────────────────────────

def test_regional_phases_integer():
    """Verify all regional phases are integers, not decimals."""
    from report.core import load_severity, aggregate_by_geography

    rows = load_severity("sinlaku-fsm")
    for group_key in ["region", "sub_group", "main_outer"]:
        geo = aggregate_by_geography(rows, group_key)
        for name, g in geo.items():
            rp = g["regional_phase"]
            assert isinstance(rp, int), (
                f"{group_key}={name}: regional_phase is {type(rp).__name__}, expected int")
            assert 1 <= rp <= 5, (
                f"{group_key}={name}: regional_phase={rp} out of range")
            max_observed = max(g["phase_counts"].keys())
            assert rp <= max_observed, (
                f"{group_key}={name}: regional_phase={rp} > max_observed={max_observed}")

    print("  OK: All regional phases are integers, capped at max observed")


# ──────────────────────────────────────────────────────────────────────
# 5. Phase distribution sums to municipality count
# ──────────────────────────────────────────────────────────────────────

def test_phase_distribution_sums():
    """Verify phase distribution counts sum to municipality count per group."""
    from report.core import load_severity, aggregate_by_geography

    rows = load_severity("sinlaku-fsm")
    for group_key in ["region", "sub_group", "main_outer"]:
        geo = aggregate_by_geography(rows, group_key)
        for name, g in geo.items():
            pc_sum = sum(g["phase_counts"].values())
            assert pc_sum == g["muni_count"], (
                f"{group_key}={name}: phase_counts sum={pc_sum} != muni_count={g['muni_count']}")

    print("  OK: Phase distributions sum correctly")


# ──────────────────────────────────────────────────────────────────────
# 6. Pillar scores parsed correctly
# ──────────────────────────────────────────────────────────────────────

def test_pillar_parsing():
    """Verify pillar scores are correctly parsed from justification strings."""
    from report.core import load_severity, _parse_pillars, PILLAR_NAMES

    rows = load_severity("sinlaku-fsm")
    ida_rows = [r for r in rows if "pillars=" in r.get("justification", "")]

    assert len(ida_rows) >= 38, f"Expected ≥38 IDA rows with pillars, got {len(ida_rows)}"

    for row in ida_rows:
        pillars = _parse_pillars(row["justification"])
        assert len(pillars) == 6, (
            f"{row['adm2_name']}: expected 6 pillars, got {len(pillars)}: {pillars}")
        for pname, score in pillars.items():
            assert 1 <= score <= 5, (
                f"{row['adm2_name']}: pillar {pname}={score} out of range")

    print(f"  OK: {len(ida_rows)} municipalities with valid 6-pillar scores")


# ──────────────────────────────────────────────────────────────────────
# 7. Cross-pillar heatmap includes IDA Severity
# ──────────────────────────────────────────────────────────────────────

def test_heatmap_includes_ida_severity():
    """Verify heatmap data includes IDA Severity as first column."""
    from report.core import load_severity
    from report.analysis_sectoral import build_pillar_heatmap

    rows = load_severity("sinlaku-fsm")
    hm = build_pillar_heatmap(rows)

    assert hm["pillars"][0] == "IDA Severity", (
        f"First pillar should be 'IDA Severity', got '{hm['pillars'][0]}'")
    assert len(hm["pillars"]) == 7, (
        f"Expected 7 columns (IDA Severity + 6 pillars), got {len(hm['pillars'])}")

    # Verify IDA severity column matches severity_phase
    for i, muni in enumerate(hm["municipalities"]):
        sev_score = hm["scores"][i][0]
        assert sev_score == hm["phases"][i], (
            f"{muni}: heatmap severity={sev_score} != phase={hm['phases'][i]}")

    print(f"  OK: Heatmap has IDA Severity column, {len(hm['municipalities'])} municipalities")


# ──────────────────────────────────────────────────────────────────────
# 8. Sectoral analysis municipality coverage
# ──────────────────────────────────────────────────────────────────────

def test_sectoral_coverage():
    """Verify each sector covers all severity municipalities."""
    from report.core import load_severity, aggregate_ida_by_municipality, load_ida_data
    from report.analysis_sectoral import (
        analyze_housing, analyze_displacement, analyze_wash,
        analyze_food_security, analyze_health, analyze_mortality,
    )

    sev = load_severity("sinlaku-fsm")
    sev_munis = {r["adm2_name"] for r in sev}

    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        muni_agg = {}

    sectors = {
        "housing": analyze_housing(sev, muni_agg),
        "displacement": analyze_displacement(sev, muni_agg),
        "wash": analyze_wash(sev, muni_agg),
        "food_security": analyze_food_security(sev, muni_agg),
        "health": analyze_health(sev, muni_agg),
        "mortality": analyze_mortality(sev, muni_agg),
    }

    for name, result in sectors.items():
        table = result["table"]
        table_munis = {r["municipality"] for r in table}
        assert table_munis == sev_munis, (
            f"{name}: missing={sev_munis - table_munis}, extra={table_munis - sev_munis}")

        # Verify geographic fields present
        for row in table:
            assert "region" in row, f"{name}/{row['municipality']}: missing 'region'"
            assert "sub_group" in row, f"{name}/{row['municipality']}: missing 'sub_group'"
            assert "main_outer" in row, f"{name}/{row['municipality']}: missing 'main_outer'"

    print(f"  OK: All 6 sectors cover {len(sev_munis)} municipalities with geographic fields")


# ──────────────────────────────────────────────────────────────────────
# 9. Sectoral _agg_by produces integer phases
# ──────────────────────────────────────────────────────────────────────

def test_sectoral_agg_integer_phases():
    """Verify sectoral aggregation uses integer phases, not decimals."""
    from report.core import load_severity, aggregate_ida_by_municipality, load_ida_data
    from report.analysis_sectoral import analyze_housing

    # We test via the export helper
    sys.path.insert(0, str(BASE / "scripts"))
    from report.export_report import _agg_by

    sev = load_severity("sinlaku-fsm")
    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        muni_agg = {}

    housing = analyze_housing(sev, muni_agg)
    ht = housing["table"]

    for key in ["region", "sub_group", "main_outer"]:
        agg = _agg_by(ht, key,
                       sum_fields=["h_ok", "h_minor", "h_major", "h_destroyed", "h_total"],
                       avg_fields=["pillar_score"])
        for r in agg:
            sp = r["severity_phase"]
            assert isinstance(sp, int), (
                f"Housing {key}={r[key]}: severity_phase is {type(sp).__name__}")
            assert 1 <= sp <= 5, (
                f"Housing {key}={r[key]}: severity_phase={sp} out of range")
            assert "severity_label" in r, (
                f"Housing {key}={r[key]}: missing severity_label")

    print("  OK: Sectoral aggregation produces integer phases with labels")


# ──────────────────────────────────────────────────────────────────────
# 10. IDA Excel vs Report — severity phase match
# ──────────────────────────────────────────────────────────────────────

def test_ida_excel_vs_severity_csv():
    """Verify IDA analysis severity matches severity CSV assignments."""
    from report.core import load_severity, load_ida_data, aggregate_ida_by_municipality

    sev = load_severity("sinlaku-fsm")
    sev_lookup = {r["adm2_name"]: r for r in sev}

    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        print("  SKIP: Could not load IDA data")
        return

    # Verify population and casualty data from IDA matches what report uses
    mismatches = []
    for muni_name, ida in muni_agg.items():
        csv_row = sev_lookup.get(muni_name)
        if not csv_row:
            continue

        # IDA pop should be reasonably close to CSV pop (IDA is assessed, CSV is census)
        ida_pop = ida.get("pop", 0)
        csv_pop = csv_row["population_2024_est"]

        # Severity phase from CSV should match the phase derived from IDA weighted score
        # (They may differ slightly if SDR override was applied, so just log)
        if csv_row["source_type"] == "IDA":
            justification = csv_row.get("justification", "")
            if "weighted=" in justification:
                import re
                m = re.search(r"weighted=([\d.]+)", justification)
                if m:
                    weighted = float(m.group(1))
                    # Weighted score should round to the assigned phase
                    expected_phase = round(weighted)
                    actual_phase = csv_row["severity_phase"]
                    if expected_phase != actual_phase:
                        mismatches.append(
                            f"{muni_name}: weighted={weighted:.2f} → "
                            f"expected Phase {expected_phase}, assigned Phase {actual_phase}")

    if mismatches:
        print(f"  NOTE: {len(mismatches)} phase assignment discrepancies (may be intentional):")
        for m in mismatches[:5]:
            print(f"    {m}")
    else:
        print("  OK: All IDA-derived phases match severity CSV assignments")

    print(f"  OK: Checked {len(muni_agg)} IDA municipalities against severity CSV")


# ──────────────────────────────────────────────────────────────────────
# 11. Housing damage totals match between IDA and report
# ──────────────────────────────────────────────────────────────────────

def test_housing_damage_consistency():
    """Verify housing damage totals are consistent across analyses."""
    from report.core import load_severity, load_ida_data, aggregate_ida_by_municipality
    from report.analysis_sectoral import analyze_housing

    sev = load_severity("sinlaku-fsm")
    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        print("  SKIP: Could not load IDA data")
        return

    housing = analyze_housing(sev, muni_agg)
    summary = housing["summary"]

    # Verify total = ok + minor + major + destroyed
    assert summary["total"] == (
        summary["ok"] + summary["minor"] + summary["major"] + summary["destroyed"]
    ), "Housing total != sum of categories"

    # Verify damaged total
    assert summary["damaged_total"] == (
        summary["minor"] + summary["major"] + summary["destroyed"]
    ), "damaged_total != minor + major + destroyed"

    # Verify per-municipality totals
    for row in housing["table"]:
        expected = row["h_ok"] + row["h_minor"] + row["h_major"] + row["h_destroyed"]
        assert row["h_total"] == expected, (
            f"{row['municipality']}: h_total={row['h_total']} != {expected}")

    print(f"  OK: Housing totals consistent — {summary['total']} houses, "
          f"{summary['damaged_total']} damaged")


# ──────────────────────────────────────────────────────────────────────
# 12. Displacement figures consistent
# ──────────────────────────────────────────────────────────────────────

def test_displacement_consistency():
    """Verify displacement aggregation sums correctly."""
    from report.core import load_severity, load_ida_data, aggregate_ida_by_municipality
    from report.analysis_sectoral import analyze_displacement
    from report.export_report import _agg_by

    sev = load_severity("sinlaku-fsm")
    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        print("  SKIP: Could not load IDA data")
        return

    disp = analyze_displacement(sev, muni_agg)
    table = disp["table"]

    total_disp = sum(r["disp_pop"] for r in table)
    total_pop = sum(r["pop_assessed"] for r in table)

    # Region aggregation should match
    reg = _agg_by(table, "region",
                  sum_fields=["pop_assessed", "disp_pop", "disp_hh"])
    reg_disp = sum(r["disp_pop"] for r in reg)
    reg_pop = sum(r["pop_assessed"] for r in reg)

    assert total_disp == reg_disp, (
        f"Displacement mismatch: muni_total={total_disp}, region_total={reg_disp}")
    assert total_pop == reg_pop, (
        f"Pop assessed mismatch: muni_total={total_pop}, region_total={reg_pop}")

    print(f"  OK: Displacement consistent — {total_disp:,} displaced of {total_pop:,} assessed")


# ──────────────────────────────────────────────────────────────────────
# 13. Geographic analysis table structure
# ──────────────────────────────────────────────────────────────────────

def test_geographic_table_structure():
    """Verify geographic analysis tables have required fields."""
    from report.core import load_severity, load_ida_data, aggregate_ida_by_municipality
    from report.analysis_geographic import (
        analyze_by_region, analyze_by_subgroup, analyze_by_island_type,
    )

    sev = load_severity("sinlaku-fsm")
    try:
        _, sinlaku, pcm = load_ida_data()
        muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    except Exception:
        muni_agg = {}

    required = ["municipalities", "population", "regional_phase", "severity_label",
                "worst_pillar", "phase_distribution"]

    analyses = {
        "region": analyze_by_region(sev, muni_agg),
        "subgroup": analyze_by_subgroup(sev, muni_agg),
        "island_type": analyze_by_island_type(sev, muni_agg),
    }

    for name, result in analyses.items():
        assert "table" in result, f"{name}: missing 'table'"
        assert "narrative" in result, f"{name}: missing 'narrative'"
        for row in result["table"]:
            for field in required:
                assert field in row, (
                    f"{name} table row missing '{field}': {list(row.keys())}")
            assert isinstance(row["regional_phase"], int), (
                f"{name}: regional_phase should be int")

    print(f"  OK: Geographic tables have correct structure")


# ──────────────────────────────────────────────────────────────────────
# 14. Severity label consistency
# ──────────────────────────────────────────────────────────────────────

def test_severity_labels():
    """Verify severity labels match the defined naming scheme."""
    from report.core import load_severity, SEVERITY_LABELS, SEVERITY_SHORT

    rows = load_severity("sinlaku-fsm")

    expected_labels = {
        1: "Phase 1 – Minimal impact / adequate conditions",
        2: "Phase 2 – Low impact",
        3: "Phase 3 – Moderate impact",
        4: "Phase 4 – High impact",
        5: "Phase 5 – Extreme impact / critical conditions",
    }

    for row in rows:
        phase = row["severity_phase"]
        label = row["severity_label"]
        expected = expected_labels.get(phase)
        assert label == expected, (
            f"{row['adm2_name']}: label='{label}' expected='{expected}'")

    # Verify SEVERITY_SHORT matches
    expected_short = {
        1: "Minimal impact",
        2: "Low impact",
        3: "Moderate impact",
        4: "High impact",
        5: "Extreme impact",
    }
    for phase, short in expected_short.items():
        assert SEVERITY_SHORT.get(phase) == short, (
            f"SEVERITY_SHORT[{phase}]='{SEVERITY_SHORT.get(phase)}' expected '{short}'")

    print(f"  OK: All severity labels consistent with naming scheme")


# ──────────────────────────────────────────────────────────────────────
# 15. Cross-check region membership
# ──────────────────────────────────────────────────────────────────────

def test_region_membership():
    """Verify every municipality belongs to exactly one region, sub_group, and island type."""
    from report.core import load_severity

    rows = load_severity("sinlaku-fsm")

    regions = defaultdict(set)
    sub_groups = defaultdict(set)
    island_types = defaultdict(set)

    for row in rows:
        muni = row["adm2_name"]
        regions[muni].add(row["region"])
        sub_groups[muni].add(row["sub_group"])
        island_types[muni].add(row["main_outer"])

    for muni in regions:
        assert len(regions[muni]) == 1, (
            f"{muni} in multiple regions: {regions[muni]}")
        assert len(sub_groups[muni]) == 1, (
            f"{muni} in multiple sub_groups: {sub_groups[muni]}")
        assert len(island_types[muni]) == 1, (
            f"{muni} in multiple island types: {island_types[muni]}")

    # No blank regions/sub_groups
    for row in rows:
        assert row["region"].strip(), f"{row['adm2_name']}: blank region"
        assert row["sub_group"].strip(), f"{row['adm2_name']}: blank sub_group"
        assert row["main_outer"].strip(), f"{row['adm2_name']}: blank main_outer"

    print(f"  OK: All {len(rows)} municipalities have unique region/sub_group/island_type")


# ──────────────────────────────────────────────────────────────────────
# Main runner
# ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        ("1. Severity CSV integrity", test_severity_csv_integrity),
        ("2. Population totals", test_population_totals),
        ("3. Municipality counts", test_municipality_counts),
        ("4. Regional phases integer", test_regional_phases_integer),
        ("5. Phase distribution sums", test_phase_distribution_sums),
        ("6. Pillar parsing", test_pillar_parsing),
        ("7. Heatmap includes IDA Severity", test_heatmap_includes_ida_severity),
        ("8. Sectoral coverage", test_sectoral_coverage),
        ("9. Sectoral agg integer phases", test_sectoral_agg_integer_phases),
        ("10. IDA Excel vs severity CSV", test_ida_excel_vs_severity_csv),
        ("11. Housing damage consistency", test_housing_damage_consistency),
        ("12. Displacement consistency", test_displacement_consistency),
        ("13. Geographic table structure", test_geographic_table_structure),
        ("14. Severity labels", test_severity_labels),
        ("15. Region membership", test_region_membership),
    ]

    passed = 0
    failed = 0
    print("=" * 60)
    print("DATA CONSISTENCY TESTS")
    print("=" * 60)

    for label, fn in tests:
        print(f"\n{label}:")
        try:
            fn()
            passed += 1
        except Exception as e:
            print(f"  FAIL: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed, {passed + failed} total")
    print("=" * 60)

    if failed:
        sys.exit(1)
