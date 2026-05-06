"""Generate analytical report — Sinlaku/Chuuk IDA + satellite + SDR.

Usage:
    python scripts/generate_report.py                   # DOCX only
    python scripts/generate_report.py --pdf              # DOCX + PDF
    python scripts/generate_report.py --event sinlaku-fsm

Orchestrates data loading, analysis, chart generation, and export into
a single analytical report with geographic/sectoral breakdowns and
satellite triangulation.

Output:
    output/{event}/reports/IDA_Analysis_Report_{timestamp}.docx
    output/{event}/reports/IDA_Analysis_Report_{timestamp}.pdf  (if --pdf)
"""

import argparse
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

from report.core import (
    load_event_config, load_severity, load_ida_data, load_satellite_data,
    load_sdr_context, aggregate_ida_by_municipality, compute_totals,
    compute_data_collection_range, TIMESTAMP,
)
from report.analysis_geographic import (
    analyze_by_region, analyze_by_subgroup, analyze_by_island_type,
    build_municipality_table, build_triangulation_summary,
)
from report.analysis_sectoral import (
    analyze_housing, analyze_displacement, analyze_wash,
    analyze_food_security, analyze_health, analyze_mortality,
    build_pillar_heatmap,
)
from report.analysis_questionnaire import (
    analyze_q1_access, analyze_q2_comms, analyze_q3_demographics,
    analyze_q4_wash, analyze_q5_infrastructure, analyze_q6_shelter,
    analyze_q7_agriculture, analyze_q8_education, analyze_q9_health,
    analyze_q10_environment, analyze_q11_security, analyze_q12_coping,
)
from report.charts import (
    chart_severity_by_geography, chart_housing_stacked, chart_housing_pie,
    chart_displacement, chart_pillar_heatmap, chart_pillar_comparison,
    chart_triangulation, chart_severity_distribution,
    chart_food_duration, chart_health_casualties,
    chart_wash_water_safety, chart_wash_sources, chart_wash_damage,
    chart_pillar_heatmap_grouped,
    chart_q_access, chart_q_comms, chart_q_demographics,
    chart_q_infrastructure, chart_q_shelter, chart_q_agriculture,
    chart_q_education, chart_q_health, chart_q_security, chart_q_coping,
)
from report.export_report import build_report, export_pdf


# ── Region-level chart data aggregators ──

def _agg_chart_housing_by_region(table):
    """Aggregate housing chart data from municipality to region."""
    from collections import defaultdict
    groups = defaultdict(lambda: {"minor": 0, "major": 0, "destroyed": 0})
    for r in table:
        if r["h_total"] == 0:
            continue
        g = groups[r["region"]]
        g["minor"] += r["h_minor"]
        g["major"] += r["h_major"]
        g["destroyed"] += r["h_destroyed"]
    labels = sorted(groups.keys())
    return {
        "labels": labels,
        "minor": [groups[k]["minor"] for k in labels],
        "major": [groups[k]["major"] for k in labels],
        "destroyed": [groups[k]["destroyed"] for k in labels],
        "title": "Housing Damage by Region",
        "suffix": "_region",
    }


def _agg_chart_disp_by_region(table):
    """Aggregate displacement chart data to region."""
    from collections import defaultdict
    groups = defaultdict(lambda: {"displaced": 0, "remaining": 0})
    for r in table:
        if r["pop_assessed"] == 0:
            continue
        g = groups[r["region"]]
        g["displaced"] += r["disp_pop"]
        g["remaining"] += r["pop_assessed"] - r["disp_pop"]
    labels = sorted(groups.keys())
    return {
        "labels": labels,
        "displaced": [groups[k]["displaced"] for k in labels],
        "remaining": [groups[k]["remaining"] for k in labels],
        "title": "Displacement by Region",
        "suffix": "_region",
    }


def _agg_chart_health_by_region(table):
    """Aggregate health casualties chart data to region."""
    from collections import defaultdict
    groups = defaultdict(lambda: {"dead": 0, "injured": 0, "missing": 0})
    for r in table:
        if r["pop_assessed"] == 0:
            continue
        g = groups[r["region"]]
        g["dead"] += r["dead"]
        g["injured"] += r["injured"]
        g["missing"] += r["missing"]
    labels = sorted(groups.keys())
    return {
        "labels": labels,
        "dead": [groups[k]["dead"] for k in labels],
        "injured": [groups[k]["injured"] for k in labels],
        "missing": [groups[k]["missing"] for k in labels],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate analytical report")
    parser.add_argument("--event", default="sinlaku-fsm",
                        help="Event slug from events.json")
    parser.add_argument("--pdf", action="store_true",
                        help="Also generate PDF version")
    args = parser.parse_args()

    t0 = time.time()
    event_slug = args.event

    # ── 1. Load data ──
    print(f"[1/6] Loading data for {event_slug}...")
    event_config = load_event_config(event_slug)
    severity_rows = load_severity(event_slug)
    print(f"  Severity: {len(severity_rows)} municipalities")

    recs, sinlaku, pcm = load_ida_data()
    print(f"  IDA: {len(sinlaku)} Sinlaku records")

    cop_summary, cop_agg, wfp_agg = load_satellite_data()
    print(f"  Satellite: Copernicus={len(cop_agg)} munis, WFP={len(wfp_agg)} munis")

    sdr_context = load_sdr_context(event_slug)
    print(f"  SDR: {len(sdr_context)} situation reports")

    # ── 2. Aggregate IDA data ──
    print(f"[2/7] Aggregating IDA data...")
    muni_agg = aggregate_ida_by_municipality(sinlaku, pcm)
    totals = compute_totals(muni_agg)
    date_earliest, date_latest = compute_data_collection_range(sinlaku)
    print(f"  {len(muni_agg)} municipalities, {totals['records']} records")
    print(f"  Pop assessed: {totals['pop']:,}, Dead: {totals['dead']}, "
          f"Displaced: {totals['disp_pop']:,}")
    print(f"  Data collection: {date_earliest} to {date_latest}")

    # ── 3. Run analyses ──
    print(f"[3/7] Running geographic & sectoral analyses...")
    analyses = {}

    # Geographic
    analyses["by_region"] = analyze_by_region(
        severity_rows, muni_agg, cop_agg, wfp_agg)
    analyses["by_subgroup"] = analyze_by_subgroup(
        severity_rows, muni_agg, cop_agg, wfp_agg)
    analyses["by_island_type"] = analyze_by_island_type(
        severity_rows, muni_agg, cop_agg, wfp_agg)
    analyses["municipality_table"] = build_municipality_table(
        severity_rows, muni_agg, cop_agg, wfp_agg)
    analyses["triangulation"] = build_triangulation_summary(
        severity_rows, muni_agg, cop_agg, wfp_agg)

    # Sectoral
    analyses["housing"] = analyze_housing(
        severity_rows, muni_agg, cop_agg, wfp_agg)
    analyses["displacement"] = analyze_displacement(severity_rows, muni_agg)
    analyses["wash"] = analyze_wash(severity_rows, muni_agg)
    analyses["food_security"] = analyze_food_security(severity_rows, muni_agg)
    analyses["health"] = analyze_health(severity_rows, muni_agg)
    analyses["mortality"] = analyze_mortality(severity_rows, muni_agg)
    analyses["pillar_heatmap"] = build_pillar_heatmap(severity_rows)

    # Question-by-question analysis
    print(f"  Running question-by-question analysis...")
    analyses["q1_access"] = analyze_q1_access(sinlaku, pcm)
    analyses["q2_comms"] = analyze_q2_comms(sinlaku, pcm)
    analyses["q3_demographics"] = analyze_q3_demographics(sinlaku, pcm)
    analyses["q4_wash"] = analyze_q4_wash(sinlaku, pcm)
    analyses["q5_infrastructure"] = analyze_q5_infrastructure(sinlaku, pcm)
    analyses["q6_shelter"] = analyze_q6_shelter(sinlaku, pcm)
    analyses["q7_agriculture"] = analyze_q7_agriculture(sinlaku, pcm)
    analyses["q8_education"] = analyze_q8_education(sinlaku, pcm)
    analyses["q9_health"] = analyze_q9_health(sinlaku, pcm)
    analyses["q10_environment"] = analyze_q10_environment(sinlaku, pcm)
    analyses["q11_security"] = analyze_q11_security(sinlaku, pcm)
    analyses["q12_coping"] = analyze_q12_coping(sinlaku, pcm)
    print(f"  12 questionnaire sections analysed")

    print(f"  Regions: {len(analyses['by_region'].get('table', []))}")
    print(f"  Sub-groups: {len(analyses['by_subgroup'].get('table', []))}")
    print(f"  Island types: {len(analyses['by_island_type'].get('table', []))}")
    print(f"  Triangulation rows: {len(analyses['triangulation'])}")

    # Affected population (Central scenario)
    from ida.sheet_affected_pop import compute_affected_pop
    # Build pcm-compatible dict for affected pop computation
    _pcm_for_aff = {}
    for row in severity_rows:
        nm = row.get("adm2_name", "").strip().lower()
        _pcm_for_aff[nm] = {
            "pcode": row.get("adm2_pcode", ""),
            "name": row.get("adm2_name", ""),
            "phase": row.get("severity_phase", 1),
            "pop24": row.get("population_2024_est", 0),
            "pop23": row.get("population_2023_census", 0),
            "region": row.get("region", ""),
            "sub_group": row.get("sub_group", ""),
            "main_outer": row.get("main_outer", ""),
        }
    # muni_agg needs h_min/h_maj/h_dst/hh/pop/disp keys
    _muni_agg_for_aff = {}
    for m, a in muni_agg.items():
        _muni_agg_for_aff[m] = {
            "h_min": a.get("h_minor", 0),
            "h_maj": a.get("h_major", 0),
            "h_dst": a.get("h_destroyed", 0),
            "hh": a.get("hh", 0),
            "pop": a.get("pop", 0),
            "disp": a.get("disp_pop", 0),
        }
    aff_pop_results, aff_pop_total = compute_affected_pop(
        _pcm_for_aff, _muni_agg_for_aff)
    analyses["affected_pop"] = {
        "results": aff_pop_results,
        "total": aff_pop_total,
    }
    print(f"  Affected population (Central): {aff_pop_total:,}")

    # ── 4. Generate charts ──
    print(f"[4/7] Generating charts...")
    output_dir = BASE / "output" / event_slug
    charts = {}

    charts["severity_distribution"] = chart_severity_distribution(
        severity_rows, output_dir)

    # Geographic severity bars
    for key, label in [("by_region", "Region"),
                       ("by_subgroup", "Sub-group"),
                       ("by_island_type", "Island Type")]:
        cd = analyses[key].get("chart_data", {})
        slug = label.lower().replace(" ", "_").replace("/", "_")
        charts[f"severity_by_{slug}"] = chart_severity_by_geography(
            cd, label, output_dir)
        charts[f"pillar_comparison_{slug}"] = chart_pillar_comparison(
            cd, label, output_dir)

    # Sectoral charts — aggregate to region level
    housing_cd = analyses["housing"].get("chart_data", {})
    housing_table = analyses["housing"].get("table", [])
    charts["housing_stacked"] = chart_housing_stacked(
        _agg_chart_housing_by_region(housing_table), output_dir)
    charts["housing_pie"] = chart_housing_pie(
        housing_cd.get("pie_data", {}), output_dir)

    disp_table = analyses["displacement"].get("table", [])
    charts["displacement"] = chart_displacement(
        _agg_chart_disp_by_region(disp_table), output_dir)

    food_cd = analyses["food_security"].get("chart_data", {})
    charts["food_duration"] = chart_food_duration(
        food_cd.get("food_duration_dist", {}), output_dir)

    health_table = analyses["health"].get("table", [])
    charts["health_casualties"] = chart_health_casualties(
        _agg_chart_health_by_region(health_table), output_dir)

    charts["pillar_heatmap"] = chart_pillar_heatmap(
        analyses["pillar_heatmap"], output_dir)

    charts["triangulation"] = chart_triangulation(
        analyses["triangulation"], output_dir)

    # WASH charts
    q4 = analyses.get("q4_wash", {})
    q4_extras = q4.get("extras", {})
    charts["wash_water_safety"] = chart_wash_water_safety(
        q4_extras.get("water_safety", {}), output_dir)

    # WASH sources by region
    q4_region = q4.get("levels", {}).get("region", [])
    if q4_region:
        wash_source_data = {
            "labels": [r["name"] for r in q4_region],
            "source_types": {
                "Shallow Well": [r.get("ws_shallow", 0) for r in q4_region],
                "Deep Well": [r.get("ws_deep", 0) for r in q4_region],
                "River": [r.get("ws_river", 0) for r in q4_region],
                "Piped": [r.get("ws_piped", 0) for r in q4_region],
                "Tank": [r.get("ws_tank", 0) for r in q4_region],
            },
        }
        charts["wash_sources"] = chart_wash_sources(wash_source_data, output_dir)

    # WASH damage by type
    q4_muni = q4.get("levels", {}).get("municipality", [])
    if q4_muni:
        infra_types = [
            ("Shallow Well", "sw"), ("Deep Well", "dw"), ("River", "rw"),
            ("Piped", "pw"), ("Tank", "tk"),
        ]
        wash_damage_data = {"types": []}
        for label, prefix in infra_types:
            ok = sum(r.get(f"{prefix}_ok", 0) for r in q4_muni)
            minor = sum(r.get(f"{prefix}_minor", 0) for r in q4_muni)
            major = sum(r.get(f"{prefix}_major", 0) for r in q4_muni)
            destroyed = sum(r.get(f"{prefix}_destroyed", 0) for r in q4_muni)
            if ok + minor + major + destroyed > 0:
                wash_damage_data["types"].append({
                    "label": label, "ok": ok, "minor": minor,
                    "major": major, "destroyed": destroyed,
                })
        charts["wash_damage"] = chart_wash_damage(wash_damage_data, output_dir)

    # Pillar heatmap by region and sub-group
    hm = analyses.get("pillar_heatmap", {})
    pillars = hm.get("pillars", [])
    if pillars and severity_rows:
        from collections import defaultdict
        for group_field, chart_key, group_label in [
            ("region", "pillar_heatmap_region", "Region"),
            ("sub_group", "pillar_heatmap_sub_group", "Sub-group"),
        ]:
            group_scores = defaultdict(lambda: {p: [] for p in pillars})
            for row in severity_rows:
                g = row.get(group_field, "Unknown") or "Unknown"
                for p in pillars:
                    val = row.get(f"{p.lower()}_score", 0)
                    if val:
                        group_scores[g][p].append(val)
            groups = sorted(group_scores.keys())
            scores = []
            for g in groups:
                row_scores = []
                for p in pillars:
                    vals = group_scores[g][p]
                    row_scores.append(round(sum(vals) / len(vals), 1) if vals else 0)
                scores.append(row_scores)
            charts[chart_key] = chart_pillar_heatmap_grouped(
                {"groups": groups, "pillars": pillars, "scores": scores},
                group_label, output_dir)

    # Questionnaire section charts
    charts["q_access"] = chart_q_access(analyses.get("q1_access", {}), output_dir)
    charts["q_comms"] = chart_q_comms(analyses.get("q2_comms", {}), output_dir)
    charts["q_demographics"] = chart_q_demographics(
        analyses.get("q3_demographics", {}), output_dir)
    charts["q_infrastructure"] = chart_q_infrastructure(
        analyses.get("q5_infrastructure", {}), output_dir)
    charts["q_shelter"] = chart_q_shelter(
        analyses.get("q6_shelter", {}), output_dir)
    charts["q_agriculture"] = chart_q_agriculture(
        analyses.get("q7_agriculture", {}), output_dir)
    charts["q_education"] = chart_q_education(
        analyses.get("q8_education", {}), output_dir)
    charts["q_health"] = chart_q_health(
        analyses.get("q9_health", {}), output_dir)
    charts["q_security"] = chart_q_security(
        analyses.get("q11_security", {}), output_dir)
    charts["q_coping"] = chart_q_coping(
        analyses.get("q12_coping", {}), output_dir)

    chart_count = sum(1 for v in charts.values() if v)
    print(f"  Generated {chart_count} charts")

    # ── 5. Build DOCX ──
    print(f"[5/7] Building DOCX report...")
    report_dir = output_dir / "reports" / "IDA Analysis Report"
    report_dir.mkdir(parents=True, exist_ok=True)
    docx_path = report_dir / f"Sinlaku_IDA_Analysis_Report_{TIMESTAMP}.docx"

    # Metadata for cover page
    collection_range = (f"{date_earliest} to {date_latest}"
                        if date_earliest != "N/A" else "N/A")
    metadata = {
        "collection_range": collection_range,
    }

    build_report(
        event_config=event_config,
        severity_rows=severity_rows,
        analyses=analyses,
        charts=charts,
        sdr_context=sdr_context,
        output_path=docx_path,
        metadata=metadata,
    )
    print(f"  DOCX: {docx_path}")

    # ── 6. PDF (optional) ──
    if args.pdf:
        print(f"[6/7] Converting to PDF...")
        pdf_path = export_pdf(docx_path)
        if pdf_path:
            print(f"  PDF: {pdf_path}")
        else:
            print(f"  PDF conversion skipped (no converter available)")
    else:
        print(f"[6/7] PDF generation skipped (use --pdf to enable)")

    print(f"[7/7] Done")

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
