"""Sheet 10: Health & Wellbeing — casualties, health access, medicines."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, D_FONT, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, si, geo,
    hdr_row, auto_w, add_pie,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Health & Wellbeing")
    ws.sheet_properties.tabColor = "C00000"
    ws.cell(1, 1,
            "Health & Wellbeing -- Sinlaku").font = TITLE_FONT
    hw_h = ["P-code", "Municipality", "Region", "Sub-group",
            "Pop", "Sick", "Injured", "Missing", "Dead",
            "Health Access", "Psychosocial", "Medicines"]
    hdr_row(ws, hw_h, row=3)
    ri = 4
    hw_agg = defaultdict(lambda: {
        "pop": 0, "sick": 0, "inj": 0, "miss": 0, "dead": 0,
        "ha": [], "ps": [], "med": [],
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        hw_agg[m]["pop"] += si(x["pop"]) or 0
        hw_agg[m]["sick"] += si(x["sick"]) or 0
        hw_agg[m]["inj"] += si(x["injured"]) or 0
        hw_agg[m]["miss"] += si(x["missing"]) or 0
        hw_agg[m]["dead"] += si(x["dead"]) or 0
        if x["health_access"]:
            hw_agg[m]["ha"].append(x["health_access"])
        if x["psycho"]:
            hw_agg[m]["ps"].append(x["psycho"])
        if x["medicines"]:
            hw_agg[m]["med"].append(x["medicines"])
    hw_start = ri
    for m, d in sorted(hw_agg.items()):
        pc, rg, sg, mo = geo(m, pcm)
        ws.cell(ri, 1, pc).font = D_FONT
        ws.cell(ri, 2, m).font = D_FONT
        ws.cell(ri, 3, rg).font = D_FONT
        ws.cell(ri, 4, sg).font = D_FONT
        ws.cell(ri, 5, d["pop"]).font = D_FONT
        ws.cell(ri, 6, d["sick"]).font = D_FONT
        ws.cell(ri, 7, d["inj"]).font = D_FONT
        ws.cell(ri, 7).fill = YEL_FILL if d["inj"] > 0 else GRN_FILL
        ws.cell(ri, 8, d["miss"]).font = D_FONT
        ws.cell(ri, 8).fill = RED_FILL if d["miss"] > 0 else GRN_FILL
        ws.cell(ri, 9, d["dead"]).font = D_FONT
        ws.cell(ri, 9).fill = RED_FILL if d["dead"] > 0 else GRN_FILL
        ws.cell(ri, 10, "; ".join(set(d["ha"])) or "-").font = D_FONT
        if any(v == "No" for v in d["ha"]):
            ws.cell(ri, 10).fill = RED_FILL
        ws.cell(ri, 11, "; ".join(set(d["ps"])) or "-").font = D_FONT
        ws.cell(ri, 12, "; ".join(set(d["med"])) or "-").font = D_FONT
        if any("Not Available" in v for v in d["med"]):
            ws.cell(ri, 12).fill = RED_FILL
        ri += 1
    if hw_agg:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Casualties by Municipality"
        bar.y_axis.title = "People"
        bar.style = 10
        for ci in [6, 7, 8, 9]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=3, max_row=ri - 1),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=2, min_row=hw_start, max_row=ri - 1))
        bar.width = 22
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, "N3")
    # Health access pie
    ri += 2
    ha_cnt = Counter(x["health_access"] or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "Health Access").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    ha_start = ri
    for i, (k, v) in enumerate(sorted(ha_cnt.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"D{ha_start}", "Can People Access Health Services?",
            Reference(ws, min_col=1, min_row=ha_start + 1,
                      max_row=ha_start + len(ha_cnt)),
            Reference(ws, min_col=2, min_row=ha_start,
                      max_row=ha_start + len(ha_cnt)),
            w=12, h=9)
    auto_w(ws, 12)
