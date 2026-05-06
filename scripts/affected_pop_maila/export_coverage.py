"""Export coverage gap analysis and combined estimates to Excel.

Produces a workbook with:
1. Coverage Overview — province-level IDA vs SDR comparison
2. Population Baseline — COD-AB 2019 Census + 2026 projection
3. Ward Detail — all wards in affected provinces with IDA status
4. Combined Estimates — IDA + SDR per scenario
5. SDR Reference — secondary data review source figures
"""

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .population_baseline import (
    ADM1_POPULATION,
    ADM1_PCODES,
    CENSUS_YEAR,
    PROJECTION_YEAR,
    GROWTH_RATE,
    SDR_FIGURES,
)

BASE = Path(__file__).resolve().parent.parent.parent
OUT_DIR = BASE / "output" / "maila-slb" / "aff-pop"

# Styling
_OCHA_BLUE = "1F77B4"
_HDR_FONT = Font(name="Roboto", size=10, bold=True, color="FFFFFF")
_HDR_FILL = PatternFill(start_color=_OCHA_BLUE, end_color=_OCHA_BLUE, fill_type="solid")
_DATA_FONT = Font(name="Roboto", size=9)
_THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)
_GAP_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
_IDA_FILL = PatternFill(start_color="D9EAD3", end_color="D9EAD3", fill_type="solid")


def _style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = _HDR_FONT
        cell.fill = _HDR_FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = _THIN_BORDER


def _style_data_row(ws, row, ncols, fill=None):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = _DATA_FONT
        cell.border = _THIN_BORDER
        if fill:
            cell.fill = fill


def _write_coverage_overview(wb, gap):
    """Sheet 1: Province-level coverage comparison."""
    ws = wb.create_sheet("Coverage Overview")
    headers = [
        "Province", "ADM1 PCode", "Pop 2019", "Pop 2026 (proj.)",
        "Total Wards", "Wards Classified (IDA)", "Ward Coverage %",
        "Pop Assessed (IDA)", "Pop Coverage %", "Data Source", "Status",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    _style_header(ws, 1, len(headers))

    row = 2
    for prov in gap["sdr_provinces"]:
        data = gap["ida_coverage"][prov]
        status = "Assessed" if data["has_ida"] else "GAP"
        fill = _IDA_FILL if data["has_ida"] else _GAP_FILL
        vals = [
            prov, data["adm1_pcode"], data["pop_2019"], data["pop_2026"],
            data["total_wards"], data["wards_classified"],
            data["ward_coverage_pct"] / 100,
            data["pop_assessed"], data["pop_coverage_pct"] / 100,
            data["data_source"], status,
        ]
        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(headers), fill)
        # Format percentages
        ws.cell(row=row, column=7).number_format = "0.0%"
        ws.cell(row=row, column=9).number_format = "0.0%"
        row += 1

    # Summary row
    row += 1
    summary = gap["coverage_summary"]
    ws.cell(row=row, column=1, value="TOTAL / SUMMARY")
    ws.cell(row=row, column=1).font = Font(name="Roboto", size=10, bold=True)
    ws.cell(row=row, column=4, value=summary["total_affected_pop_2026"])
    ws.cell(row=row, column=8, value=summary["ida_pop_assessed"])
    ws.cell(row=row, column=9, value=summary["ida_coverage_pct"] / 100)
    ws.cell(row=row, column=9).number_format = "0.0%"

    row += 2
    ws.cell(row=row, column=1, value="SDR Estimate Range")
    ws.cell(row=row, column=1).font = Font(name="Roboto", size=9, bold=True)
    ws.cell(row=row, column=2, value="Low: 73,000")
    ws.cell(row=row, column=3, value="Mid: 120,000")
    ws.cell(row=row, column=4, value="High: 150,000")

    # Auto-width
    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 16


def _write_population_baseline(wb):
    """Sheet 2: Full COD-AB population baseline."""
    ws = wb.create_sheet("Population Baseline")
    headers = [
        "Province", "ADM1 PCode", f"Pop {CENSUS_YEAR} (Census)",
        f"Pop {PROJECTION_YEAR} (proj. {GROWTH_RATE*100:.1f}%/yr)",
        "Source",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    _style_header(ws, 1, len(headers))

    row = 2
    total_2019 = 0
    total_2026 = 0
    for pcode in sorted(ADM1_POPULATION.keys()):
        d = ADM1_POPULATION[pcode]
        vals = [
            d["name"], pcode, d["pop_2019"], d["pop_2026"],
            "SINSO 2019 Census",
        ]
        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(headers))
        total_2019 += d["pop_2019"]
        total_2026 += d["pop_2026"]
        row += 1

    # Total row
    ws.cell(row=row, column=1, value="TOTAL")
    ws.cell(row=row, column=1).font = Font(name="Roboto", size=10, bold=True)
    ws.cell(row=row, column=3, value=total_2019)
    ws.cell(row=row, column=4, value=total_2026)
    _style_data_row(ws, row, len(headers))

    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 20


def _write_ward_detail(wb, gap):
    """Sheet 3: Ward-level detail for all affected provinces."""
    ws = wb.create_sheet("Ward Detail")
    headers = [
        "Province", "ADM1 PCode", "Constituency", "ADM2 PCode",
        "Ward", "ADM3 PCode", "Baseline Pop 2026",
        "IDA Assessed", "IDA Phase", "IDA Pop Assessed", "Data Source",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    _style_header(ws, 1, len(headers))

    row = 2
    for w in gap["ward_detail"]:
        fill = _IDA_FILL if w["ida_assessed"] else _GAP_FILL
        vals = [
            w["province"], w["adm1_pcode"], w["constituency"], w["adm2_pcode"],
            w["ward"], w["adm3_pcode"], w["baseline_pop_2026"],
            "Yes" if w["ida_assessed"] else "No",
            w["ida_phase"] if w["ida_phase"] else "",
            w["ida_pop_assessed"] if w["ida_pop_assessed"] else "",
            w["data_source"],
        ]
        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(headers), fill)
        row += 1

    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 18


def _write_combined_estimates(wb, combined, results):
    """Sheet 4: Combined IDA + SDR estimates per scenario."""
    ws = wb.create_sheet("Combined Estimates")
    headers = [
        "Scenario", "IDA Affected", "IDA Pop Assessed",
        "SDR Gap Affected", "Combined Total",
        "SDR Reference (120k)", "Notes",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    _style_header(ws, 1, len(headers))

    from .core import SCENARIO_ORDER
    row = 2
    for name in SCENARIO_ORDER:
        c_data = combined.get(name, {})
        vals = [
            name,
            c_data.get("ida_affected", 0),
            c_data.get("ida_pop_assessed", 0),
            c_data.get("sdr_gap_affected", 0),
            c_data.get("combined_total", 0),
            c_data.get("sdr_reference_total", 120000),
            "IDA direct + proportional SDR gap fill",
        ]
        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(headers))
        row += 1

    # Province breakdown for recommended scenario
    row += 2
    ws.cell(row=row, column=1, value="Province Breakdown (Severity – Upper Bound)")
    ws.cell(row=row, column=1).font = Font(name="Roboto", size=10, bold=True)
    row += 1
    sub_headers = ["Province", "Source", "Pop 2026", "Affected", "Method"]
    for c, h in enumerate(sub_headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(sub_headers))
    row += 1

    rec = combined.get("Severity – Upper Bound", {})
    for prov, pd in rec.get("province_breakdown", {}).items():
        fill = _IDA_FILL if pd["source"] == "IDA" else _GAP_FILL
        vals = [prov, pd["source"], pd["pop_2026"], pd["affected"], pd["method"]]
        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(sub_headers), fill)
        row += 1

    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 20


def _write_sdr_reference(wb):
    """Sheet 5: SDR source reference figures."""
    ws = wb.create_sheet("SDR Reference")
    headers = [
        "Report", "Source", "Date", "Total Affected",
        "Shelter Need", "Other", "Notes",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    _style_header(ws, 1, len(headers))

    row = 2
    for title, data in SDR_FIGURES.items():
        vals = [
            title, data["source"], data["date"],
            data.get("total_affected", ""),
            data.get("shelter_need", ""),
            "",
            data.get("notes", ""),
        ]
        # Build "other" field from remaining numeric keys
        other_parts = []
        for k, v in data.items():
            if k not in ("source", "date", "total_affected", "shelter_need", "notes") and isinstance(v, int):
                other_parts.append(f"{k}: {v:,}")
        vals[5] = "; ".join(other_parts)

        for c, v in enumerate(vals, 1):
            ws.cell(row=row, column=c, value=v)
        _style_data_row(ws, row, len(headers))
        row += 1

    for c in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 22


def export_coverage_excel(gap, combined, results):
    """Export full coverage gap analysis workbook.

    Args:
        gap: output from compute_coverage_gap()
        combined: output from compute_combined_estimate()
        results: scenario results from compute_all_scenarios()

    Returns:
        Path to generated Excel file.
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%d%m%Y-%Hh%MCEST")
    path = OUT_DIR / f"Coverage_Gap_Analysis_{ts}.xlsx"

    wb = Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    _write_coverage_overview(wb, gap)
    _write_population_baseline(wb)
    _write_ward_detail(wb, gap)
    _write_combined_estimates(wb, combined, results)
    _write_sdr_reference(wb)

    wb.save(str(path))
    print(f"   → {path}")
    return path
