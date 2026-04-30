"""Sheet: WFP Sat All Data — full WFP/Vantor AI damage assessment points."""

from openpyxl.utils import get_column_letter

from .core import (
    D_FONT, D_BOLD, TITLE_FONT, SUB_FONT, THIN, RED_FILL, YEL_FILL, GRN_FILL,
    hdr_row, auto_w, add_table,
)
from .satellite import classify_wfp_damage


def write(wb, wfp_rows):
    """Write the WFP satellite imagery all-data sheet.

    Parameters
    ----------
    wb : Workbook
    wfp_rows : list of dicts from spatial_join_wfp_adm2(load_wfp_csv())
    """
    ws = wb.create_sheet("WFP Sat All Data")
    ws.sheet_properties.tabColor = "4472C4"

    # Title row
    ws.cell(1, 1, "WFP / Vantor AI Damage Assessment — All Building Points").font = TITLE_FONT
    ws.cell(2, 1, "30cm Vantor imagery, zero-shot AI damage classification").font = SUB_FONT

    # Summary KPIs
    total = len(wfp_rows)
    damaged = sum(1 for r in wfp_rows if r.get("damage") == "True")
    cloudy = sum(1 for r in wfp_rows if r.get("is_cloudy", "0") != "0")
    hi_score = sum(1 for r in wfp_rows if float(r.get("damage_score", 0)) >= 0.70)
    ws.cell(4, 1, "Total Buildings Assessed:").font = D_BOLD
    ws.cell(4, 2, total).font = D_FONT
    ws.cell(5, 1, "Flagged Damaged (damage=True):").font = D_BOLD
    ws.cell(5, 2, damaged).font = D_FONT
    ws.cell(6, 1, "High Damage Score (>=0.70):").font = D_BOLD
    ws.cell(6, 2, hi_score).font = D_FONT
    ws.cell(7, 1, "Cloud-affected Points:").font = D_BOLD
    ws.cell(7, 2, cloudy).font = D_FONT

    # Data table
    rt = 9
    headers = [
        "ADM0 Name", "ADM0 P-code",
        "ADM1 Name", "ADM1 P-code",
        "Municipality (ADM2)", "P-code (ADM2)",
        "Damage Score", "Cloud Score", "Damage Grade",
        "Damage Flag", "Cloud Flag",
        "Latitude", "Longitude",
        "Building ID", "Plus Code",
    ]
    hdr_row(ws, headers, rt)

    GRADE_FILLS = {
        "Likely Damaged": RED_FILL,
        "Possibly Damaged": YEL_FILL,
        "Likely Undamaged": GRN_FILL,
    }

    for idx, rec in enumerate(wfp_rows, 1):
        rn = rt + idx
        score = float(rec.get("damage_score", 0))
        grade = classify_wfp_damage(score)
        adm2 = rec.get("ADM2_NAME", "")
        adm2_pc = rec.get("ADM2_PCODE", "")
        vals = [
            "Federated States of Micronesia",
            "FSM",
            "Chuuk",
            "FM02",
            adm2,
            adm2_pc,
            round(score, 4),
            round(float(rec.get("cloud_score", 0)), 6),
            grade,
            rec.get("damage", ""),
            "Yes" if rec.get("is_cloudy", "0") != "0" else "",
            rec.get("latitude", ""),
            rec.get("longitude", ""),
            rec.get("building_id", ""),
            rec.get("plus_code", ""),
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=rn, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN
        # Colour-code damage grade cell
        fill = GRADE_FILLS.get(grade)
        if fill:
            ws.cell(rn, 9).fill = fill

    ws.freeze_panes = f"A{rt + 1}"
    if wfp_rows:
        tbl_ref = f"A{rt}:{get_column_letter(len(headers))}{rt + len(wfp_rows)}"
        add_table(ws, tbl_ref, "WFPSatData")
    auto_w(ws, len(headers))
