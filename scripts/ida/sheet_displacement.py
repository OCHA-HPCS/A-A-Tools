"""Sheet 9: Displacement — displaced population analysis by municipality."""

from collections import defaultdict

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, D_FONT, RED_FILL, YEL_FILL, si, geo,
    hdr_row, auto_w, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Displacement")
    ws.sheet_properties.tabColor = "7030A0"
    ws.cell(1, 1,
            "Displacement Analysis -- Sinlaku").font = TITLE_FONT
    dp_h = ["P-code", "Municipality", "Region", "Sub-group",
            "HH", "Pop", "Disp HH", "Disp Pop",
            "% Displaced"]
    hdr_row(ws, dp_h, row=3)
    ri = 4
    dp_agg = defaultdict(lambda: {"hh": 0, "pop": 0, "dhh": 0, "dpop": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        dp_agg[m]["hh"] += si(x["hh"]) or 0
        dp_agg[m]["pop"] += si(x["pop"]) or 0
        dp_agg[m]["dhh"] += si(x["disp_hh"]) or 0
        dp_agg[m]["dpop"] += si(x["disp_pop"]) or 0
    dp_start = ri
    for m, d in sorted(dp_agg.items()):
        pct = d["dpop"] / d["pop"] * 100 if d["pop"] > 0 else 0
        pc, rg, sg, mo = geo(m, pcm)
        ws.cell(ri, 1, pc).font = D_FONT
        ws.cell(ri, 2, m).font = D_FONT
        ws.cell(ri, 3, rg).font = D_FONT
        ws.cell(ri, 4, sg).font = D_FONT
        ws.cell(ri, 5, d["hh"]).font = D_FONT
        ws.cell(ri, 6, d["pop"]).font = D_FONT
        ws.cell(ri, 7, d["dhh"]).font = D_FONT
        ws.cell(ri, 8, d["dpop"]).font = D_FONT
        ws.cell(ri, 9, round(pct, 1)).font = D_FONT
        if pct > 50:
            ws.cell(ri, 9).fill = RED_FILL
        elif pct > 20:
            ws.cell(ri, 9).fill = YEL_FILL
        ri += 1
    if dp_agg:
        add_bar(ws, "K3", "Displaced Population by Municipality",
                Reference(ws, min_col=2, min_row=dp_start,
                          max_row=ri - 1),
                Reference(ws, min_col=8, min_row=3, max_row=ri - 1),
                ytitle="Displaced Pop")
    auto_w(ws, 9)
