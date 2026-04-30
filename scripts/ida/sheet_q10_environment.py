"""Q10: Environmental Damage — aquaculture, forest degradation, other concerns."""

from collections import Counter, defaultdict

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    geo, hdr_row, auto_w, add_pie, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q10 Environment")
    ws.sheet_properties.tabColor = "548235"

    ws.cell(1, 1,
            "Section 10: Environmental Damage — Sinlaku").font = TITLE_FONT

    # ═══ 10A: Record-level ═══
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Village", "Date",
        "Aquaculture Damage?", "Aquaculture Facility",
        "Forest Degradation?", "Forest Location",
        "Other Concerns", "Comment",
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
            x.get("env_aquaculture", ""),
            x.get("env_aquaculture_name", ""),
            x.get("env_forest", ""),
            x.get("env_forest_name", ""),
            x.get("env_other", ""),
            x.get("env_comment", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if x.get("env_aquaculture") == "Yes":
            ws.cell(ri, 8).fill = RED_FILL
        if x.get("env_forest") == "Yes":
            ws.cell(ri, 10).fill = RED_FILL
        ri += 1

    # ═══ 10B: Municipality summary ═══
    ri += 2
    ws.cell(ri, 1, "10B: Environmental Damage by Municipality").font = SUB_FONT
    ri += 1
    agg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Assessments", "Aquaculture: Yes", "Forest: Yes",
             "Has Other Concerns"]
    hdr_row(ws, agg_h, row=ri)
    ri += 1
    muni = defaultdict(lambda: {"n": 0, "aqua": 0, "forest": 0, "other": 0})
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni[m]["n"] += 1
        if x.get("env_aquaculture") == "Yes":
            muni[m]["aqua"] += 1
        if x.get("env_forest") == "Yes":
            muni[m]["forest"] += 1
        if x.get("env_other", "").strip():
            muni[m]["other"] += 1

    muni_start = ri
    for m, d in sorted(muni.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo, d["n"],
                d["aqua"], d["forest"], d["other"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if d["aqua"] > 0:
            ws.cell(ri, 7).fill = RED_FILL
        if d["forest"] > 0:
            ws.cell(ri, 8).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # Bar chart
    if muni_end >= muni_start:
        add_bar(ws, f"K{muni_start - 1}",
                "Environmental Damage by Municipality",
                Reference(ws, min_col=2, min_row=muni_start,
                          max_row=muni_end),
                Reference(ws, min_col=7, min_row=muni_start - 1,
                          max_row=muni_end),
                ytitle="Reports", w=22, h=14)

    # ═══ 10C: Pies ═══
    ri += 2
    aqua_cnt = Counter(x.get("env_aquaculture") or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "Aquaculture Damage?").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (k, v) in enumerate(sorted(aqua_cnt.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Aquaculture Facilities Damaged?",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + len(aqua_cnt)),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + len(aqua_cnt)),
            w=14, h=10)

    ri2 = pie_start + len(aqua_cnt) + 3
    forest_cnt = Counter(x.get("env_forest") or "N/A" for x in sinlaku)
    ws.cell(ri2, 1, "Forest Degradation?").font = HDR_FONT
    ws.cell(ri2, 1).fill = HDR_FILL
    ws.cell(ri2, 2, "Count").font = HDR_FONT
    ws.cell(ri2, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(forest_cnt.items()), 1):
        ws.cell(ri2 + i, 1, k).font = D_FONT
        ws.cell(ri2 + i, 2, v).font = D_FONT
    add_pie(ws, f"D{ri2}", "Forest Degradation/Damage?",
            Reference(ws, min_col=1, min_row=ri2 + 1,
                      max_row=ri2 + len(forest_cnt)),
            Reference(ws, min_col=2, min_row=ri2,
                      max_row=ri2 + len(forest_cnt)),
            w=14, h=10)

    auto_w(ws, len(headers))
