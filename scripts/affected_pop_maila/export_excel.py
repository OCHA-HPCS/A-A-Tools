"""Export affected population scenario results to a styled Excel workbook.

TC Maila — Solomon Islands.
Produces one overview sheet + one detail sheet per scenario, with phase
color-coding consistent with the IDA analysis workbook.
"""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side, numbers
from openpyxl.utils import get_column_letter

from .core import BASE, SCENARIOS, SCENARIO_ORDER
from .population_baseline import (
    SDR_AFFECTED_PROVINCES, SDR_SEVERITY_ESTIMATES, IDA_PROVINCE_SEVERITY,
    SEVERITY_SCALE, SEVERITY_PILLAR_WEIGHTS, get_province_pop, PROJECTION_YEAR,
)

# ── Paths ──

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
_TS = _NOW.strftime("%d%m%Y-%Hh%MCEST")

OUT_DIR = BASE / "output" / "maila-slb" / "aff-pop"
EXCEL_OUT = OUT_DIR / f"Affected_Population_Scenarios_{_TS}.xlsx"

# ── Styles ──

HDR_FONT = Font(name="Calibri", bold=True, size=11, color="FFFFFF")
HDR_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
TITLE_FONT = Font(name="Calibri", bold=True, size=14, color="2F5496")
SUB_FONT = Font(name="Calibri", bold=True, size=12, color="2F5496")
D_FONT = Font(name="Calibri", size=10)
D_BOLD = Font(name="Calibri", size=10, bold=True)
THIN = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
PH_FILLS = {
    5: PatternFill(start_color="E65100", end_color="E65100", fill_type="solid"),
    4: PatternFill(start_color="FF8A65", end_color="FF8A65", fill_type="solid"),
    3: PatternFill(start_color="FFB74D", end_color="FFB74D", fill_type="solid"),
    2: PatternFill(start_color="FFF9C4", end_color="FFF9C4", fill_type="solid"),
    1: PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid"),
}
PH_FONTS = {
    5: Font(name="Calibri", size=10, bold=True, color="FFFFFF"),
    4: Font(name="Calibri", size=10, bold=True, color="000000"),
    3: Font(name="Calibri", size=10, bold=True, color="000000"),
    2: Font(name="Calibri", size=10, color="000000"),
    1: Font(name="Calibri", size=10, color="000000"),
}
PCT_FMT = "0.0%"
NUM_FMT = "#,##0"


def _auto_width(ws, min_w=10, max_w=35):
    """Auto-fit column widths."""
    for col_cells in ws.columns:
        length = max(len(str(c.value or "")) for c in col_cells)
        width = max(min_w, min(max_w, length + 2))
        ws.column_dimensions[get_column_letter(col_cells[0].column)].width = width


def _hdr_row(ws, row, headers):
    """Write a styled header row."""
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=ci, value=h)
        c.font = HDR_FONT
        c.fill = HDR_FILL
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        c.border = THIN


def _write_overview_sheet(wb, results):
    """Create the Overview sheet with all scenarios side-by-side."""
    ws = wb.active
    ws.title = "Overview"
    ws.sheet_properties.tabColor = "2F5496"

    # Title
    ws.merge_cells("A1:H1")
    c = ws.cell(row=1, column=1,
                value="Affected Population Estimates — TC Maila (Solomon Islands)")
    c.font = TITLE_FONT

    ws.merge_cells("A2:H2")
    ws.cell(row=2, column=1,
            value=f"Generated: {_NOW.strftime('%d %B %Y %H:%M CEST')}").font = D_FONT

    ws.merge_cells("A3:H3")
    total_pop = results[SCENARIO_ORDER[0]]["total_pop"]
    n_wards = len(results[SCENARIO_ORDER[0]]["wards"])
    ws.cell(
        row=3, column=1,
        value=f"Source: IDA severity data (maila_severity.csv) — {n_wards} wards, "
              f"3 provinces (Choiseul, Western, Rennell-Bell)"
    ).font = Font(name="Calibri", size=10, italic=True, color="808080")

    # ── Summary table ──
    row = 5
    ws.cell(row=row, column=1, value="Scenario Summary").font = SUB_FONT
    row += 1
    headers = [
        "Scenario", "P4 Fraction", "P3 Fraction", "P2 Fraction",
        "P1 Fraction", "Estimated Affected", "% of Assessed Pop",
        "Notes"
    ]
    _hdr_row(ws, row, headers)

    for si, sname in enumerate(SCENARIO_ORDER):
        row += 1
        res = results[sname]
        fracs = res["fractions"]
        ws.cell(row=row, column=1, value=sname).font = D_BOLD
        ws.cell(row=row, column=2, value=fracs.get(4, 0)).number_format = PCT_FMT
        ws.cell(row=row, column=3, value=fracs.get(3, 0)).number_format = PCT_FMT
        ws.cell(row=row, column=4, value=fracs.get(2, 0)).number_format = PCT_FMT
        ws.cell(row=row, column=5, value=fracs.get(1, 0)).number_format = PCT_FMT
        ws.cell(row=row, column=6, value=res["affected_total"]).number_format = NUM_FMT
        ws.cell(row=row, column=7,
                value=res["affected_total"] / res["total_pop"]).number_format = PCT_FMT
        note = "Recommended" if "Upper Bound" in sname else ""
        ws.cell(row=row, column=8, value=note)
        for ci in range(1, 9):
            cell = ws.cell(row=row, column=ci)
            if not cell.font.bold:
                cell.font = D_FONT
            cell.border = THIN

    # ── Phase breakdown table ──
    row += 2
    ws.cell(row=row, column=1, value="Population by Severity Phase").font = SUB_FONT
    row += 1
    _hdr_row(ws, row, ["Phase", "Wards", "Population", "% of Total"])
    phase_data = results[SCENARIO_ORDER[0]]["phase_totals"]
    for ph in sorted(phase_data.keys(), reverse=True):
        row += 1
        pt = phase_data[ph]
        ws.cell(row=row, column=1, value=f"Phase {ph}")
        ws.cell(row=row, column=2, value=pt["count"])
        ws.cell(row=row, column=3, value=pt["pop"]).number_format = NUM_FMT
        ws.cell(row=row, column=4, value=pt["pop"] / total_pop).number_format = PCT_FMT
        for ci in range(1, 5):
            ws.cell(row=row, column=ci).border = THIN
            if ph in PH_FILLS:
                ws.cell(row=row, column=ci).fill = PH_FILLS[ph]
                ws.cell(row=row, column=ci).font = PH_FONTS.get(ph, D_FONT)

    row += 1
    ws.cell(row=row, column=1, value="Total").font = D_BOLD
    ws.cell(row=row, column=2, value=n_wards)
    ws.cell(row=row, column=3, value=total_pop).number_format = NUM_FMT
    ws.cell(row=row, column=4, value=1.0).number_format = PCT_FMT
    for ci in range(1, 5):
        ws.cell(row=row, column=ci).border = THIN

    # ── Data gaps / limitations ──
    row += 2
    ws.cell(row=row, column=1, value="Data Gaps & Limitations").font = SUB_FONT
    row += 1
    gaps = [
        "No independent population baseline (census); estimates based on IDA-assessed population only",
        "No satellite imagery damage data available (Copernicus/WFP not activated for TC Maila)",
        "No displacement data collected in the Solomon Islands IDA form",
        "Coverage limited to 3 of 9 provinces (Choiseul, Western, Rennell-Bell)",
        "Some wards have low assessment counts (confidence: indicative or low)",
        "IDA-assessed population may differ from actual ward population",
    ]
    for gap in gaps:
        ws.cell(row=row, column=1, value=f"• {gap}").font = D_FONT
        row += 1

    # ── Bar chart: scenario comparison ──
    row += 1
    chart_start = row
    ws.cell(row=row, column=1, value="Scenario Comparison Chart").font = SUB_FONT
    row += 1
    # Data for chart
    ws.cell(row=row, column=1, value="Scenario")
    ws.cell(row=row, column=2, value="Estimated Affected")
    for i, sname in enumerate(SCENARIO_ORDER):
        ws.cell(row=row + 1 + i, column=1, value=sname)
        ws.cell(row=row + 1 + i, column=2, value=results[sname]["affected_total"])

    chart = BarChart()
    chart.type = "col"
    chart.title = "Affected Population by Scenario — TC Maila"
    chart.y_axis.title = "Population"
    chart.x_axis.title = "Scenario"
    chart.style = 10
    data_ref = Reference(ws, min_col=2, min_row=row,
                         max_row=row + len(SCENARIO_ORDER))
    cats_ref = Reference(ws, min_col=1, min_row=row + 1,
                         max_row=row + len(SCENARIO_ORDER))
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.shape = 4
    chart.width = 20
    chart.height = 12
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showVal = True
    chart.dataLabels.numFmt = "#,##0"
    ws.add_chart(chart, f"D{chart_start}")

    _auto_width(ws)


def _write_scenario_sheet(wb, result):
    """Create a detail sheet for a single scenario."""
    name = result["name"]
    ws = wb.create_sheet(title=name[:31])

    tab_colors = {
        "Severity – Lower Bound": "4472C4",
        "Severity – Central": "548235",
        "Severity – Upper Bound": "BF8F00",
        "Severity + Damage": "C00000",
        "Worst Case": "7030A0",
    }
    ws.sheet_properties.tabColor = tab_colors.get(name, "808080")

    # Title
    ws.merge_cells("A1:N1")
    ws.cell(row=1, column=1, value=f"Scenario: {name}").font = TITLE_FONT

    # Description
    ws.merge_cells("A2:N2")
    ws.cell(row=2, column=1, value=result["description"]).font = Font(
        name="Calibri", size=10, italic=True
    )
    ws.row_dimensions[2].height = 40

    # Summary
    row = 4
    ws.cell(row=row, column=1, value="Total Assessed Population:").font = D_BOLD
    ws.cell(row=row, column=2, value=result["total_pop"]).number_format = NUM_FMT
    row += 1
    ws.cell(row=row, column=1, value="Estimated Affected:").font = D_BOLD
    ws.cell(row=row, column=2, value=result["affected_total"]).number_format = NUM_FMT
    c = ws.cell(row=row, column=2)
    c.font = Font(name="Calibri", size=12, bold=True, color="C00000")
    row += 1
    ws.cell(row=row, column=1, value="% Affected:").font = D_BOLD
    ws.cell(
        row=row, column=2,
        value=result["affected_total"] / result["total_pop"]
    ).number_format = PCT_FMT

    # Phase fractions applied
    row += 2
    ws.cell(row=row, column=1, value="Phase Fractions Applied").font = SUB_FONT
    row += 1
    _hdr_row(ws, row, ["Phase", "Fraction", "Pop", "Affected", "Wards"])
    for ph in sorted(result["phase_totals"].keys(), reverse=True):
        row += 1
        pt = result["phase_totals"][ph]
        ws.cell(row=row, column=1, value=f"Phase {ph}")
        ws.cell(row=row, column=2, value=pt["fraction"]).number_format = PCT_FMT
        ws.cell(row=row, column=3, value=pt["pop"]).number_format = NUM_FMT
        ws.cell(row=row, column=4, value=round(pt["affected"])).number_format = NUM_FMT
        ws.cell(row=row, column=5, value=pt["count"])
        for ci in range(1, 6):
            ws.cell(row=row, column=ci).border = THIN
            if ph in PH_FILLS:
                ws.cell(row=row, column=ci).fill = PH_FILLS[ph]
                ws.cell(row=row, column=ci).font = PH_FONTS.get(ph, D_FONT)

    # Ward detail table
    row += 2
    ws.cell(row=row, column=1, value="Ward Detail").font = SUB_FONT
    row += 1

    is_damage = SCENARIOS[result["name"]].get("use_damage_adjustment", False)
    headers = [
        "Ward", "Province", "Constituency", "P-Code",
        "Population", "Phase", "Weighted Score", "Confidence",
        "Fraction Applied", "Affected",
        "Housing Dmg Pop", "Houses Mod+Sig+Destr", "Houses Minor",
        "IDA Records", "Floor Applied",
    ]
    if is_damage:
        headers.append("Housing Pillar")

    _hdr_row(ws, row, headers)

    for m in result["wards"]:
        row += 1
        ci = 1
        ws.cell(row=row, column=ci, value=m["ward_name"]); ci += 1
        ws.cell(row=row, column=ci, value=m["province"]); ci += 1
        ws.cell(row=row, column=ci, value=m["constituency"]); ci += 1
        ws.cell(row=row, column=ci, value=m["adm3_pcode"]); ci += 1
        ws.cell(row=row, column=ci, value=m["population"]).number_format = NUM_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m["phase"]); ci += 1
        ws.cell(row=row, column=ci, value=m["weighted_score"]); ci += 1
        ws.cell(row=row, column=ci, value=m["confidence"]); ci += 1
        ws.cell(row=row, column=ci, value=m["fraction_applied"]).number_format = PCT_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m["affected"]).number_format = NUM_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m.get("housing_damage_pop", 0)).number_format = NUM_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m.get("h_damaged", 0)).number_format = NUM_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m.get("h_minor", 0)).number_format = NUM_FMT; ci += 1
        ws.cell(row=row, column=ci, value=m.get("n_records", 0)); ci += 1
        floor_flag = "YES" if m.get("floor_applied") else ""
        ws.cell(row=row, column=ci, value=floor_flag); ci += 1
        if is_damage:
            ws.cell(row=row, column=ci, value=m.get("pillar_housing") or "N/A")

        # Phase fill for the row
        ph = m["phase"]
        end_col = ci if not is_damage else ci + 1
        for col in range(1, end_col):
            ws.cell(row=row, column=col).border = THIN
            if ph in PH_FILLS:
                ws.cell(row=row, column=col).fill = PH_FILLS[ph]
                ws.cell(row=row, column=col).font = PH_FONTS.get(ph, D_FONT)

    # Pie chart: affected by phase
    chart_row = row + 2
    ws.cell(row=chart_row, column=1, value="Affected by Phase").font = SUB_FONT
    chart_row += 1
    ws.cell(row=chart_row, column=1, value="Phase")
    ws.cell(row=chart_row, column=2, value="Affected")
    for i, ph in enumerate(sorted(result["phase_totals"].keys(), reverse=True)):
        ws.cell(row=chart_row + 1 + i, column=1, value=f"Phase {ph}")
        ws.cell(row=chart_row + 1 + i, column=2,
                value=round(result["phase_totals"][ph]["affected"]))

    n_phases = len(result["phase_totals"])
    pie = PieChart()
    pie.title = f"Affected Distribution — {name}"
    data_ref = Reference(ws, min_col=2, min_row=chart_row,
                         max_row=chart_row + n_phases)
    cats_ref = Reference(ws, min_col=1, min_row=chart_row + 1,
                         max_row=chart_row + n_phases)
    pie.add_data(data_ref, titles_from_data=True)
    pie.set_categories(cats_ref)
    pie.width = 14
    pie.height = 10
    pie.dataLabels = DataLabelList()
    pie.dataLabels.showVal = True
    pie.dataLabels.showPercent = True
    pie.dataLabels.numFmt = "#,##0"
    ws.add_chart(pie, f"D{chart_row}")

    _auto_width(ws)


def _write_severity_sheet(wb, results):
    """Create the Province Severity sheet."""
    ws = wb.create_sheet("Province Severity")
    ws.sheet_properties.tabColor = "FF8A65"

    ws.merge_cells("A1:L1")
    ws.cell(row=1, column=1,
            value="Province-Level Severity Classification — TC Maila").font = TITLE_FONT

    ws.merge_cells("A2:L2")
    ws.cell(row=2, column=1, value=(
        "Green = IDA field-derived. Yellow = SDR-derived (interim — will be "
        "replaced when IDA field data available for those provinces)."
    )).font = Font(name="Calibri", italic=True, size=10, color="808080")

    row = 4
    headers = ["Province", "Phase", "Label", "Source", "Confidence",
               f"Pop {PROJECTION_YEAR}", "Housing", "Displacement", "WASH",
               "Food Security", "Health", "Mortality"]
    _hdr_row(ws, row, headers)

    IDA_FILL = PatternFill("solid", fgColor="D9EAD3")
    SDR_FILL = PatternFill("solid", fgColor="FFF2CC")

    # IDA provinces
    for prov in ("Western", "Choiseul", "Rennell-Bell"):
        row += 1
        d = IDA_PROVINCE_SEVERITY[prov]
        ps = d["pillar_scores"]
        prov_pop = get_province_pop(prov, 2026)
        values = [
            prov, d["overall_phase"], d["severity_label"], "IDA Field",
            d["confidence"], prov_pop,
            ps.get("housing", ""), ps.get("displacement", ""),
            ps.get("wash", ""), ps.get("food_security", ""),
            ps.get("health", ""), ps.get("mortality", ""),
        ]
        for ci, val in enumerate(values, 1):
            cell = ws.cell(row=row, column=ci, value=val)
            cell.fill = IDA_FILL
            cell.font = D_FONT
            cell.border = THIN
            if ci == 6 and isinstance(val, (int, float)):
                cell.number_format = NUM_FMT

    # SDR provinces
    for prov in ("Isabel", "Guadalcanal", "Central"):
        row += 1
        d = SDR_SEVERITY_ESTIMATES[prov]
        ps = d["pillar_scores"]
        prov_pop = get_province_pop(prov, 2026)
        values = [
            prov, d["overall_phase"], d["severity_label"], "SDR (interim)",
            d["confidence"], prov_pop,
            ps.get("housing", ""), ps.get("displacement", ""),
            ps.get("wash", ""), ps.get("food_security", ""),
            ps.get("health", ""), ps.get("mortality", ""),
        ]
        for ci, val in enumerate(values, 1):
            cell = ws.cell(row=row, column=ci, value=val)
            cell.fill = SDR_FILL
            cell.font = D_FONT
            cell.border = THIN
            if ci == 6 and isinstance(val, (int, float)):
                cell.number_format = NUM_FMT

    # Note
    row += 2
    ws.cell(row=row, column=1, value=(
        "NOTE: When IDA field assessment data becomes available for Isabel, "
        "Guadalcanal, and Central, the SDR-derived severity (yellow) will be "
        "substituted with IDA field-derived phases."
    )).font = Font(name="Calibri", bold=True, italic=True, size=10)
    ws.merge_cells(f"A{row}:L{row}")

    # Severity Scale reference
    row += 3
    ws.cell(row=row, column=1, value="Severity Phase Scale Reference").font = SUB_FONT
    row += 1
    _hdr_row(ws, row, ["Phase", "Label", "Housing Threshold", "Displacement Threshold"])

    for phase in (5, 4, 3, 2, 1):
        row += 1
        sc = SEVERITY_SCALE[phase]
        ws.cell(row=row, column=1, value=f"Phase {phase}")
        ws.cell(row=row, column=2, value=sc["label"])
        ws.cell(row=row, column=3, value=sc["thresholds"]["housing"])
        ws.cell(row=row, column=4, value=sc["thresholds"]["displacement"])
        for ci in range(1, 5):
            cell = ws.cell(row=row, column=ci)
            cell.border = THIN
            if phase in PH_FILLS:
                cell.fill = PH_FILLS[phase]
                cell.font = PH_FONTS.get(phase, D_FONT)

    _auto_width(ws)


def export_excel(results, out_path=None):
    """Export all scenario results to an Excel workbook.

    Args:
        results: dict from compute_all_scenarios
        out_path: optional output path; defaults to EXCEL_OUT

    Returns:
        Path to written file
    """
    out = Path(out_path) if out_path else EXCEL_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    _write_overview_sheet(wb, results)

    for sname in SCENARIO_ORDER:
        _write_scenario_sheet(wb, results[sname])

    _write_severity_sheet(wb, results)

    wb.save(str(out))
    print(f"  Excel: {out}")
    return out
