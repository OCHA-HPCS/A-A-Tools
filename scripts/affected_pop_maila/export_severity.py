"""Export severity data to a standalone Excel workbook.

TC Maila — Solomon Islands.
Produces a severity-focused workbook with:
  - Severity Scale (Phase 1–5 definitions)
  - Province Severity Summary (IDA + SDR combined)
  - Ward-Level Severity Detail (IDA-assessed wards)
  - Pillar Scores by Province
  - SDR Evidence & Sources

NOTE: When IDA field assessment covers the remaining affected areas
(Isabel, Guadalcanal, Central), the SDR-derived severity in this workbook
will be substituted with IDA field-derived phases using the same framework.
"""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .core import BASE, SCENARIO_ORDER
from .population_baseline import (
    ADM1_POPULATION, SDR_AFFECTED_PROVINCES, SDR_SEVERITY_ESTIMATES,
    IDA_PROVINCE_SEVERITY, SEVERITY_SCALE, SEVERITY_PILLAR_WEIGHTS,
    get_province_pop, PROJECTION_YEAR,
)

# ── Paths ──

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
_TS = _NOW.strftime("%d%m%Y-%Hh%MCEST")

OUT_DIR = BASE / "output" / "maila-slb" / "aff-pop"
XLSX_OUT = OUT_DIR / f"Severity_Analysis_{_TS}.xlsx"

# ── Styling ──

HEADER_FONT = Font(name="Calibri", bold=True, size=10, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="2F5496")
DATA_FONT = Font(name="Calibri", size=10)
BOLD_FONT = Font(name="Calibri", bold=True, size=10)
NOTE_FONT = Font(name="Calibri", italic=True, size=9, color="808080")
THIN_BORDER = Border(
    left=Side("thin", color="D9D9D9"),
    right=Side("thin", color="D9D9D9"),
    top=Side("thin", color="D9D9D9"),
    bottom=Side("thin", color="D9D9D9"),
)

PHASE_FILLS = {
    5: PatternFill("solid", fgColor="E65100"),
    4: PatternFill("solid", fgColor="FF8A65"),
    3: PatternFill("solid", fgColor="FFB74D"),
    2: PatternFill("solid", fgColor="FFF9C4"),
    1: PatternFill("solid", fgColor="C8E6C9"),
}
PHASE_FONTS = {
    5: Font(name="Calibri", bold=True, size=10, color="FFFFFF"),
    4: Font(name="Calibri", bold=True, size=10),
    3: Font(name="Calibri", bold=True, size=10),
    2: Font(name="Calibri", size=10),
    1: Font(name="Calibri", size=10),
}
IDA_FILL = PatternFill("solid", fgColor="D9EAD3")
SDR_FILL = PatternFill("solid", fgColor="FFF2CC")


def _style_header(ws, row, cols):
    for col in range(1, cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def _auto_width(ws, min_width=10, max_width=50):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        width = min(max(max_len + 2, min_width), max_width)
        ws.column_dimensions[col_letter].width = width


def export_severity_excel(results, out_path=None):
    """Export severity analysis to Excel.

    Args:
        results: dict from compute_all_scenarios
        out_path: optional output path

    Returns:
        Path to written file
    """
    out = Path(out_path) if out_path else XLSX_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # ════════════════════════════════════════════════════════════════
    # Sheet 1: Severity Scale
    # ════════════════════════════════════════════════════════════════
    ws = wb.active
    ws.title = "Severity Scale"

    # Title
    ws.cell(row=1, column=1, value="SEVERITY PHASE SCALE — TC Maila (Solomon Islands)")
    ws.cell(row=1, column=1).font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws.merge_cells("A1:F1")

    ws.cell(row=2, column=1, value=(
        "JIAF-aligned 5-phase scale. Same framework used for IDA field and "
        "SDR-derived severity. When IDA covers remaining areas, SDR phases "
        "will be substituted."
    ))
    ws.cell(row=2, column=1).font = NOTE_FONT
    ws.merge_cells("A2:F2")

    # Headers
    row = 4
    headers = ["Phase", "Label", "Definition", "Housing Threshold",
               "Displacement Threshold", "WASH Threshold"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(headers))

    # Data
    for phase in (5, 4, 3, 2, 1):
        row += 1
        sc = SEVERITY_SCALE[phase]
        ws.cell(row=row, column=1, value=f"Phase {phase}")
        ws.cell(row=row, column=2, value=sc["label"])
        ws.cell(row=row, column=3, value=sc["definition"])
        ws.cell(row=row, column=4, value=sc["thresholds"]["housing"])
        ws.cell(row=row, column=5, value=sc["thresholds"]["displacement"])
        ws.cell(row=row, column=6, value=sc["thresholds"]["wash"])

        for c in range(1, 7):
            cell = ws.cell(row=row, column=c)
            cell.fill = PHASE_FILLS[phase]
            cell.font = PHASE_FONTS[phase]
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    # Pillar weights section
    row += 2
    ws.cell(row=row, column=1, value="PILLAR WEIGHTS")
    ws.cell(row=row, column=1).font = BOLD_FONT
    row += 1
    for c, h in enumerate(["Pillar", "Weight", "Scoring Basis"], 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, 3)

    pillar_desc = {
        "housing": ("Housing Damage", "% houses destroyed + major / total"),
        "displacement": ("Displacement", "Displaced pop / assessed pop"),
        "wash": ("WASH", "% records where water NOT safe"),
        "food_security": ("Food Security", "Worst food-supply duration"),
        "health": ("Health", "Avg (% no access, % no medicines)"),
        "mortality": ("Mortality", "Dead+missing per 1,000 pop"),
    }
    for pillar, weight in SEVERITY_PILLAR_WEIGHTS.items():
        row += 1
        desc = pillar_desc.get(pillar, (pillar, ""))
        ws.cell(row=row, column=1, value=desc[0])
        ws.cell(row=row, column=2, value=f"{weight*100:.0f}%")
        ws.cell(row=row, column=3, value=desc[1])
        for c in range(1, 4):
            ws.cell(row=row, column=c).font = DATA_FONT
            ws.cell(row=row, column=c).border = THIN_BORDER

    _auto_width(ws)

    # ════════════════════════════════════════════════════════════════
    # Sheet 2: Province Severity Summary
    # ════════════════════════════════════════════════════════════════
    ws = wb.create_sheet("Province Severity")

    ws.cell(row=1, column=1, value="PROVINCE-LEVEL SEVERITY CLASSIFICATION")
    ws.cell(row=1, column=1).font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws.merge_cells("A1:J1")

    ws.cell(row=2, column=1, value=(
        "Green = IDA field-derived (verified). Yellow = SDR-derived (interim, "
        "will be replaced when IDA available)."
    ))
    ws.cell(row=2, column=1).font = NOTE_FONT
    ws.merge_cells("A2:J2")

    row = 4
    headers = ["Province", "Phase", "Label", "Source", "Confidence",
               f"Pop {PROJECTION_YEAR}", "Housing", "Displacement", "WASH",
               "Food Security", "Health", "Mortality"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(headers))

    # IDA provinces
    for prov in ("Western", "Choiseul", "Rennell-Bell"):
        row += 1
        d = IDA_PROVINCE_SEVERITY[prov]
        ps = d["pillar_scores"]
        prov_pop = get_province_pop(prov, 2026)
        ws.cell(row=row, column=1, value=prov)
        ws.cell(row=row, column=2, value=d["overall_phase"])
        ws.cell(row=row, column=3, value=d["severity_label"])
        ws.cell(row=row, column=4, value="IDA Field")
        ws.cell(row=row, column=5, value=d["confidence"])
        ws.cell(row=row, column=6, value=prov_pop)
        ws.cell(row=row, column=7, value=ps.get("housing", ""))
        ws.cell(row=row, column=8, value=ps.get("displacement", ""))
        ws.cell(row=row, column=9, value=ps.get("wash", ""))
        ws.cell(row=row, column=10, value=ps.get("food_security", ""))
        ws.cell(row=row, column=11, value=ps.get("health", ""))
        ws.cell(row=row, column=12, value=ps.get("mortality", ""))
        for c in range(1, 13):
            cell = ws.cell(row=row, column=c)
            cell.fill = IDA_FILL
            cell.font = DATA_FONT
            cell.border = THIN_BORDER

    # SDR provinces
    for prov in ("Isabel", "Guadalcanal", "Central"):
        row += 1
        d = SDR_SEVERITY_ESTIMATES[prov]
        ps = d["pillar_scores"]
        prov_pop = get_province_pop(prov, 2026)
        ws.cell(row=row, column=1, value=prov)
        ws.cell(row=row, column=2, value=d["overall_phase"])
        ws.cell(row=row, column=3, value=d["severity_label"])
        ws.cell(row=row, column=4, value="SDR (interim)")
        ws.cell(row=row, column=5, value=d["confidence"])
        ws.cell(row=row, column=6, value=prov_pop)
        ws.cell(row=row, column=7, value=ps.get("housing", ""))
        ws.cell(row=row, column=8, value=ps.get("displacement", ""))
        ws.cell(row=row, column=9, value=ps.get("wash", ""))
        ws.cell(row=row, column=10, value=ps.get("food_security", ""))
        ws.cell(row=row, column=11, value=ps.get("health", ""))
        ws.cell(row=row, column=12, value=ps.get("mortality", ""))
        for c in range(1, 13):
            cell = ws.cell(row=row, column=c)
            cell.fill = SDR_FILL
            cell.font = DATA_FONT
            cell.border = THIN_BORDER

    # NOTE row
    row += 2
    ws.cell(row=row, column=1, value=(
        "NOTE: SDR-derived severity (yellow) is interim. When IDA field "
        "assessment is deployed to Isabel, Guadalcanal, and Central, these "
        "SDR estimates will be substituted with field-verified severity phases."
    ))
    ws.cell(row=row, column=1).font = Font(name="Calibri", bold=True, italic=True, size=10)
    ws.merge_cells(f"A{row}:L{row}")

    _auto_width(ws)

    # ════════════════════════════════════════════════════════════════
    # Sheet 3: Ward-Level Severity Detail
    # ════════════════════════════════════════════════════════════════
    ws = wb.create_sheet("Ward Severity Detail")

    ws.cell(row=1, column=1, value="WARD-LEVEL SEVERITY — IDA ASSESSED WARDS")
    ws.cell(row=1, column=1).font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws.merge_cells("A1:H1")

    row = 3
    headers = ["Ward", "Province", "Phase", "Pop Assessed",
               "Confidence", "Housing Score", "WASH Score", "Source"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(headers))

    # Get ward data from first scenario
    first_key = SCENARIO_ORDER[0]
    wards = sorted(results[first_key]["wards"],
                   key=lambda x: (x["province"], x["ward_name"]))

    for m in wards:
        row += 1
        ws.cell(row=row, column=1, value=m["ward_name"])
        ws.cell(row=row, column=2, value=m["province"])
        ws.cell(row=row, column=3, value=m["phase"])
        ws.cell(row=row, column=4, value=m["population"])
        ws.cell(row=row, column=5, value=m.get("confidence", ""))
        ws.cell(row=row, column=6, value=m.get("pillar_housing", ""))
        ws.cell(row=row, column=7, value=m.get("pillar_services", ""))
        ws.cell(row=row, column=8, value="IDA Field")

        phase = m["phase"]
        for c in range(1, 9):
            cell = ws.cell(row=row, column=c)
            cell.border = THIN_BORDER
            cell.font = DATA_FONT
            if phase in PHASE_FILLS:
                cell.fill = PHASE_FILLS[phase]
                cell.font = PHASE_FONTS[phase]

    _auto_width(ws)

    # ════════════════════════════════════════════════════════════════
    # Sheet 4: IDA Province Ward Phases
    # ════════════════════════════════════════════════════════════════
    ws = wb.create_sheet("IDA Ward Phases")

    ws.cell(row=1, column=1, value="IDA WARD-LEVEL PHASE CLASSIFICATION BY PROVINCE")
    ws.cell(row=1, column=1).font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws.merge_cells("A1:E1")

    row = 3
    headers = ["Province", "Ward", "Phase", "Justification", "Corroboration (SDR)"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(headers))

    for prov in ("Western", "Choiseul", "Rennell-Bell"):
        d = IDA_PROVINCE_SEVERITY[prov]
        for ward, phase in d.get("ward_phases", {}).items():
            row += 1
            ws.cell(row=row, column=1, value=prov)
            ws.cell(row=row, column=2, value=ward)
            ws.cell(row=row, column=3, value=phase)
            ws.cell(row=row, column=4, value=d["justification"][:100])
            corr = "; ".join(d.get("sdr_corroboration", [])[:2])
            ws.cell(row=row, column=5, value=corr)
            for c in range(1, 6):
                cell = ws.cell(row=row, column=c)
                cell.border = THIN_BORDER
                cell.font = DATA_FONT
                if phase in PHASE_FILLS:
                    cell.fill = PHASE_FILLS[phase]

    _auto_width(ws)

    # ════════════════════════════════════════════════════════════════
    # Sheet 5: SDR Evidence
    # ════════════════════════════════════════════════════════════════
    ws = wb.create_sheet("SDR Evidence")

    ws.cell(row=1, column=1, value="SDR EVIDENCE FOR GAP PROVINCES")
    ws.cell(row=1, column=1).font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws.merge_cells("A1:F1")

    ws.cell(row=2, column=1, value=(
        "When IDA field assessment data becomes available for these provinces, "
        "the SDR-derived severity below will be substituted with IDA "
        "field-derived phases."
    ))
    ws.cell(row=2, column=1).font = Font(name="Calibri", bold=True, italic=True, size=10)
    ws.merge_cells("A2:F2")

    row = 4
    headers = ["Province", "Sector", "SDR Indicator", "Pillar Score",
               "SDR Source", "Confidence"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=row, column=c, value=h)
    _style_header(ws, row, len(headers))

    for prov in ("Isabel", "Guadalcanal", "Central"):
        d = SDR_SEVERITY_ESTIMATES[prov]
        ps = d["pillar_scores"]
        indicators = d.get("sector_indicators", {})
        sources = d.get("sdr_sources_reviewed", [])
        source_str = "; ".join(sources[:2]) if sources else d["source"]

        for sector, detail in indicators.items():
            row += 1
            # Map sector name to pillar
            pillar_map = {
                "shelter": "housing", "health": "health",
                "education": "health", "wash": "wash",
                "food_security": "food_security", "protection": "displacement",
            }
            pillar_key = pillar_map.get(sector, sector)
            score = ps.get(pillar_key, "")

            ws.cell(row=row, column=1, value=prov)
            ws.cell(row=row, column=2, value=sector.replace("_", " ").title())
            ws.cell(row=row, column=3, value=detail)
            ws.cell(row=row, column=4, value=score)
            ws.cell(row=row, column=5, value=source_str[:80])
            ws.cell(row=row, column=6, value=d["confidence"])

            for c in range(1, 7):
                cell = ws.cell(row=row, column=c)
                cell.border = THIN_BORDER
                cell.font = DATA_FONT
                cell.fill = SDR_FILL

    _auto_width(ws)

    wb.save(str(out))
    print(f"  Severity Excel: {out}")
    return out
