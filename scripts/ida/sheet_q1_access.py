"""Q1: Means of Access — road, boat, air, foot access by geographic breakdown."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    si, geo, hdr_row, auto_w, add_pie, add_bar, add_table,
)


def _bool(v):
    """Convert '1'/'True'/'Yes' → 1, else 0."""
    return 1 if str(v).strip() in ("1", "True", "Yes") else 0


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q1 Access")
    ws.sheet_properties.tabColor = "4472C4"

    ws.cell(1, 1, "Section 1: Means of Access — Sinlaku").font = TITLE_FONT
    ws.cell(2, 1,
            "Geographic breakdown of access modes reported per assessment"
            ).font = D_FONT

    # ── Record-level table ──
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Village", "Date",
        "Road", "Boat", "Air", "Foot Only", "Comment",
    ]
    hdr_row(ws, headers, row=4)

    ri = 5
    for x in sorted(sinlaku, key=lambda x: (
            x.get("region", ""), x.get("official") or x["municipality"])):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        vals = [
            pc, m, rg, sg, mo,
            x.get("village", ""), x.get("date_parsed", ""),
            _bool(x.get("access_road")),
            _bool(x.get("access_boat")),
            _bool(x.get("access_air")),
            _bool(x.get("access_foot")),
            x.get("access_comment", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    rec_end = ri - 1
    if rec_end >= 5:
        add_table(ws, f"A4:{chr(64+len(headers))}{rec_end}",
                  "AccessRecords", "TableStyleMedium2")

    # ── Municipality aggregate ──
    ri += 2
    ws.cell(ri, 1, "Access by Municipality").font = SUB_FONT
    ri += 1
    agg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Assessments", "Road", "Boat", "Air", "Foot Only",
             "% Road", "% Boat"]
    hdr_row(ws, agg_h, row=ri)
    ri += 1
    muni_data = defaultdict(lambda: {"n": 0, "road": 0, "boat": 0,
                                     "air": 0, "foot": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni_data[m]["n"] += 1
        muni_data[m]["road"] += _bool(x.get("access_road"))
        muni_data[m]["boat"] += _bool(x.get("access_boat"))
        muni_data[m]["air"] += _bool(x.get("access_air"))
        muni_data[m]["foot"] += _bool(x.get("access_foot"))

    muni_start = ri
    for m, d in sorted(muni_data.items()):
        pc, rg, sg, mo = geo(m, pcm)
        pct_road = round(d["road"] / d["n"] * 100, 1) if d["n"] else 0
        pct_boat = round(d["boat"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [pc, m, rg, sg, mo, d["n"],
                d["road"], d["boat"], d["air"], d["foot"],
                pct_road, pct_boat]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        # Highlight foot-only areas (no road, no boat)
        if d["road"] == 0 and d["boat"] == 0:
            for ci in range(1, len(vals) + 1):
                ws.cell(ri, ci).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # ── Bar chart: access modes by municipality ──
    if muni_end >= muni_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Access Modes by Municipality"
        bar.y_axis.title = "Assessments"
        bar.style = 10
        for ci in [7, 8, 9, 10]:
            bar.add_data(Reference(ws, min_col=ci,
                                   min_row=muni_start - 1,
                                   max_row=muni_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=muni_start,
                                     max_row=muni_end))
        bar.width = 22
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"N{muni_start - 1}")

    # ── Region aggregate ──
    ri += 2
    ws.cell(ri, 1, "Access by Region").font = SUB_FONT
    ri += 1
    reg_h = ["Region", "Assessments", "Road", "Boat", "Air", "Foot Only",
             "% Road", "% Boat"]
    hdr_row(ws, reg_h, row=ri)
    ri += 1
    reg_data = defaultdict(lambda: {"n": 0, "road": 0, "boat": 0,
                                    "air": 0, "foot": 0})
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        reg_data[rg]["n"] += 1
        reg_data[rg]["road"] += _bool(x.get("access_road"))
        reg_data[rg]["boat"] += _bool(x.get("access_boat"))
        reg_data[rg]["air"] += _bool(x.get("access_air"))
        reg_data[rg]["foot"] += _bool(x.get("access_foot"))

    reg_start = ri
    for rg, d in sorted(reg_data.items()):
        pct_road = round(d["road"] / d["n"] * 100, 1) if d["n"] else 0
        pct_boat = round(d["boat"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [rg, d["n"], d["road"], d["boat"], d["air"], d["foot"],
                pct_road, pct_boat]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ── Inner/Outer aggregate ──
    ri += 2
    ws.cell(ri, 1, "Access by Inner/Outer Islands").font = SUB_FONT
    ri += 1
    io_h = ["Inner/Outer", "Assessments", "Road", "Boat", "Air", "Foot Only",
            "% Road", "% Boat"]
    hdr_row(ws, io_h, row=ri)
    ri += 1
    io_data = defaultdict(lambda: {"n": 0, "road": 0, "boat": 0,
                                   "air": 0, "foot": 0})
    for x in sinlaku:
        mo = x.get("main_outer", "") or "Unknown"
        io_data[mo]["n"] += 1
        io_data[mo]["road"] += _bool(x.get("access_road"))
        io_data[mo]["boat"] += _bool(x.get("access_boat"))
        io_data[mo]["air"] += _bool(x.get("access_air"))
        io_data[mo]["foot"] += _bool(x.get("access_foot"))

    io_start = ri
    for mo_label, d in sorted(io_data.items()):
        pct_road = round(d["road"] / d["n"] * 100, 1) if d["n"] else 0
        pct_boat = round(d["boat"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [mo_label, d["n"], d["road"], d["boat"], d["air"], d["foot"],
                pct_road, pct_boat]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ── Summary pie chart of overall access types ──
    ri += 2
    total_road = sum(d["road"] for d in muni_data.values())
    total_boat = sum(d["boat"] for d in muni_data.values())
    total_air = sum(d["air"] for d in muni_data.values())
    total_foot = sum(d["foot"] for d in muni_data.values())
    ws.cell(ri, 1, "Access Type").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (lbl, val) in enumerate([
        ("Road", total_road), ("Boat", total_boat),
        ("Air", total_air), ("Foot Only", total_foot),
    ], 1):
        ws.cell(ri + i, 1, lbl).font = D_FONT
        ws.cell(ri + i, 2, val).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Overall Access Mode Distribution",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + 4),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + 4),
            w=14, h=10)

    auto_w(ws, len(headers))
