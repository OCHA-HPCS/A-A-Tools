"""Sheet 3: Sinlaku Detail — field-level Chuuk data with JIAF phase colouring."""

from openpyxl.utils import get_column_letter

from .core import (
    TITLE_FONT, D_FONT, RED_FILL, THIN,
    PH_FILLS, PH_FONTS, si,
    hdr_row, auto_w, add_table,
)


def write(wb, sinlaku):
    ws = wb.create_sheet("Sinlaku Detail")
    ws.sheet_properties.tabColor = "4472C4"
    ws.cell(1, 1,
            "Typhoon Sinlaku -- IDA Field Assessments "
            "(Apr 2026)").font = TITLE_FONT
    s_h = [
        "Municipality", "Village", "Date", "P-code", "Phase",
        "Region", "Sub-group", "Main/Outer",
        "HH", "Pop", "Sick", "Injured", "Missing", "Dead",
        "Houses OK", "Minor", "Major", "Destroyed",
        "Disp HH", "Disp Pop", "Food Supply", "Water Safe", "Water Cook",
        "Soap", "Coping", "School Access", "Health Access", "Psychosocial",
        "Ag Banana", "Ag Breadfruit", "Ag Coconut", "Ag Taro",
        "Reporter", "Flags",
    ]
    hdr_row(ws, s_h, row=3)
    for idx, rec in enumerate(
            sorted(sinlaku, key=lambda x: x["date_parsed"]), 1):
        rn = idx + 3
        vals = [
            rec["municipality"], rec["village"], rec["date_parsed"],
            rec["pcode"], rec["phase"],
            rec["region"], rec["sub_group"], rec["main_outer"],
            si(rec["hh"]), si(rec["pop"]),
            si(rec["sick"]), si(rec["injured"]), si(rec["missing"]),
            si(rec["dead"]),
            si(rec["h_ok"]), si(rec["h_minor"]), si(rec["h_major"]),
            si(rec["h_destroyed"]),
            si(rec["disp_hh"]), si(rec["disp_pop"]),
            rec["food_dur"], rec["water_safe"], rec["water_cook"],
            rec["soap"], rec["coping"], rec["school_access"],
            rec["health_access"], rec["psycho"],
            rec["ag_banana"], rec["ag_breadfruit"], rec["ag_coconut"],
            rec["ag_taro"], rec["reporter"], rec["flags"],
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=rn, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN
        ph = rec["phase"]
        if isinstance(ph, int) and ph in PH_FILLS:
            ws.cell(rn, 5).fill = PH_FILLS[ph]
            ws.cell(rn, 5).font = PH_FONTS[ph]
        if rec["flags"]:
            ws.cell(rn, len(s_h)).fill = RED_FILL
    ws.freeze_panes = "A4"
    if len(sinlaku) > 0:
        tbl_ref = f"A3:{get_column_letter(len(s_h))}{len(sinlaku) + 3}"
        add_table(ws, tbl_ref, "SinlakuDetail")
    auto_w(ws, len(s_h))
