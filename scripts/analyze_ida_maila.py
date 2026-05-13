"""Analyze IOM Initial Damage Assessment (IDA) KoBo data — TC Maila, Solomon Islands.

Downloads the latest data from KoboToolbox, then builds a multi-sheet
analysis workbook.  Use ``--offline`` to skip the download and analyse
the most recent CSV already on disk.

Usage:
    python analyze_ida_maila.py              # download + analyse (default)
    python analyze_ida_maila.py --offline    # analyse latest local CSV only
    python analyze_ida_maila.py --sharepoint "C:/Users/Hussain/NDMO/Reports"

Output: data/events/maila-slb/need-assessment/IDA-Analysis-Solomon-<ts>.xlsx
        data/events/maila-slb/need-assessment/IDA-GIS-Export-Solomon-<ts>.xlsx
"""

import argparse
import shutil
from pathlib import Path

from openpyxl import Workbook

_SHAREPOINT_DEFAULT = Path(
    r"C:\Users\Hussain\OneDrive - United Nations\TCMaila-SLB-NeedsAssessment"
)

from ida_maila.core import (
    load_ida, aggregate_by_ward, compute_totals,
    OUT_PATH, download_latest, _IDA_DIR, BASE,
)
from ida_maila.quality import apply_quality_flags
from ida_maila.dedup import detect_duplicates
from ida_maila import (
    sheet_dashboard,
    sheet_all_data,
    sheet_demographics,
    sheet_shelter,
    sheet_wash,
    sheet_food,
    sheet_health,
    sheet_education,
    sheet_protection,
    sheet_infrastructure,
    sheet_relief,
    sheet_severity,
    sheet_crosstab,
    sheet_quality,
    sheet_metadata,
    sheet_field_definitions,
    sheet_gis,
    sheet_province_dashboard,
    sheet_questionnaire,
)
from ida_maila.severity import compute_severity
from ida_maila.tracking import record_run


def main(offline=False, sharepoint_dir=None):
    print("=" * 60)
    print("IDA Analysis Pipeline — TC Maila (Solomon Islands)")
    print("=" * 60)

    # ── Download ──
    if not offline:
        print("\nDownloading latest KoBO data...")
        try:
            csv_path = download_latest()
            print(f"  Downloaded: {csv_path.name}")
        except Exception as exc:
            print(f"  Download failed ({exc}); falling back to latest local CSV")
    else:
        print("\n  --offline: skipping download, using latest local CSV")

    print("\nLoading TC Maila IDA data...")
    recs = load_ida()
    print(f"  {len(recs)} valid affected records")

    # Quality flags
    print("  Applying quality flags...")
    ward_counts = apply_quality_flags(recs)
    flagged = [r for r in recs if r.get("flags")]
    print(f"  Flagged: {len(flagged)} records")

    # Deduplication
    print("  Running dedup scoring...")
    dedup_pairs = detect_duplicates(recs)
    n_dup = sum(1 for r in recs if r.get("is_duplicate"))
    print(f"  Duplicate pairs: {len(dedup_pairs)}, "
          f"records flagged: {n_dup}")

    # Geographic summary
    provinces = set(r["province_clean"] for r in recs)
    constituencies = set(r["constituency_clean"] for r in recs)
    wards = set(r["ward_clean"] for r in recs)
    villages = set(r["village_clean"] for r in recs)
    print(f"  Provinces: {', '.join(sorted(provinces))}")
    print(f"  Constituencies: {len(constituencies)}")
    print(f"  Wards: {len(wards)}")
    print(f"  Villages: {len(villages)}")

    # Aggregations
    ward_agg = aggregate_by_ward(recs)
    totals = compute_totals(recs)

    print(f"\n  Population assessed: {totals['pop']}")
    print(f"  Households: {totals['hh']}")
    print(f"  Injured: {totals['injured']}, Missing: {totals['missing']}, "
          f"Deceased: {totals['dead']}")
    print(f"  Houses damaged/destroyed: {totals['h_total_damaged']}")

    # Build workbook
    wb = Workbook()
    wb.remove(wb.active)

    print("\nBuilding analysis workbook...")
    sheet_dashboard.write(wb, recs, ward_agg, totals)
    sheet_all_data.write(wb, recs)
    sheet_demographics.write(wb, recs, totals)
    sheet_shelter.write(wb, recs, ward_agg, totals)
    sheet_wash.write(wb, recs)
    sheet_food.write(wb, recs)
    sheet_health.write(wb, recs, ward_agg, totals)
    sheet_education.write(wb, recs)
    sheet_protection.write(wb, recs)
    sheet_infrastructure.write(wb, recs)
    sheet_relief.write(wb, recs)

    # Severity derivation
    print("  Computing severity scores...")
    sev_results = compute_severity(recs)
    sheet_severity.write(wb, sev_results)
    for w in sorted(sev_results):
        sr = sev_results[w]
        from ida_maila.core import PHASE_LABELS
        print(f"    {w}: {PHASE_LABELS[sr['derived']]} "
              f"(weighted={sr['weighted']:.2f}, conf={sr['confidence']})")

    # Cross-Dimensional Summary (after severity so we can include phases)
    print("  Writing Cross-Dimensional Summary...")
    sheet_crosstab.write(wb, recs, sev_results)

    # Metadata & field definitions
    sheet_metadata.write(wb, recs, totals)
    sheet_field_definitions.write(wb, recs)

    # Data Quality (flags + dedup + confidence)
    print("  Writing Data Quality sheet...")
    sheet_quality.write(wb, recs, sev_results, dedup_pairs)

    # Questionnaire Comparison (mapping questions → analysis)
    print("  Writing Questionnaire Comparison sheet...")
    sheet_questionnaire.write(wb, recs)

    # Province dashboard tabs (Option 2: multi-tab)
    print("  Writing Province Dashboard tabs...")
    sheet_province_dashboard.write(wb, recs, ward_agg, totals, sev_results)

    wb.save(OUT_PATH)
    print(f"\nCreated: {OUT_PATH}")
    print(f"  Sheets: {[s.title for s in wb.worksheets]}")
    print(f"  Records: {len(recs)} in workbook")

    # Standalone GIS/PowerBI export
    gis_path = sheet_gis.write(recs)
    print(f"  GIS Export: {gis_path}")

    # Static-name copies (no timestamp) for stable references
    static_analysis = _IDA_DIR / "IDA-Analysis-Solomon.xlsx"
    shutil.copy2(OUT_PATH, static_analysis)
    print(f"  Analysis (static): {static_analysis.name}")

    static_gis = _IDA_DIR / "IDA-GIS-Export-Solomon.xlsx"
    shutil.copy2(gis_path, static_gis)
    print(f"  GIS Export (static): {static_gis.name}")

    # PowerBi-GIS subfolder with static-name copies for PowerBI/ArcGIS
    powerbi_dir = _IDA_DIR / "PowerBi-GIS"
    powerbi_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_PATH, powerbi_dir / "IDA-Analysis-Solomon.xlsx")
    shutil.copy2(gis_path, powerbi_dir / "IDA-GIS-Export-Solomon.xlsx")
    print(f"  PowerBi-GIS: IDA-Analysis-Solomon.xlsx, IDA-GIS-Export-Solomon.xlsx")

    # Per-province workbooks (Option 1: separate files)
    print("\nGenerating per-province workbooks...")
    from ida_maila.core import _NOW_CEST
    _ts = _NOW_CEST.strftime("%d%m%Y-%Hh%MCEST")
    for prov in sorted(set(r["province_clean"] for r in recs)):
        prov_path = _IDA_DIR / f"IDA-Analysis-{prov}-{_ts}.xlsx"
        sheet_province_dashboard.write_province_workbook(
            recs, ward_agg, totals, sev_results, prov, prov_path)
        p_count = sum(1 for r in recs if r["province_clean"] == prov)
        print(f"  {prov}: {prov_path.name} ({p_count} records)")

    # Methodology Word document
    print("\nGenerating methodology document...")
    from ida_maila.export_methodology import build_methodology_doc
    methodology_path = _IDA_DIR / f"IDA_Methodology_Solomon_{_ts}.docx"
    static_methodology = _IDA_DIR / "IDA_Methodology_Solomon.docx"
    collection_summary = {
        "date_min": min((r["date_parsed"] for r in recs if r.get("date_parsed")),
                        default=None),
        "date_max": max((r["date_parsed"] for r in recs if r.get("date_parsed")),
                        default=None),
        "total_records": len(recs),
        "total_population": totals["pop"],
    }
    if collection_summary["date_min"]:
        collection_summary["date_min"] = collection_summary["date_min"].strftime("%d %b %Y")
    if collection_summary["date_max"]:
        collection_summary["date_max"] = collection_summary["date_max"].strftime("%d %b %Y")
    build_methodology_doc(methodology_path, collection_summary)
    shutil.copy2(methodology_path, static_methodology)
    print(f"  Methodology: {methodology_path.name}")
    print(f"  Methodology (static): {static_methodology.name}")

    # Track pipeline run for change-over-time analysis
    print("\nRecording pipeline run...")
    delta = record_run(recs, ward_agg, totals, sev_results)
    if delta:
        print(f"  Records change: {delta['records_change']:+d}")
        print(f"  Population change: {delta['population_change']:+d}")
        print(f"  Houses damaged change: {delta['houses_damaged_change']:+d}")
        if delta["new_wards"]:
            print(f"  New wards: {', '.join(delta['new_wards'])}")
        if delta["records_change"] == 0:
            print("  No new data since last run.")
    else:
        print("  First run recorded — no previous data for comparison.")

    # Archive previous outputs, keep only this run
    from archive_outputs import archive_previous
    keep = [OUT_PATH, gis_path, static_analysis, static_gis] + [
        _IDA_DIR / f"IDA-Analysis-{prov}-{_ts}.xlsx"
        for prov in sorted(set(r["province_clean"] for r in recs))
    ]
    moved = archive_previous(_IDA_DIR, keep)
    if moved:
        print(f"  Archived {len(moved)} previous output(s) -> archive/")

    # Copy outputs to SharePoint if requested
    if sharepoint_dir:
        sp = Path(sharepoint_dir)
        sp.mkdir(parents=True, exist_ok=True)

        # Archive older files in SharePoint
        sp_archive = sp / "archive"
        sp_archive.mkdir(parents=True, exist_ok=True)
        for prefix in ("IDA-Analysis-", "IDA-GIS-Export-",
                       "Maila_SLB_IDA_Analysis_Report_",
                       "IDA_Methodology_Solomon_"):
            older = sorted(sp.glob(f"{prefix}*"), key=lambda f: f.stat().st_mtime)
            if len(older) > 0:
                for f in older:
                    try:
                        shutil.move(str(f), str(sp_archive / f.name))
                        print(f"  Archived: {f.name}")
                    except PermissionError:
                        print(f"  Skipped (locked): {f.name}")

        for pattern in ("IDA-Analysis-Solomon-*.xlsx",
                        "IDA-GIS-Export-Solomon-*.xlsx",
                        "IDA-Analysis-Choiseul-*.xlsx",
                        "IDA-Analysis-Western-*.xlsx",
                        "IDA-Analysis-Isabel-*.xlsx",
                        "IDA-Analysis-Rennell-Bell-*.xlsx"):
            files = sorted(_IDA_DIR.glob(pattern))
            if files:
                f = files[-1]
                shutil.copy2(f, sp / f.name)
                print(f"  Copied to SharePoint: {f.name}")

        # Methodology Word document
        if static_methodology.exists():
            shutil.copy2(static_methodology, sp / static_methodology.name)
            print(f"  Copied to SharePoint: {static_methodology.name}")
        meth_ts = sorted(_IDA_DIR.glob("IDA_Methodology_Solomon_*.docx"))
        if meth_ts:
            f = meth_ts[-1]
            shutil.copy2(f, sp / f.name)
            print(f"  Copied to SharePoint: {f.name}")

        # PowerBi-GIS subfolder in SharePoint with static filenames
        sp_powerbi = sp / "PowerBi-GIS"
        sp_powerbi.mkdir(parents=True, exist_ok=True)
        shutil.copy2(static_analysis, sp_powerbi / "IDA-Analysis-Solomon.xlsx")
        shutil.copy2(static_gis, sp_powerbi / "IDA-GIS-Export-Solomon.xlsx")
        print(f"  SharePoint PowerBi-GIS: IDA-Analysis-Solomon.xlsx, IDA-GIS-Export-Solomon.xlsx")

        # Static-name copy in main SharePoint folder
        shutil.copy2(static_analysis, sp / "IDA-Analysis-Solomon.xlsx")
        print(f"  SharePoint (static): IDA-Analysis-Solomon.xlsx")

    print("\nDone.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Download + analyse IDA KoBo data for TC Maila")
    parser.add_argument("--offline", action="store_true",
                        help="Skip KoBO download; analyse latest local CSV")
    parser.add_argument("--sharepoint", type=str,
                        default=str(_SHAREPOINT_DEFAULT),
                        help="Path to SharePoint sync folder for output copies")
    parser.add_argument("--no-sharepoint", action="store_true",
                        help="Skip SharePoint copy")
    args = parser.parse_args()
    sp = None if args.no_sharepoint else args.sharepoint
    main(offline=args.offline, sharepoint_dir=sp)
