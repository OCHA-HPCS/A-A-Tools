"""Q3: Demographics Detail — age/sex disaggregation, PWD, well-being."""

from collections import defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    si, geo, hdr_row, auto_w, add_pie, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q3 Demographics")
    ws.sheet_properties.tabColor = "BF8F00"

    ws.cell(1, 1,
            "Section 3: Demographics Disaggregation — Sinlaku"
            ).font = TITLE_FONT

    # ═══ 3A: Age-Sex Pyramid by Municipality ═══
    ws.cell(3, 1, "3A: Age-Sex Disaggregation by Municipality").font = SUB_FONT
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "HH", "Pop", "Female", "Male",
        "F 0-5", "F 6-17", "F 18-54", "F 55+",
        "M 0-5", "M 6-17", "M 18-54", "M 55+",
    ]
    hdr_row(ws, headers, row=4)
    ri = 5

    muni_demo = defaultdict(lambda: {
        "hh": 0, "pop": 0, "f": 0, "m": 0,
        "fc": 0, "fa": 0, "fad": 0, "fe": 0,
        "mc": 0, "ma": 0, "mad": 0, "me": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        d = muni_demo[m]
        d["hh"] += si(x.get("hh")) or 0
        d["pop"] += si(x.get("pop")) or 0
        d["f"] += si(x.get("female")) or 0
        d["m"] += si(x.get("male")) or 0
        d["fc"] += si(x.get("f_child")) or 0
        d["fa"] += si(x.get("f_adolescent")) or 0
        d["fad"] += si(x.get("f_adult")) or 0
        d["fe"] += si(x.get("f_elderly")) or 0
        d["mc"] += si(x.get("m_child")) or 0
        d["ma"] += si(x.get("m_adolescent")) or 0
        d["mad"] += si(x.get("m_adult")) or 0
        d["me"] += si(x.get("m_elderly")) or 0

    demo_start = ri
    for m, d in sorted(muni_demo.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo,
                d["hh"], d["pop"], d["f"], d["m"],
                d["fc"], d["fa"], d["fad"], d["fe"],
                d["mc"], d["ma"], d["mad"], d["me"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1
    demo_end = ri - 1

    # Age-sex bar chart
    if demo_end >= demo_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Population Age-Sex by Municipality"
        bar.y_axis.title = "People"
        bar.style = 10
        for ci in range(10, 18):  # F 0-5 through M 55+
            bar.add_data(Reference(ws, min_col=ci, min_row=4,
                                   max_row=demo_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=demo_start,
                                     max_row=demo_end))
        bar.width = 26
        bar.height = 14
        ws.add_chart(bar, f"R4")

    # ═══ 3B: Age-Sex by Region ═══
    ri += 2
    ws.cell(ri, 1, "3B: Age-Sex by Region").font = SUB_FONT
    ri += 1
    reg_h = ["Region", "HH", "Pop", "Female", "Male",
             "F 0-5", "F 6-17", "F 18-54", "F 55+",
             "M 0-5", "M 6-17", "M 18-54", "M 55+"]
    hdr_row(ws, reg_h, row=ri)
    ri += 1
    reg_demo = defaultdict(lambda: {
        "hh": 0, "pop": 0, "f": 0, "m": 0,
        "fc": 0, "fa": 0, "fad": 0, "fe": 0,
        "mc": 0, "ma": 0, "mad": 0, "me": 0,
    })
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        d = reg_demo[rg]
        d["hh"] += si(x.get("hh")) or 0
        d["pop"] += si(x.get("pop")) or 0
        d["f"] += si(x.get("female")) or 0
        d["m"] += si(x.get("male")) or 0
        d["fc"] += si(x.get("f_child")) or 0
        d["fa"] += si(x.get("f_adolescent")) or 0
        d["fad"] += si(x.get("f_adult")) or 0
        d["fe"] += si(x.get("f_elderly")) or 0
        d["mc"] += si(x.get("m_child")) or 0
        d["ma"] += si(x.get("m_adolescent")) or 0
        d["mad"] += si(x.get("m_adult")) or 0
        d["me"] += si(x.get("m_elderly")) or 0

    reg_start = ri
    for rg, d in sorted(reg_demo.items()):
        vals = [rg, d["hh"], d["pop"], d["f"], d["m"],
                d["fc"], d["fa"], d["fad"], d["fe"],
                d["mc"], d["ma"], d["mad"], d["me"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 3C: Inner/Outer ═══
    ri += 2
    ws.cell(ri, 1, "3C: Age-Sex by Inner/Outer Islands").font = SUB_FONT
    ri += 1
    hdr_row(ws, ["Inner/Outer"] + reg_h[1:], row=ri)
    ri += 1
    io_demo = defaultdict(lambda: {
        "hh": 0, "pop": 0, "f": 0, "m": 0,
        "fc": 0, "fa": 0, "fad": 0, "fe": 0,
        "mc": 0, "ma": 0, "mad": 0, "me": 0,
    })
    for x in sinlaku:
        mo = x.get("main_outer", "") or "Unknown"
        d = io_demo[mo]
        d["hh"] += si(x.get("hh")) or 0
        d["pop"] += si(x.get("pop")) or 0
        d["f"] += si(x.get("female")) or 0
        d["m"] += si(x.get("male")) or 0
        d["fc"] += si(x.get("f_child")) or 0
        d["fa"] += si(x.get("f_adolescent")) or 0
        d["fad"] += si(x.get("f_adult")) or 0
        d["fe"] += si(x.get("f_elderly")) or 0
        d["mc"] += si(x.get("m_child")) or 0
        d["ma"] += si(x.get("m_adolescent")) or 0
        d["mad"] += si(x.get("m_adult")) or 0
        d["me"] += si(x.get("m_elderly")) or 0

    for lbl, d in sorted(io_demo.items()):
        vals = [lbl, d["hh"], d["pop"], d["f"], d["m"],
                d["fc"], d["fa"], d["fad"], d["fe"],
                d["mc"], d["ma"], d["mad"], d["me"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 3D: People with Disabilities / Special Needs ═══
    ri += 2
    ws.cell(ri, 1, "3D: People with Disability (PWD) & Special Needs").font = SUB_FONT
    ri += 1
    pwd_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Pop", "Pregnant/BF", "PWD Blind/Deaf", "PWD Immobile",
             "PWD Other", "PWD Total", "% PWD"]
    hdr_row(ws, pwd_h, row=ri)
    ri += 1
    muni_pwd = defaultdict(lambda: {
        "pop": 0, "preg": 0, "blind": 0, "immob": 0, "other": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        d = muni_pwd[m]
        d["pop"] += si(x.get("pop")) or 0
        d["preg"] += si(x.get("pregnant_bf")) or 0
        d["blind"] += si(x.get("pwd_blind_deaf")) or 0
        d["immob"] += si(x.get("pwd_immobile")) or 0
        d["other"] += si(x.get("pwd_other")) or 0

    pwd_start = ri
    for m, d in sorted(muni_pwd.items()):
        pc, rg, sg, mo = geo(m, pcm)
        total_pwd = d["blind"] + d["immob"] + d["other"]
        pct = round(total_pwd / d["pop"] * 100, 1) if d["pop"] else 0
        vals = [pc, m, rg, sg, mo,
                d["pop"], d["preg"], d["blind"], d["immob"], d["other"],
                total_pwd, pct]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if pct > 10:
            ws.cell(ri, 12).fill = RED_FILL
        elif pct > 5:
            ws.cell(ri, 12).fill = YEL_FILL
        ri += 1
    pwd_end = ri - 1

    # PWD stacked bar
    if pwd_end >= pwd_start:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "PWD by Municipality"
        bar.y_axis.title = "People"
        bar.style = 10
        for ci in [8, 9, 10]:  # blind, immobile, other
            bar.add_data(Reference(ws, min_col=ci,
                                   min_row=pwd_start - 1,
                                   max_row=pwd_end),
                         titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=2, min_row=pwd_start,
                                     max_row=pwd_end))
        bar.width = 22
        bar.height = 12
        ws.add_chart(bar, f"N{pwd_start - 1}")

    # ═══ 3E: Well-being Concerns ═══
    ri += 2
    ws.cell(ri, 1, "3E: Immediate Well-being Concerns").font = SUB_FONT
    ri += 1
    wb_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
            "Pop", "Sick", "Injured", "Missing", "Dead",
            "Well-being Concern"]
    hdr_row(ws, wb_h, row=ri)
    ri += 1
    muni_wb = defaultdict(lambda: {
        "pop": 0, "sick": 0, "inj": 0, "miss": 0, "dead": 0,
        "concern": [],
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        d = muni_wb[m]
        d["pop"] += si(x.get("pop")) or 0
        d["sick"] += si(x.get("sick")) or 0
        d["inj"] += si(x.get("injured")) or 0
        d["miss"] += si(x.get("missing")) or 0
        d["dead"] += si(x.get("dead")) or 0
        if x.get("wellbeing_concern"):
            d["concern"].append(x["wellbeing_concern"])

    for m, d in sorted(muni_wb.items()):
        pc, rg, sg, mo = geo(m, pcm)
        concern_str = "; ".join(set(d["concern"])) or "-"
        vals = [pc, m, rg, sg, mo,
                d["pop"], d["sick"], d["inj"], d["miss"], d["dead"],
                concern_str]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if d["dead"] > 0:
            ws.cell(ri, 10).fill = RED_FILL
        if d["miss"] > 0:
            ws.cell(ri, 9).fill = RED_FILL
        ri += 1

    # ═══ 3F: Displaced Settlement Type ═══
    ri += 2
    ws.cell(ri, 1,
            "3F: Where Are Displaced People Staying?").font = SUB_FONT
    ri += 1
    ds_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
            "Disp Pop", "Relatives/Friends", "Church", "Shelter/School",
            "Left Village", "Other Shelter"]
    hdr_row(ws, ds_h, row=ri)
    ri += 1
    muni_ds = defaultdict(lambda: {
        "dpop": 0, "rel": 0, "church": 0, "school": 0,
        "left": 0, "other": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        d = muni_ds[m]
        d["dpop"] += si(x.get("disp_pop")) or 0
        d["rel"] += si(x.get("disp_relatives")) or 0
        d["church"] += si(x.get("disp_church")) or 0
        d["school"] += si(x.get("disp_shelter_school")) or 0
        d["left"] += si(x.get("disp_left")) or 0
        d["other"] += si(x.get("disp_other_shelter")) or 0

    ds_start = ri
    for m, d in sorted(muni_ds.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo,
                d["dpop"], d["rel"], d["church"], d["school"],
                d["left"], d["other"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1
    ds_end = ri - 1

    # Settlement type pie
    if ds_end >= ds_start:
        totals = {
            "Relatives/Friends": sum(d["rel"] for d in muni_ds.values()),
            "Church": sum(d["church"] for d in muni_ds.values()),
            "Shelter/School": sum(d["school"] for d in muni_ds.values()),
            "Left Village": sum(d["left"] for d in muni_ds.values()),
            "Other": sum(d["other"] for d in muni_ds.values()),
        }
        ri += 2
        ws.cell(ri, 1, "Settlement Type").font = HDR_FONT
        ws.cell(ri, 1).fill = HDR_FILL
        ws.cell(ri, 2, "People").font = HDR_FONT
        ws.cell(ri, 2).fill = HDR_FILL
        pie_start = ri
        for i, (lbl, val) in enumerate(totals.items(), 1):
            ws.cell(ri + i, 1, lbl).font = D_FONT
            ws.cell(ri + i, 2, val).font = D_FONT
        add_pie(ws, f"D{pie_start}",
                "Displaced Population by Settlement Type",
                Reference(ws, min_col=1, min_row=pie_start + 1,
                          max_row=pie_start + len(totals)),
                Reference(ws, min_col=2, min_row=pie_start,
                          max_row=pie_start + len(totals)),
                w=14, h=10)

    auto_w(ws, 17)
