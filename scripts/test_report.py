"""Test the report module — verify analysis and chart generation."""

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))


def test_load_severity():
    from report.core import load_severity
    rows = load_severity("sinlaku-fsm")
    assert len(rows) > 0, "No severity rows loaded"
    assert rows[0]["severity_phase"] > 0
    assert rows[0]["population_2024_est"] > 0
    print(f"  severity: {len(rows)} rows OK")


def test_geographic_analysis():
    from report.core import load_severity, aggregate_ida_by_municipality
    from report.analysis_geographic import (
        analyze_by_region, analyze_by_subgroup, analyze_by_island_type,
    )
    severity = load_severity("sinlaku-fsm")
    # Use empty muni_agg for unit test
    muni_agg = {}

    region = analyze_by_region(severity, muni_agg)
    assert "table" in region
    assert "narrative" in region
    assert len(region["table"]) > 0, "No region results"
    print(f"  regions: {len(region['table'])} groups")

    subgroup = analyze_by_subgroup(severity, muni_agg)
    assert len(subgroup["table"]) > 0
    print(f"  sub-groups: {len(subgroup['table'])} groups")

    island = analyze_by_island_type(severity, muni_agg)
    assert len(island["table"]) > 0
    print(f"  island types: {len(island['table'])} groups")


def test_sectoral_analysis():
    from report.core import load_severity
    from report.analysis_sectoral import (
        analyze_housing, analyze_displacement, analyze_wash,
        analyze_food_security, analyze_health, build_pillar_heatmap,
    )
    severity = load_severity("sinlaku-fsm")
    muni_agg = {}

    housing = analyze_housing(severity, muni_agg)
    assert "table" in housing
    print(f"  housing: {len(housing['table'])} rows")

    disp = analyze_displacement(severity, muni_agg)
    assert "table" in disp
    print(f"  displacement: {len(disp['table'])} rows")

    wash = analyze_wash(severity, muni_agg)
    assert "table" in wash
    print(f"  wash: {len(wash['table'])} rows")

    food = analyze_food_security(severity, muni_agg)
    assert "table" in food
    print(f"  food: {len(food['table'])} rows")

    health = analyze_health(severity, muni_agg)
    assert "table" in health
    print(f"  health: {len(health['table'])} rows")

    heatmap = build_pillar_heatmap(severity)
    assert len(heatmap["municipalities"]) > 0
    print(f"  heatmap: {len(heatmap['municipalities'])} munis x {len(heatmap['pillars'])} pillars")


def test_chart_generation():
    from report.core import load_severity
    from report.analysis_geographic import analyze_by_region
    from report.analysis_sectoral import build_pillar_heatmap
    from report.charts import (
        chart_severity_by_geography, chart_severity_distribution,
        chart_pillar_heatmap,
    )

    severity = load_severity("sinlaku-fsm")
    region = analyze_by_region(severity, {})
    output_dir = BASE / "output" / "sinlaku-fsm"

    path = chart_severity_distribution(severity, output_dir)
    assert path and Path(path).exists(), "severity distribution chart failed"
    print(f"  severity_distribution: OK")

    path = chart_severity_by_geography(region["chart_data"], "Region", output_dir)
    assert path and Path(path).exists(), "region severity chart failed"
    print(f"  severity_by_region: OK")

    heatmap = build_pillar_heatmap(severity)
    path = chart_pillar_heatmap(heatmap, output_dir)
    assert path and Path(path).exists(), "pillar heatmap failed"
    print(f"  pillar_heatmap: OK")


if __name__ == "__main__":
    print("Testing report module...\n")

    print("1. Load severity:")
    test_load_severity()

    print("\n2. Geographic analysis:")
    test_geographic_analysis()

    print("\n3. Sectoral analysis:")
    test_sectoral_analysis()

    print("\n4. Chart generation:")
    test_chart_generation()

    print("\nAll tests passed!")
