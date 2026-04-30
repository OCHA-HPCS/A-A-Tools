"""Sheet 8: Food Security — agriculture disruption + food supply duration."""

from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, D_FONT, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, ORG_FILL, geo,
    hdr_row, auto_w, add_pie,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Food Security")
    ws.sheet_properties.tabColor = "70AD47"
    ws.cell(1, 1,
            "Food Security & Agriculture — Sinlaku").font = TITLE_FONT
    fs_h = ["P-code", "Municipality", "Region", "Sub-group",
            "Food Supply Duration",
            "Banana", "Breadfruit", "Coconut", "Taro/Yam",
            "Cassava", "Livestock", "Ag Comment"]
    hdr_row(ws, fs_h, row=3)
    ri = 4
    for x in sorted(sinlaku,
                     key=lambda x: x.get("official") or x["municipality"]):
        m = x.get("official") or x["municipality"]
        pc, rg, sg, mo = geo(m, pcm)
        ws.cell(ri, 1, pc).font = D_FONT
        ws.cell(ri, 2, m).font = D_FONT
        ws.cell(ri, 3, rg).font = D_FONT
        ws.cell(ri, 4, sg).font = D_FONT
        fd = x["food_dur"]
        ws.cell(ri, 5, fd).font = D_FONT
        if fd and "less than" in fd.lower():
            ws.cell(ri, 5).fill = RED_FILL
        elif fd and fd.lower().startswith("one"):
            ws.cell(ri, 5).fill = ORG_FILL
        elif fd and "two" in fd.lower():
            ws.cell(ri, 5).fill = YEL_FILL
        ag_fields = ["ag_banana", "ag_breadfruit", "ag_coconut", "ag_taro",
                     "ag_cassava", "ag_livestock"]
        for ci, af in enumerate(ag_fields, 6):
            val = x.get(af, "")
            ws.cell(ri, ci, val).font = D_FONT
            if val and ("severe" in val.lower() or "total" in val.lower()):
                ws.cell(ri, ci).fill = RED_FILL
            elif val and "moderate" in val.lower():
                ws.cell(ri, ci).fill = YEL_FILL
        ws.cell(ri, 12, x.get("ag_comment", "")).font = D_FONT
        ri += 1

    # Food duration pie
    ri += 2
    fd_cnt = Counter(x["food_dur"] or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "Food Duration").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    fd_start = ri
    for i, (k, v) in enumerate(sorted(fd_cnt.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"G{fd_start}", "Food Supply Duration",
            Reference(ws, min_col=1, min_row=fd_start + 1,
                      max_row=fd_start + len(fd_cnt)),
            Reference(ws, min_col=2, min_row=fd_start,
                      max_row=fd_start + len(fd_cnt)),
            w=14, h=10)

    # Agriculture disruption bar
    ri2 = fd_start + len(fd_cnt) + 3
    crops = ["Banana", "Breadfruit", "Coconut", "Taro/Yam",
             "Cassava", "Livestock"]
    crop_keys = ["ag_banana", "ag_breadfruit", "ag_coconut", "ag_taro",
                 "ag_cassava", "ag_livestock"]
    ws.cell(ri2, 1, "Crop").font = HDR_FONT
    ws.cell(ri2, 1).fill = HDR_FILL
    ws.cell(ri2, 2, "Severe/Total Loss").font = HDR_FONT
    ws.cell(ri2, 2).fill = HDR_FILL
    ws.cell(ri2, 3, "Moderate").font = HDR_FONT
    ws.cell(ri2, 3).fill = HDR_FILL
    ws.cell(ri2, 4, "Minor/None").font = HDR_FONT
    ws.cell(ri2, 4).fill = HDR_FILL
    ag_start = ri2
    for i, (crop, ck) in enumerate(zip(crops, crop_keys), 1):
        vals = [x.get(ck, "").lower() for x in sinlaku]
        sev = sum(1 for v in vals
                  if "severe" in v or "total" in v)
        mod = sum(1 for v in vals if "moderate" in v)
        other = sum(1 for v in vals
                    if v and "severe" not in v and "total" not in v
                    and "moderate" not in v)
        ws.cell(ri2 + i, 1, crop).font = D_FONT
        ws.cell(ri2 + i, 2, sev).font = D_FONT
        ws.cell(ri2 + i, 3, mod).font = D_FONT
        ws.cell(ri2 + i, 4, other).font = D_FONT
    if crops:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Agriculture Disruption by Crop"
        bar.y_axis.title = "Assessments"
        bar.style = 10
        for ci in [2, 3, 4]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=ag_start,
                          max_row=ag_start + len(crops)),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=ag_start + 1,
                      max_row=ag_start + len(crops)))
        bar.width = 18
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"I{ag_start}")
    auto_w(ws, len(fs_h))
