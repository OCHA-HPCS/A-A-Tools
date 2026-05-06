"""Affected Population & Severity Analysis — TC Maila (Solomon Islands).

Usage:
    python scripts/affected_pop_analysis_maila.py

Outputs:
    output/maila-slb/aff-pop/Affected_Population_Scenarios_<timestamp>.xlsx
    output/maila-slb/aff-pop/Affected_Population_Severity_<timestamp>.docx
    output/maila-slb/aff-pop/Coverage_Gap_Analysis_<timestamp>.xlsx
    output/maila-slb/aff-pop/Severity_Analysis_<timestamp>.xlsx
"""

import sys
from pathlib import Path

# Ensure scripts/ dir is on sys.path
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from affected_pop_maila.core import compute_all_scenarios
from affected_pop_maila.export_excel import export_excel
from affected_pop_maila.export_docx import export_docx
from affected_pop_maila.export_severity import export_severity_excel
from affected_pop_maila.coverage_gap import compute_coverage_gap, compute_combined_estimate
from affected_pop_maila.export_coverage import export_coverage_excel


def main():
    print("=" * 60)
    print("AFFECTED POPULATION SCENARIO ANALYSIS — TC Maila (Solomon)")
    print("=" * 60)

    print("\n1. Loading severity data and computing scenarios...")
    rows, results = compute_all_scenarios()
    print(f"   Loaded {len(rows)} wards across 3 provinces")

    for name, res in results.items():
        print(f"   {name:25s}: {res['affected_total']:>7,} affected "
              f"({res['affected_total']/res['total_pop']*100:.1f}%)")

    print(f"\n2. Exporting Excel workbook...")
    xlsx_path = export_excel(results)

    print(f"\n3. Exporting Word methodology document...")
    docx_path = export_docx(results)

    print(f"\n4. Computing coverage gap analysis (IDA vs SDR vs COD-AB)...")
    gap = compute_coverage_gap()
    summary = gap["coverage_summary"]
    print(f"   SDR-affected provinces: {summary['total_affected_provinces']}")
    print(f"   IDA-covered provinces:  {summary['ida_provinces']}")
    print(f"   Gap provinces:          {summary['gap_provinces_count']} "
          f"({', '.join(gap['gap_provinces'])})")
    print(f"   Total affected pop (2026 projection): {summary['total_affected_pop_2026']:,}")
    print(f"   IDA pop assessed:       {summary['ida_pop_assessed']:,} "
          f"({summary['ida_coverage_pct']:.1f}%)")
    print(f"   Population gap:         {summary['gap_pop_2026']:,}")

    print(f"\n5. Computing combined IDA + SDR estimates...")
    combined = compute_combined_estimate(results)
    for name, c in combined.items():
        print(f"   {name:25s}: IDA={c['ida_affected']:>7,} + "
              f"SDR gap={c['sdr_gap_affected']:>7,} = "
              f"Combined={c['combined_total']:>7,}")

    print(f"\n6. Exporting Coverage Gap Analysis workbook...")
    cov_path = export_coverage_excel(gap, combined, results)

    print(f"\n7. Exporting Severity Analysis workbook...")
    sev_path = export_severity_excel(results)

    print(f"\n{'=' * 60}")
    print("DONE")
    print(f"  Scenarios Excel: {xlsx_path}")
    print(f"  Methodology Word: {docx_path}")
    print(f"  Coverage Gap Excel: {cov_path}")
    print(f"  Severity Excel: {sev_path}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
