"""Sheet 7: WASH Analysis — water, sanitation, hygiene indicators."""

from collections import Counter

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, D_FONT, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, geo,
    hdr_row, auto_w, add_pie,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("WASH Analysis")
    ws.sheet_properties.tabColor = "5B9BD5"
    ws.cell(1, 1,
            "Water, Sanitation & Hygiene -- Sinlaku").font = TITLE_FONT
    w_h = ["P-code", "Municipality", "Region", "Sub-group",
           "Water Safe", "Water Cook", "Soap", "Coping"]
    hdr_row(ws, w_h, row=3)
    ri = 4
    for x in sorted(sinlaku,
                     key=lambda x: x.get("official") or x["municipality"]):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        ws.cell(ri, 1, pc).font = D_FONT
        ws.cell(ri, 2, m).font = D_FONT
        ws.cell(ri, 3, rg).font = D_FONT
        ws.cell(ri, 4, sg).font = D_FONT
        wsv = x["water_safe"]
        ws.cell(ri, 5, wsv).font = D_FONT
        if wsv == "No":
            ws.cell(ri, 5).fill = RED_FILL
        elif wsv == "Yes":
            ws.cell(ri, 5).fill = GRN_FILL
        wcv = x["water_cook"]
        ws.cell(ri, 6, wcv).font = D_FONT
        if wcv == "No":
            ws.cell(ri, 6).fill = RED_FILL
        elif wcv == "Yes":
            ws.cell(ri, 6).fill = GRN_FILL
        sv = x["soap"]
        ws.cell(ri, 7, sv).font = D_FONT
        if sv == "No":
            ws.cell(ri, 7).fill = RED_FILL
        elif sv == "Yes":
            ws.cell(ri, 7).fill = GRN_FILL
        cp = x["coping"]
        ws.cell(ri, 8, cp).font = D_FONT
        if cp and "weak" in cp.lower():
            ws.cell(ri, 8).fill = RED_FILL
        ri += 1

    # Water safety pie
    ri += 2
    w_safe = Counter(x["water_safe"] or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "Water Safe?").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    w_start = ri
    for i, (k, v) in enumerate(sorted(w_safe.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"J{w_start}", "Is Water Safe to Drink?",
            Reference(ws, min_col=1, min_row=w_start + 1,
                      max_row=w_start + len(w_safe)),
            Reference(ws, min_col=2, min_row=w_start,
                      max_row=w_start + len(w_safe)),
            w=12, h=9)

    # Water for cooking pie
    ri2 = w_start + len(w_safe) + 3
    w_cook = Counter(x["water_cook"] or "N/A" for x in sinlaku)
    ws.cell(ri2, 1, "Water Cook?").font = HDR_FONT
    ws.cell(ri2, 1).fill = HDR_FILL
    ws.cell(ri2, 2, "Count").font = HDR_FONT
    ws.cell(ri2, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(w_cook.items()), 1):
        ws.cell(ri2 + i, 1, k).font = D_FONT
        ws.cell(ri2 + i, 2, v).font = D_FONT
    add_pie(ws, f"J{ri2}", "Is Water Safe for Cooking?",
            Reference(ws, min_col=1, min_row=ri2 + 1,
                      max_row=ri2 + len(w_cook)),
            Reference(ws, min_col=2, min_row=ri2,
                      max_row=ri2 + len(w_cook)),
            w=12, h=9)

    # Soap availability pie
    ri3 = ri2 + len(w_cook) + 3
    soap_cnt = Counter(x["soap"] or "N/A" for x in sinlaku)
    ws.cell(ri3, 1, "Soap Available?").font = HDR_FONT
    ws.cell(ri3, 1).fill = HDR_FILL
    ws.cell(ri3, 2, "Count").font = HDR_FONT
    ws.cell(ri3, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(soap_cnt.items()), 1):
        ws.cell(ri3 + i, 1, k).font = D_FONT
        ws.cell(ri3 + i, 2, v).font = D_FONT
    add_pie(ws, f"J{ri3}", "Soap & Water for Handwashing?",
            Reference(ws, min_col=1, min_row=ri3 + 1,
                      max_row=ri3 + len(soap_cnt)),
            Reference(ws, min_col=2, min_row=ri3,
                      max_row=ri3 + len(soap_cnt)),
            w=12, h=9)

    # Coping pie
    ri4 = ri3 + len(soap_cnt) + 3
    cp_cnt = Counter(x["coping"] or "N/A" for x in sinlaku)
    ws.cell(ri4, 1, "Coping Level").font = HDR_FONT
    ws.cell(ri4, 1).fill = HDR_FILL
    ws.cell(ri4, 2, "Count").font = HDR_FONT
    ws.cell(ri4, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(cp_cnt.items()), 1):
        ws.cell(ri4 + i, 1, k).font = D_FONT
        ws.cell(ri4 + i, 2, v).font = D_FONT
    add_pie(ws, f"J{ri4}", "Community Coping Level",
            Reference(ws, min_col=1, min_row=ri4 + 1,
                      max_row=ri4 + len(cp_cnt)),
            Reference(ws, min_col=2, min_row=ri4,
                      max_row=ri4 + len(cp_cnt)),
            w=12, h=9)
    auto_w(ws, 8)
