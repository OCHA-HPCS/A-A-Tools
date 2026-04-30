"""Q2: Means of Communications — radio, phone, internet, satellite by geo."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    geo, hdr_row, auto_w, add_pie,
)


def _bool(v):
    return 1 if str(v).strip() in ("1", "True", "Yes") else 0


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q2 Communications")
    ws.sheet_properties.tabColor = "548235"

    ws.cell(1, 1,
            "Section 2: Means of Communications — Sinlaku").font = TITLE_FONT

    # ── Record-level ──
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Village", "Date",
        "Radio (HF/VHF)", "Phone", "Internet", "Satellite Phone",
        "Other", "Other Specify", "Comment",
    ]
    hdr_row(ws, headers, row=3)
    ri = 4
    for x in sorted(sinlaku, key=lambda x: (
            x.get("region", ""), x.get("official") or x["municipality"])):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        vals = [
            pc, m, rg, sg, mo,
            x.get("village", ""), x.get("date_parsed", ""),
            _bool(x.get("comm_radio")),
            _bool(x.get("comm_phone")),
            _bool(x.get("comm_internet")),
            _bool(x.get("comm_satellite")),
            _bool(x.get("comm_other")),
            x.get("comm_other_specify", ""),
            x.get("comm_comment", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ── Municipality aggregate ──
    ri += 2
    ws.cell(ri, 1, "Communications by Municipality").font = SUB_FONT
    ri += 1
    agg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Assessments", "Radio", "Phone", "Internet", "Satellite",
             "% Phone", "% Internet"]
    hdr_row(ws, agg_h, row=ri)
    ri += 1
    muni = defaultdict(lambda: {"n": 0, "radio": 0, "phone": 0,
                                "internet": 0, "sat": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni[m]["n"] += 1
        muni[m]["radio"] += _bool(x.get("comm_radio"))
        muni[m]["phone"] += _bool(x.get("comm_phone"))
        muni[m]["internet"] += _bool(x.get("comm_internet"))
        muni[m]["sat"] += _bool(x.get("comm_satellite"))

    muni_start = ri
    for m, d in sorted(muni.items()):
        pc, rg, sg, mo = geo(m, pcm)
        pp = round(d["phone"] / d["n"] * 100, 1) if d["n"] else 0
        pi = round(d["internet"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [pc, m, rg, sg, mo, d["n"],
                d["radio"], d["phone"], d["internet"], d["sat"],
                pp, pi]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        # Highlight areas with no phone and no internet
        if d["phone"] == 0 and d["internet"] == 0:
            for ci in range(1, len(vals) + 1):
                ws.cell(ri, ci).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # ── Bar chart ──
    if muni_end >= muni_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Communication Modes by Municipality"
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
    ws.cell(ri, 1, "Communications by Region").font = SUB_FONT
    ri += 1
    reg_h = ["Region", "Assessments", "Radio", "Phone", "Internet",
             "Satellite", "% Phone", "% Internet"]
    hdr_row(ws, reg_h, row=ri)
    ri += 1
    reg = defaultdict(lambda: {"n": 0, "radio": 0, "phone": 0,
                               "internet": 0, "sat": 0})
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        reg[rg]["n"] += 1
        reg[rg]["radio"] += _bool(x.get("comm_radio"))
        reg[rg]["phone"] += _bool(x.get("comm_phone"))
        reg[rg]["internet"] += _bool(x.get("comm_internet"))
        reg[rg]["sat"] += _bool(x.get("comm_satellite"))

    for rg, d in sorted(reg.items()):
        pp = round(d["phone"] / d["n"] * 100, 1) if d["n"] else 0
        pi = round(d["internet"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [rg, d["n"], d["radio"], d["phone"], d["internet"], d["sat"],
                pp, pi]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ── Inner/Outer aggregate ──
    ri += 2
    ws.cell(ri, 1, "Communications by Inner/Outer Islands").font = SUB_FONT
    ri += 1
    io_h = ["Inner/Outer", "Assessments", "Radio", "Phone", "Internet",
            "Satellite", "% Phone", "% Internet"]
    hdr_row(ws, io_h, row=ri)
    ri += 1
    io = defaultdict(lambda: {"n": 0, "radio": 0, "phone": 0,
                              "internet": 0, "sat": 0})
    for x in sinlaku:
        mo = x.get("main_outer", "") or "Unknown"
        io[mo]["n"] += 1
        io[mo]["radio"] += _bool(x.get("comm_radio"))
        io[mo]["phone"] += _bool(x.get("comm_phone"))
        io[mo]["internet"] += _bool(x.get("comm_internet"))
        io[mo]["sat"] += _bool(x.get("comm_satellite"))

    for lbl, d in sorted(io.items()):
        pp = round(d["phone"] / d["n"] * 100, 1) if d["n"] else 0
        pi = round(d["internet"] / d["n"] * 100, 1) if d["n"] else 0
        vals = [lbl, d["n"], d["radio"], d["phone"], d["internet"], d["sat"],
                pp, pi]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ── Overall pie ──
    ri += 2
    total = {"Radio": sum(d["radio"] for d in muni.values()),
             "Phone": sum(d["phone"] for d in muni.values()),
             "Internet": sum(d["internet"] for d in muni.values()),
             "Satellite": sum(d["sat"] for d in muni.values())}
    ws.cell(ri, 1, "Comm Type").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (lbl, val) in enumerate(total.items(), 1):
        ws.cell(ri + i, 1, lbl).font = D_FONT
        ws.cell(ri + i, 2, val).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Communication Mode Distribution",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + len(total)),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + len(total)),
            w=14, h=10)

    auto_w(ws, len(headers))
