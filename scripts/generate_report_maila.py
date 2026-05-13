"""Generate analytical report — TC Maila / Solomon Islands IDA.

Usage:
    python scripts/generate_report_maila.py                    # DOCX only
    python scripts/generate_report_maila.py --pdf              # DOCX + PDF
    python scripts/generate_report_maila.py --event maila-slb

Orchestrates IDA data loading, severity computation, analysis, chart
generation, and export into a single analytical report with
geographic (province/constituency/ward) and sectoral breakdowns.

Output:
    output/{event}/reports/Maila_SLB_IDA_Analysis_Report_{timestamp}.docx
"""

import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

SHAREPOINT_DEFAULT = Path(
    r"C:\Users\Hussain\OneDrive - United Nations\TCMaila-SLB-NeedsAssessment"
)

from report_maila.core import (
    load_event_config, load_ida_data, load_sdr_context,
    build_severity_rows, build_collection_summary,
    aggregate_ida_by_ward, compute_report_totals,
    TIMESTAMP, fmt_num,
)
from report_maila.analysis_geographic import (
    analyze_by_province, analyze_by_constituency, build_ward_table,
)
from report_maila.analysis_sectoral import (
    analyze_housing, analyze_services_access, analyze_food_security,
    analyze_health, analyze_infrastructure, analyze_mortality,
    build_pillar_heatmap,
)
from report_maila.charts import (
    chart_severity_by_geography, chart_severity_distribution,
    chart_pillar_comparison, chart_housing_stacked, chart_housing_pie,
    chart_health_casualties, chart_pillar_heatmap,
    chart_food_garden_damage, chart_infrastructure,
    chart_population_by_ward, chart_records_timeline, chart_records_by_ward,
)
from report_maila.export_report import build_report, export_pdf


# ── Chart data aggregators ──

def _agg_chart_housing_by_province(table):
    """Aggregate housing chart data from ward to province."""
    groups = defaultdict(lambda: {"minor": 0, "moderate": 0,
                                   "significant": 0, "destroyed": 0})
    for r in table:
        if r["houses"] == 0:
            continue
        g = groups[r["province"]]
        g["minor"] += r["h_minor"]
        g["moderate"] += r["h_moderate"]
        g["significant"] += r["h_significant"]
        g["destroyed"] += r["h_destroyed"]
    labels = sorted(groups.keys())
    return {
        "labels": labels,
        "minor": [groups[k]["minor"] for k in labels],
        "moderate": [groups[k]["moderate"] for k in labels],
        "significant": [groups[k]["significant"] for k in labels],
        "destroyed": [groups[k]["destroyed"] for k in labels],
        "title": "Housing Damage by Province",
        "suffix": "_province",
    }


def _agg_chart_health_by_province(table):
    """Aggregate health casualties chart data to province."""
    groups = defaultdict(lambda: {"dead": 0, "injured": 0, "missing": 0})
    for r in table:
        g = groups[r["province"]]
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


def _archive_older_files(sp_folder: Path, archive_folder: Path, prefix: str):
    """Move older files matching prefix to archive, keeping only the latest."""
    import shutil
    matches = sorted(sp_folder.glob(f"{prefix}*"), key=lambda f: f.stat().st_mtime)
    if len(matches) > 1:
        # Keep the most recent, archive the rest
        for f in matches[:-1]:
            dest = archive_folder / f.name
            try:
                shutil.move(str(f), str(dest))
                print(f"  Archived: {f.name}")
            except PermissionError:
                print(f"  Skipped (locked): {f.name}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate analytical report for TC Maila (Solomon Islands)")
    parser.add_argument("--event", default="maila-slb",
                        help="Event slug from events.json")
    parser.add_argument("--pdf", action="store_true",
                        help="Also generate PDF version")
    parser.add_argument("--sharepoint", default=None,
                        help="Copy report to SharePoint-synced folder")
    args = parser.parse_args()

    t0 = time.time()
    event_slug = args.event

    # ── 1. Load data ──
    print(f"[1/6] Loading data for {event_slug}...")
    event_config = load_event_config(event_slug)

    recs, ward_agg, totals, sev_results = load_ida_data()
    print(f"  IDA: {len(recs)} valid records")
    print(f"  Wards: {len(ward_agg)}")
    print(f"  Population assessed: {totals['pop']:,}")
    print(f"  Casualties: Dead={totals['dead']}, Injured={totals['injured']}, "
          f"Missing={totals['missing']}")

    sdr_context = load_sdr_context(event_slug)
    print(f"  SDR: {len(sdr_context)} situation reports")

    # ── 1b. Build collection summary ──
    collection_summary = build_collection_summary(recs, ward_agg, totals)
    print(f"  Collection period: {collection_summary['date_min']} to "
          f"{collection_summary['date_max']}")
    print(f"  Provinces: {collection_summary['total_provinces']}, "
          f"Constituencies: {collection_summary['total_constituencies']}, "
          f"Wards: {collection_summary['total_wards']}")

    # ── 2. Build severity rows ──
    print(f"[2/6] Building severity rows...")
    severity_rows = build_severity_rows(sev_results, ward_agg)
    print(f"  {len(severity_rows)} ward-level severity rows")
    for sr in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        print(f"    {sr['ward']}: Phase {sr['severity_phase']} "
              f"({sr['severity_label']}, conf={sr['confidence']})")

    # ── 3. Aggregate & analyze ──
    print(f"[3/6] Running geographic & sectoral analyses...")
    ward_report_agg = aggregate_ida_by_ward(recs, ward_agg)
    report_totals = compute_report_totals(ward_report_agg)

    analyses = {}

    # Geographic
    analyses["by_province"] = analyze_by_province(severity_rows, ward_report_agg)
    analyses["by_constituency"] = analyze_by_constituency(severity_rows, ward_report_agg)
    analyses["ward_table"] = build_ward_table(severity_rows, ward_report_agg)

    # Sectoral
    analyses["housing"] = analyze_housing(severity_rows, ward_report_agg)
    analyses["services_access"] = analyze_services_access(severity_rows, recs)
    analyses["food_security"] = analyze_food_security(severity_rows, recs)
    analyses["health"] = analyze_health(severity_rows, recs, ward_report_agg)
    analyses["infrastructure"] = analyze_infrastructure(severity_rows, recs)
    analyses["mortality"] = analyze_mortality(severity_rows, ward_report_agg)
    analyses["pillar_heatmap"] = build_pillar_heatmap(severity_rows)

    print(f"  Provinces: {len(analyses['by_province'].get('table', []))}")
    print(f"  Constituencies: {len(analyses['by_constituency'].get('table', []))}")

    # ── 4. Generate charts ──
    print(f"[4/6] Generating charts...")
    output_dir = BASE / "output" / event_slug
    charts = {}

    charts["severity_distribution"] = chart_severity_distribution(
        severity_rows, output_dir)

    # Geographic severity bars
    for key, label in [("by_province", "Province"),
                       ("by_constituency", "Constituency")]:
        cd = analyses[key].get("chart_data", {})
        slug = label.lower()
        charts[f"severity_by_{slug}"] = chart_severity_by_geography(
            cd, label, output_dir)
        charts[f"pillar_comparison_{slug}"] = chart_pillar_comparison(
            cd, label, output_dir)

    # Sectoral charts
    housing_table = analyses["housing"].get("table", [])
    charts["housing_stacked"] = chart_housing_stacked(
        _agg_chart_housing_by_province(housing_table), output_dir)
    charts["housing_pie"] = chart_housing_pie(
        analyses["housing"].get("chart_data", {}).get("pie_data", {}), output_dir)

    health_table = analyses["health"].get("table", [])
    charts["health_casualties"] = chart_health_casualties(
        _agg_chart_health_by_province(health_table), output_dir)

    food_cd = analyses["food_security"].get("chart_data", {})
    charts["food_garden_damage"] = chart_food_garden_damage(
        food_cd.get("garden_damage_dist", {}), output_dir)

    infra_cd = analyses["infrastructure"].get("chart_data", {})
    charts["infrastructure"] = chart_infrastructure(infra_cd, output_dir)

    charts["pillar_heatmap"] = chart_pillar_heatmap(
        analyses["pillar_heatmap"], output_dir)

    # New charts: population, timeline, records by ward
    charts["population_by_ward"] = chart_population_by_ward(
        severity_rows, output_dir)
    charts["records_timeline"] = chart_records_timeline(recs, output_dir)
    charts["records_by_ward"] = chart_records_by_ward(severity_rows, output_dir)

    chart_count = sum(1 for v in charts.values() if v)
    print(f"  Generated {chart_count} charts")

    # ── 4b. Generate maps ──
    print(f"[4b/7] Generating maps...")
    try:
        from generate_maila_analysis_maps import generate_all_maps
        map_paths = generate_all_maps()
    except Exception as exc:
        print(f"  Map generation failed ({exc}); continuing without maps")
        map_paths = {}

    # ── 5. Build DOCX ──
    print(f"[5/7] Building DOCX report...")
    report_dir = output_dir / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    docx_path = report_dir / f"Maila_SLB_IDA_Analysis_Report_{TIMESTAMP}.docx"

    build_report(
        event_config=event_config,
        severity_rows=severity_rows,
        analyses=analyses,
        charts=charts,
        sdr_context=sdr_context,
        output_path=docx_path,
        collection_summary=collection_summary,
        map_paths=map_paths,
    )
    print(f"  DOCX: {docx_path}")

    # ── 6. PDF (optional) ──
    pdf_path = None
    if args.pdf:
        print(f"[6/7] Converting to PDF...")
        pdf_path = export_pdf(docx_path)
        if pdf_path:
            print(f"  PDF: {pdf_path}")
        else:
            print(f"  PDF conversion skipped (no converter available)")
    else:
        print(f"[6/7] PDF generation skipped (use --pdf to enable)")

    # ── Export severity CSV ──
    _export_severity_csv(severity_rows, output_dir)

    # ── Copy to SharePoint ──
    sp = Path(args.sharepoint) if args.sharepoint else SHAREPOINT_DEFAULT
    if sp and sp.exists():
        import shutil
        archive = sp / "archive"
        archive.mkdir(parents=True, exist_ok=True)

        # Archive older report versions only (Excel/GIS handled by analyze_ida_maila)
        _archive_older_files(sp, archive, "Maila_SLB_IDA_Analysis_Report_")

        # Copy new report
        shutil.copy2(docx_path, sp / docx_path.name)
        print(f"  Copied to SharePoint: {docx_path.name}")
        if args.pdf and pdf_path:
            shutil.copy2(pdf_path, sp / pdf_path.name)
            print(f"  Copied to SharePoint: {pdf_path.name}")

        # Copy methodology Word document
        meth_dir = BASE / "data" / "events" / "maila-slb" / "need-assessment"
        for meth_name in ("IDA_Methodology_Solomon.docx",):
            meth_path = meth_dir / meth_name
            if meth_path.exists():
                shutil.copy2(meth_path, sp / meth_name)
                print(f"  Copied to SharePoint: {meth_name}")

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed:.1f}s")


def _export_severity_csv(severity_rows, output_dir):
    """Export severity data to CSV for downstream use."""
    import csv
    sev_dir = BASE / "data" / "events" / "maila-slb" / "severity"
    sev_dir.mkdir(parents=True, exist_ok=True)
    sev_path = sev_dir / "maila_severity.csv"

    fields = [
        "event_name", "event_glide", "adm0_name", "adm0_pcode",
        "adm1_name", "adm1_pcode", "adm2_name", "adm2_pcode",
        "adm3_name", "adm3_pcode", "province", "constituency", "ward",
        "population_assessed", "severity_phase", "severity_label",
        "date_assigned", "source", "source_type", "justification", "confidence",
    ]
    with open(sev_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(severity_rows, key=lambda x: x["ward"]):
            writer.writerow(row)

    print(f"  Severity CSV: {sev_path}")


if __name__ == "__main__":
    main()
