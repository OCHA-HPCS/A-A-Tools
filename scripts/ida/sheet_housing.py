"""Sheet 6: Housing Analysis — damage breakdown by municipality."""

from collections import defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, si, geo,
    hdr_row, auto_w, add_pie,
)


def write(wb, sinlaku, pcm, totals):
    ws = wb.create_sheet("Housing Analysis")
    ws.sheet_properties.tabColor = "ED7D31"
    ws.cell(1, 1,
            "Housing Damage Analysis -- Sinlaku").font = TITLE_FONT
    h_h = ["P-code", "Municipality", "Region", "Sub-group",
           "Houses OK", "Minor", "Major", "Destroyed",
           "Total", "% Damaged"]
    hdr_row(ws, h_h, row=3)
    ri = 4
    h_agg = defaultdict(lambda: [0, 0, 0, 0])
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        h_agg[m][0] += si(x["h_ok"]) or 0
        h_agg[m][1] += si(x["h_minor"]) or 0
        h_agg[m][2] += si(x["h_major"]) or 0
        h_agg[m][3] += si(x["h_destroyed"]) or 0
    h_start = ri
    for m, (ok, mn, mj, ds) in sorted(h_agg.items()):
        total = ok + mn + mj + ds
        pct = (mn + mj + ds) / total * 100 if total > 0 else 0
        pc, rg, sg, mo = geo(m, pcm)
        ws.cell(ri, 1, pc).font = D_FONT
        ws.cell(ri, 2, m).font = D_FONT
        ws.cell(ri, 3, rg).font = D_FONT
        ws.cell(ri, 4, sg).font = D_FONT
        ws.cell(ri, 5, ok).font = D_FONT
        ws.cell(ri, 6, mn).font = D_FONT
        ws.cell(ri, 7, mj).font = D_FONT
        ws.cell(ri, 8, ds).font = D_FONT
        ws.cell(ri, 8).fill = RED_FILL if ds > 0 else GRN_FILL
        ws.cell(ri, 9, total).font = D_BOLD
        ws.cell(ri, 10, round(pct, 1)).font = D_FONT
        if pct > 80:
            ws.cell(ri, 10).fill = RED_FILL
        elif pct > 50:
            ws.cell(ri, 10).fill = YEL_FILL
        ri += 1
    if h_agg:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Housing Damage by Municipality"
        bar.y_axis.title = "Houses"
        bar.style = 10
        for ci in [6, 7, 8]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=3, max_row=ri - 1),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=2, min_row=h_start, max_row=ri - 1))
        bar.width = 24
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, "L3")
    # Overall pie
    ri += 2
    ws.cell(ri, 1, "Damage Level").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Houses").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    ws.cell(ri + 1, 1, "Undamaged")
    ws.cell(ri + 1, 2, totals["h_ok"])
    ws.cell(ri + 2, 1, "Minor")
    ws.cell(ri + 2, 2, totals["h_min"])
    ws.cell(ri + 3, 1, "Major")
    ws.cell(ri + 3, 2, totals["h_maj"])
    ws.cell(ri + 4, 1, "Destroyed")
    ws.cell(ri + 4, 2, totals["h_dst"])
    add_pie(ws, f"L{ri}", "Overall Housing Damage (Sinlaku)",
            Reference(ws, min_col=1, min_row=ri + 1, max_row=ri + 4),
            Reference(ws, min_col=2, min_row=ri, max_row=ri + 4))
    auto_w(ws, 10)
