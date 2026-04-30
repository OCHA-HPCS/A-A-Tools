"""Sheet 4: Coverage — Chuuk + Yap P-codes x IDA coverage + gap analysis."""

from collections import defaultdict

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, THIN, PH_FILLS, PH_FONTS, si,
    hdr_row, auto_w, add_pie,
)


def write(wb, sinlaku, pcm):
    """Write Coverage sheet. Returns the set of covered P-codes."""
    ws = wb.create_sheet("Coverage")
    ws.sheet_properties.tabColor = "70AD47"
    ws.cell(1, 1,
            "Municipality P-code Cross-Reference "
            "with IDA Coverage (Chuuk + Yap)").font = TITLE_FONT
    p_h = ["P-code", "Official Name", "Region", "Sub-group", "Main/Outer",
           "Phase", "Pop 2024", "Pop 2023 Census",
           "IDA Records", "IDA Name(s)", "Status",
           "IDA Pop Collected", "IDA Dead", "IDA Injured", "Gap Note"]
    hdr_row(ws, p_h, row=3)
    pc_ida = defaultdict(list)
    for x in sinlaku:
        if x["pcode"]:
            pc_ida[x["pcode"]].append(x)
    covered = set()
    ri = 4
    for _, info in sorted(pcm.items(), key=lambda x: x[1]["pcode"]):
        pc = info["pcode"]
        ida = pc_ida.get(pc, [])
        has = len(ida) > 0
        if has:
            covered.add(pc)
        names = (", ".join(sorted(set(x["municipality"] for x in ida)))
                 if ida else "-")
        ida_pop = sum(si(x["pop"]) or 0 for x in ida)
        vals = [pc, info["name"], info["region"],
                info.get("sub_group", ""), info.get("main_outer", ""),
                info["phase"], info["pop24"], info.get("pop23", ""),
                len(ida), names, "Covered" if has else "NO IDA DATA",
                ida_pop,
                sum(si(x["dead"]) or 0 for x in ida),
                sum(si(x["injured"]) or 0 for x in ida),
                "" if has else "GAP - No field assessment"]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
        if info["phase"] in PH_FILLS:
            ws.cell(ri, 6).fill = PH_FILLS[info["phase"]]
            ws.cell(ri, 6).font = PH_FONTS[info["phase"]]
        ws.cell(ri, 10).fill = GRN_FILL if has else RED_FILL
        if not has:
            ws.cell(ri, 14).fill = RED_FILL
        ri += 1

    ri += 1
    ws.cell(ri, 1,
            f"Coverage: {len(covered)}/{len(pcm)} municipalities | "
            f"Gaps: {len(pcm) - len(covered)}").font = D_BOLD
    ri += 2
    ws.cell(ri, 1, "Coverage").font = HDR_FONT
    ws.cell(ri, 1).fill = HDR_FILL
    ws.cell(ri, 2, "Count").font = HDR_FONT
    ws.cell(ri, 2).fill = HDR_FILL
    ws.cell(ri + 1, 1, "Covered")
    ws.cell(ri + 1, 2, len(covered))
    ws.cell(ri + 2, 1, "No IDA Data")
    ws.cell(ri + 2, 2, len(pcm) - len(covered))
    add_pie(ws, f"D{ri}", "IDA Coverage of Affected Municipalities",
            Reference(ws, min_col=1, min_row=ri + 1, max_row=ri + 2),
            Reference(ws, min_col=2, min_row=ri, max_row=ri + 2))
    auto_w(ws, len(p_h))
    return covered
