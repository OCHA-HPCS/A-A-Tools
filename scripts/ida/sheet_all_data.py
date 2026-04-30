"""Sheet 2: IDA All Data - Sinlaku — full record dump with autofilter table."""

from openpyxl.utils import get_column_letter

from .core import (
    D_FONT, RED_FILL, THIN, si,
    hdr_row, auto_w, add_table,
)


def write(wb, sinlaku):
    ws = wb.create_sheet("IDA All Data - Sinlaku")
    ws.sheet_properties.tabColor = "4472C4"
    all_h = [
        "Row", "Municipality (raw)", "Municipality (official)",
        "Village", "Date", "Disaster Name",
        "HH", "Pop", "Female", "Male",
        "Sick", "Injured", "Missing", "Dead",
        "Houses OK", "Houses Minor", "Houses Major", "Houses Destroyed",
        "Displaced HH", "Displaced Pop", "Displaced F", "Displaced M",
        "Food Supply", "Water Safe", "Water Cook", "Coping",
        "School Access", "Health Access", "Psychosocial", "Medicines",
        "Reporter", "Title", "Lat", "Lon",
        "P-code", "Match", "Phase", "Region", "Sub-group", "Main/Outer",
        "Pop 2024", "Pop 2023 Census", "Flags",
    ]
    hdr_row(ws, all_h)
    for idx, rec in enumerate(
            sorted(sinlaku, key=lambda x: x["date_parsed"]), 1):
        rn = idx + 1
        vals = [
            idx, rec["municipality"], rec.get("official") or "",
            rec["village"], rec["date_parsed"], rec["disaster_name"],
            si(rec["hh"]), si(rec["pop"]),
            si(rec["female"]), si(rec["male"]),
            si(rec["sick"]), si(rec["injured"]),
            si(rec["missing"]), si(rec["dead"]),
            si(rec["h_ok"]), si(rec["h_minor"]),
            si(rec["h_major"]), si(rec["h_destroyed"]),
            si(rec["disp_hh"]), si(rec["disp_pop"]),
            si(rec["disp_f"]), si(rec["disp_m"]),
            rec["food_dur"], rec["water_safe"],
            rec["water_cook"], rec["coping"],
            rec["school_access"], rec["health_access"],
            rec["psycho"], rec["medicines"],
            rec["reporter"], rec["reporter_title"],
            rec["lat"], rec["lon"],
            rec["pcode"], rec["match"], rec["phase"],
            rec["region"], rec["sub_group"], rec["main_outer"],
            rec["pop24"], rec["pop23"], rec["flags"],
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=rn, column=ci, value=v)
            c.font = D_FONT
            c.border = THIN
        if rec["flags"]:
            ws.cell(row=rn, column=len(all_h)).fill = RED_FILL
    ws.freeze_panes = "A2"
    if len(sinlaku) > 0:
        tbl_ref = f"A1:{get_column_letter(len(all_h))}{len(sinlaku) + 1}"
        add_table(ws, tbl_ref, "IDA_SinlakuData")
    auto_w(ws, len(all_h))
