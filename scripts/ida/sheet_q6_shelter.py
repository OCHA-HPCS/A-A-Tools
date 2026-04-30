"""Q6: Shelter — school, church, other shelters used for displaced population."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL,
    si, geo, hdr_row, auto_w, add_pie, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q6 Shelter")
    ws.sheet_properties.tabColor = "7030A0"

    ws.cell(1, 1,
            "Section 6: Shelter — Sinlaku").font = TITLE_FONT

    # ═══ 6A: Shelter Usage by Municipality ═══
    ws.cell(3, 1, "6A: Shelter Usage by Municipality").font = SUB_FONT
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "School Shelters", "Church Shelters", "Other Shelters",
        "Total Shelters", "Disp Pop",
    ]
    hdr_row(ws, headers, row=4)
    ri = 5
    muni_sh = defaultdict(lambda: {
        "school": 0, "church": 0, "other": 0, "dpop": 0, "n": 0,
        "school_names": [], "church_names": [], "other_names": [],
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        d = muni_sh[m]
        d["n"] += 1
        d["school"] += si(x.get("shelter_schools_n")) or 0
        d["church"] += si(x.get("shelter_churches_n")) or 0
        d["other"] += si(x.get("shelter_other_n")) or 0
        d["dpop"] += si(x.get("disp_pop")) or 0
        if x.get("shelter_schools_names"):
            d["school_names"].append(x["shelter_schools_names"])
        if x.get("shelter_churches_names"):
            d["church_names"].append(x["shelter_churches_names"])
        if x.get("shelter_other_names"):
            d["other_names"].append(x["shelter_other_names"])

    muni_start = ri
    for m, d in sorted(muni_sh.items()):
        pc, rg, sg, mo = geo(m, pcm)
        total = d["school"] + d["church"] + d["other"]
        vals = [pc, m, rg, sg, mo,
                d["school"], d["church"], d["other"], total, d["dpop"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if total == 0 and d["dpop"] > 0:
            for ci in range(1, len(vals) + 1):
                ws.cell(ri, ci).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # Shelter stacked bar by municipality
    if muni_end >= muni_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Shelter Types by Municipality"
        bar.y_axis.title = "Shelters"
        bar.style = 10
        for ci in [6, 7, 8]:
            bar.add_data(Reference(ws, min_col=ci,
                                   min_row=4, max_row=muni_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=muni_start,
                                     max_row=muni_end))
        bar.width = 22
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"L4")

    # ═══ 6B: Shelter Names ═══
    ri += 2
    ws.cell(ri, 1, "6B: Named Shelters in Use").font = SUB_FONT
    ri += 1
    name_h = ["Municipality", "Type", "Shelter Name"]
    hdr_row(ws, name_h, row=ri)
    ri += 1
    for m, d in sorted(muni_sh.items()):
        for name_list, stype in [
            (d["school_names"], "School"),
            (d["church_names"], "Church"),
            (d["other_names"], "Other"),
        ]:
            for raw in name_list:
                for name in raw.split(","):
                    name = name.strip()
                    if name:
                        ws.cell(ri, 1, m).font = D_FONT
                        ws.cell(ri, 2, stype).font = D_FONT
                        ws.cell(ri, 3, name).font = D_FONT
                        ri += 1

    # ═══ 6C: Regional Summary ═══
    ri += 2
    ws.cell(ri, 1, "6C: Shelter by Region").font = SUB_FONT
    ri += 1
    rh = ["Region", "School", "Church", "Other", "Total", "Disp Pop"]
    hdr_row(ws, rh, row=ri)
    ri += 1
    reg_sh = defaultdict(lambda: {"school": 0, "church": 0, "other": 0, "dpop": 0})
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        reg_sh[rg]["school"] += si(x.get("shelter_schools_n")) or 0
        reg_sh[rg]["church"] += si(x.get("shelter_churches_n")) or 0
        reg_sh[rg]["other"] += si(x.get("shelter_other_n")) or 0
        reg_sh[rg]["dpop"] += si(x.get("disp_pop")) or 0

    for rg, d in sorted(reg_sh.items()):
        total = d["school"] + d["church"] + d["other"]
        vals = [rg, d["school"], d["church"], d["other"], total, d["dpop"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 6D: Shelter type pie ═══
    ri += 2
    total_school = sum(d["school"] for d in muni_sh.values())
    total_church = sum(d["church"] for d in muni_sh.values())
    total_other = sum(d["other"] for d in muni_sh.values())
    ws.cell(ri, 1, "Shelter Type").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (lbl, val) in enumerate([
        ("School", total_school),
        ("Church", total_church),
        ("Other", total_other),
    ], 1):
        ws.cell(ri + i, 1, lbl).font = D_FONT
        ws.cell(ri + i, 2, val).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Shelter Type Distribution",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + 3),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + 3),
            w=14, h=10)

    auto_w(ws, len(headers))
