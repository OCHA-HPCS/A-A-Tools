"""Q11: Security Concerns — safety issues, PWD access by geo breakdown."""

from collections import Counter, defaultdict

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT,
    HDR_FONT, HDR_FILL, RED_FILL, YEL_FILL, GRN_FILL,
    geo, hdr_row, auto_w, add_pie, add_bar,
)


def write(wb, sinlaku, pcm):
    ws = wb.create_sheet("Q11 Security")
    ws.sheet_properties.tabColor = "C00000"

    ws.cell(1, 1,
            "Section 11: Security Concerns — Sinlaku").font = TITLE_FONT

    # ═══ 11A: Record-level ═══
    headers = [
        "P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
        "Village", "Date",
        "Safety Concern", "PWD Access", "Comment",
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
            x.get("security_concern", ""),
            x.get("pwd_access", ""),
            x.get("security_comment", ""),
        ]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        sc = x.get("security_concern", "")
        if sc in ("Major Issues", "Not secure"):
            ws.cell(ri, 8).fill = RED_FILL
        elif sc == "Few Issues":
            ws.cell(ri, 8).fill = YEL_FILL
        elif sc == "None":
            ws.cell(ri, 8).fill = GRN_FILL
        pa = x.get("pwd_access", "")
        if pa == "No":
            ws.cell(ri, 9).fill = RED_FILL
        elif pa == "Limited":
            ws.cell(ri, 9).fill = YEL_FILL
        elif pa == "Yes":
            ws.cell(ri, 9).fill = GRN_FILL
        ri += 1

    # ═══ 11B: Municipality summary ═══
    ri += 2
    ws.cell(ri, 1, "11B: Security by Municipality").font = SUB_FONT
    ri += 1
    agg_h = ["P-code", "Municipality", "Region", "Sub-group", "Inner/Outer",
             "Assessments",
             "None", "Few Issues", "Major Issues", "Not Secure",
             "PWD: Yes", "PWD: Limited", "PWD: No"]
    hdr_row(ws, agg_h, row=ri)
    ri += 1
    muni = defaultdict(lambda: {
        "n": 0, "none": 0, "few": 0, "major": 0, "not_secure": 0,
        "pwd_yes": 0, "pwd_limited": 0, "pwd_no": 0,
    })
    for x in sinlaku:
        m = x.get("official") or x["municipality"]
        muni[m]["n"] += 1
        sc = x.get("security_concern", "")
        if sc == "None":
            muni[m]["none"] += 1
        elif sc == "Few Issues":
            muni[m]["few"] += 1
        elif sc == "Major Issues":
            muni[m]["major"] += 1
        elif sc == "Not secure":
            muni[m]["not_secure"] += 1
        pa = x.get("pwd_access", "")
        if pa == "Yes":
            muni[m]["pwd_yes"] += 1
        elif pa == "Limited":
            muni[m]["pwd_limited"] += 1
        elif pa == "No":
            muni[m]["pwd_no"] += 1

    muni_start = ri
    for m, d in sorted(muni.items()):
        pc, rg, sg, mo = geo(m, pcm)
        vals = [pc, m, rg, sg, mo, d["n"],
                d["none"], d["few"], d["major"], d["not_secure"],
                d["pwd_yes"], d["pwd_limited"], d["pwd_no"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        if d["major"] + d["not_secure"] > 0:
            ws.cell(ri, 9).fill = RED_FILL
            ws.cell(ri, 10).fill = RED_FILL
        ri += 1
    muni_end = ri - 1

    # ═══ 11C: Region summary ═══
    ri += 2
    ws.cell(ri, 1, "11C: Security by Region").font = SUB_FONT
    ri += 1
    rh = ["Region", "Assessments",
          "None", "Few Issues", "Major Issues", "Not Secure",
          "PWD: Yes", "PWD: Limited", "PWD: No"]
    hdr_row(ws, rh, row=ri)
    ri += 1
    reg = defaultdict(lambda: {
        "n": 0, "none": 0, "few": 0, "major": 0, "not_secure": 0,
        "pwd_yes": 0, "pwd_limited": 0, "pwd_no": 0,
    })
    for x in sinlaku:
        rg = x.get("region", "") or "Unknown"
        reg[rg]["n"] += 1
        sc = x.get("security_concern", "")
        if sc == "None":
            reg[rg]["none"] += 1
        elif sc == "Few Issues":
            reg[rg]["few"] += 1
        elif sc == "Major Issues":
            reg[rg]["major"] += 1
        elif sc == "Not secure":
            reg[rg]["not_secure"] += 1
        pa = x.get("pwd_access", "")
        if pa == "Yes":
            reg[rg]["pwd_yes"] += 1
        elif pa == "Limited":
            reg[rg]["pwd_limited"] += 1
        elif pa == "No":
            reg[rg]["pwd_no"] += 1

    for rg, d in sorted(reg.items()):
        vals = [rg, d["n"], d["none"], d["few"], d["major"], d["not_secure"],
                d["pwd_yes"], d["pwd_limited"], d["pwd_no"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(ri, ci, v).font = D_FONT
        ri += 1

    # ═══ 11D: Pies ═══
    ri += 2
    sc_cnt = Counter(x.get("security_concern") or "N/A" for x in sinlaku)
    ws.cell(ri, 1, "Safety Concern").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    pie_start = ri
    for i, (k, v) in enumerate(sorted(sc_cnt.items()), 1):
        ws.cell(ri + i, 1, k).font = D_FONT
        ws.cell(ri + i, 2, v).font = D_FONT
    add_pie(ws, f"D{pie_start}", "Safety & Security Concerns",
            Reference(ws, min_col=1, min_row=pie_start + 1,
                      max_row=pie_start + len(sc_cnt)),
            Reference(ws, min_col=2, min_row=pie_start,
                      max_row=pie_start + len(sc_cnt)),
            w=14, h=10)

    ri2 = pie_start + len(sc_cnt) + 3
    pwd_cnt = Counter(x.get("pwd_access") or "N/A" for x in sinlaku)
    ws.cell(ri2, 1, "PWD Access").font = HDR_FONT
    ws.cell(ri2, 1).fill = HDR_FILL
    ws.cell(ri2, 2, "Count").font = HDR_FONT
    ws.cell(ri2, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(pwd_cnt.items()), 1):
        ws.cell(ri2 + i, 1, k).font = D_FONT
        ws.cell(ri2 + i, 2, v).font = D_FONT
    add_pie(ws, f"D{ri2}", "PWD Safe Access to Services?",
            Reference(ws, min_col=1, min_row=ri2 + 1,
                      max_row=ri2 + len(pwd_cnt)),
            Reference(ws, min_col=2, min_row=ri2,
                      max_row=ri2 + len(pwd_cnt)),
            w=14, h=10)

    auto_w(ws, len(headers))
