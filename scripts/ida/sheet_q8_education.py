"""Q8: Education — school access, resumption safety by geo breakdown."""

from collections import Counter, defaultdict

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    geo, hdr_row, auto_w, add_pie, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q8 Education")
    ws.sheet_properties.tabColor = "FFC000"

    ws.cell(1, 1,
            "Section 8: Education — Sinlaku").font = TITLE_FONT

    # ═══ 8A: Record-level ═══
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Village", "Date",
        "School Access", "Safe to Resume?", "Details", "Comment",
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
            x.get("school_access", ""),
            x.get("edu_safe_resume", ""),
            x.get("edu_resume_details", ""),
            x.get("edu_comment", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        sa = x.get("school_access", "")
        if sa == "No":
            ws.cell(ri, 8).fill = RED_FILL
        elif sa == "Limited":
            ws.cell(ri, 8).fill = YEL_FILL
        elif sa == "Yes":
            ws.cell(ri, 8).fill = GRN_FILL
        sr = x.get("edu_safe_resume", "")
        if sr == "No":
            ws.cell(ri, 9).fill = RED_FILL
        elif sr == "Yes":
            ws.cell(ri, 9).fill = GRN_FILL
        ri += 1

    # ═══ 8B: Municipality aggregate ═══
    ri += 2
    ws.cell(ri, 1, "8B: School Access by Municipality").font = SUB_FONT
    ri += 1
    agg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Assessments", "Access: Yes", "Access: Limited", "Access: No",
             "Safe Resume: Yes", "Safe Resume: No"]
    hdr_row(ws, agg_h, row=ri)
    ri += 1
    muni = defaultdict(lambda: {
        "n": 0, "yes": 0, "limited": 0, "no": 0,
        "sr_yes": 0, "sr_no": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni[m]["n"] += 1
        sa = x.get("school_access", "")
        if sa == "Yes":
            muni[m]["yes"] += 1
        elif sa == "Limited":
            muni[m]["limited"] += 1
        elif sa == "No":
            muni[m]["no"] += 1
        sr = x.get("edu_safe_resume", "")
        if sr == "Yes":
            muni[m]["sr_yes"] += 1
        elif sr == "No":
            muni[m]["sr_no"] += 1

    muni_start = ri
    for m, d in sorted(muni.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo, d["n"],
                d["yes"], d["limited"], d["no"],
                d["sr_yes"], d["sr_no"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if d["no"] > d["yes"]:
            ws.cell(ri, 9).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # School access bar
    if muni_end >= muni_start:
        add_bar(ws, f"M{muni_start - 1}",
                "School Access by Municipality",
                Reference(ws, min_col=2, min_row=muni_start,
                          max_row=muni_end),
                Reference(ws, min_col=7, min_row=muni_start - 1,
                          max_row=muni_end),
                ytitle="Assessments", w=22, h=14)

    # ═══ 8C: Region aggregate ═══
    ri += 2
    ws.cell(ri, 1, "8C: School Access by Region").font = SUB_FONT
    ri += 1
    rh = ["Region", "Assessments", "Yes", "Limited", "No",
          "Safe Resume Yes", "Safe Resume No"]
    hdr_row(ws, rh, row=ri)
    ri += 1
    reg = defaultdict(lambda: {
        "n": 0, "yes": 0, "limited": 0, "no": 0,
        "sr_yes": 0, "sr_no": 0,
    })
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        reg[rg]["n"] += 1
        sa = x.get("school_access", "")
        if sa == "Yes":
            reg[rg]["yes"] += 1
        elif sa == "Limited":
            reg[rg]["limited"] += 1
        elif sa == "No":
            reg[rg]["no"] += 1
        sr = x.get("edu_safe_resume", "")
        if sr == "Yes":
            reg[rg]["sr_yes"] += 1
        elif sr == "No":
            reg[rg]["sr_no"] += 1

    for rg, d in sorted(reg.items()):
        vals = [rg, d["n"], d["yes"], d["limited"], d["no"],
                d["sr_yes"], d["sr_no"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 8D: School access pie ═══
    ri += 2
    sa_cnt = Counter(x.get("school_access") or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "School Access").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (k, v) in enumerate(sorted(sa_cnt.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Do Children Have Access to Schools?",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + len(sa_cnt)),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + len(sa_cnt)),
            w=14, h=10)

    # Safe to resume pie
    ri2 = pie_start + len(sa_cnt) + 3
    sr_cnt = Counter(x.get("edu_safe_resume") or "N/A" for x in sinlaku)
    ws.cell(ri2, 1, "Safe to Resume?").font = HDR_FONT
    ws.cell(ri2, 1).fill = HDR_FILL
    ws.cell(ri2, 2, "Count").font = HDR_FONT
    ws.cell(ri2, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(sr_cnt.items()), 1):
        ws.cell(ri2 + i, 1, k).font = D_FONT
        ws.cell(ri2 + i, 2, v).font = D_FONT
    add_pie(ws, f"D{ri2}", "Is It Safe to Resume Education?",
            Reference(ws, min_col=1, min_row=ri2 + 1,
                      max_row=ri2 + len(sr_cnt)),
            Reference(ws, min_col=2, min_row=ri2,
                      max_row=ri2 + len(sr_cnt)),
            w=14, h=10)

    auto_w(ws, len(headers))
