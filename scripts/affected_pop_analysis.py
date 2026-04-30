"""Affected Population Scenario Analysis — entry point.

Usage:
    python scripts/affected_pop_analysis.py

Outputs:
    output/sinlaku-fsm/reports/Affected_Population_Scenarios_<timestamp>.xlsx
    output/sinlaku-fsm/reports/Affected_Population_Methodology_<timestamp>.docx
"""

import sys
from pathlib import Path

# Ensure scripts/ dir is on sys.path (matches analyze_ida.py convention)
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from affected_pop.core import compute_all_scenarios
from affected_pop.export_excel import export_excel
from affected_pop.export_docx import export_docx


def main():
    print("=" * 60)
    print("AFFECTED POPULATION SCENARIO ANALYSIS")
    print("=" * 60)

    print("\n1. Loading severity data and computing scenarios...")
    rows, results = compute_all_scenarios()
    print(f"   Loaded {len(rows)} municipalities")

    for name, res in results.items():
        print(f"   {name:20s}: {res['affected_total']:>7,} affected "
              f"({res['affected_total']/res['total_pop']*100:.1f}%)")

    print(f"\n2. Exporting Excel workbook...")
    xlsx_path = export_excel(results)

    print(f"\n3. Exporting Word methodology document...")
    docx_path = export_docx(results)

    print(f"\n{'=' * 60}")
    print("DONE")
    print(f"  Excel: {xlsx_path}")
    print(f"  Word:  {docx_path}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
