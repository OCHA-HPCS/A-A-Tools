"""Sheet 5: WASH — water source damage, clean water access, sanitation."""

from collections import Counter

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, YEL_FILL, ORG_FILL,
    SVC_FILLS, INFRA_FILLS, WRAP,
    ADMIN_HDRS_VILLAGE,
    si, hdr_row, auto_w, add_pie, add_bar, add_logo, add_table, admin_vals_rec,
)


def write(wb, recs):
    ws = wb.create_sheet("WASH Analysis")
    ws.sheet_properties.tabColor = "5B9BD5"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Water, Sanitation & Hygiene — TC Maila").font = TITLE_FONT
    r += 2

    # ── Community-level water infrastructure condition ──
    ws.cell(r, 1, "COMMUNAL WATER SOURCE CONDITION").font = SUB_FONT
    r += 1
    w_cond = Counter(
        (rec.get("water_infra_condition") or "N/A") for rec in recs)
    ws.cell(r, 1, "Condition").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    w_start = r
    for i, (k, v) in enumerate(sorted(w_cond.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = INFRA_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{w_start}", "Communal Water Source Condition",
            Reference(ws, min_col=1, min_row=w_start + 1,
                      max_row=w_start + len(w_cond)),
            Reference(ws, min_col=2, min_row=w_start,
                      max_row=w_start + len(w_cond)),
            w=14, h=10)

    # ── Service access: Clean Water ──  (after pie h=10)
    r = max(w_start + len(w_cond) + 3, w_start + 20) + 2
    ws.cell(r, 1, "CLEAN WATER SERVICE ACCESS").font = SUB_FONT
    r += 1
    svc_water = Counter(
        (rec.get("svc_water") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    sw_start = r
    for i, (k, v) in enumerate(sorted(svc_water.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{sw_start}", "Clean Water Availability (Service Access)",
            Reference(ws, min_col=1, min_row=sw_start + 1,
                      max_row=sw_start + len(svc_water)),
            Reference(ws, min_col=2, min_row=sw_start,
                      max_row=sw_start + len(svc_water)),
            w=14, h=10)

    # ── Sanitation service access ──  (after pie h=10)
    r = max(sw_start + len(svc_water) + 3, sw_start + 20) + 2
    ws.cell(r, 1, "SANITATION SERVICE ACCESS").font = SUB_FONT
    r += 1
    svc_sanit = Counter(
        (rec.get("svc_sanitation") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    ss_start = r
    for i, (k, v) in enumerate(sorted(svc_sanit.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{ss_start}", "Sanitation Access",
            Reference(ws, min_col=1, min_row=ss_start + 1,
                      max_row=ss_start + len(svc_sanit)),
            Reference(ws, min_col=2, min_row=ss_start,
                      max_row=ss_start + len(svc_sanit)),
            w=14, h=10)

    # ── Per-village detail table ──  (after pie h=10)
    r = max(ss_start + len(svc_sanit) + 3, ss_start + 20) + 2
    ws.cell(r, 1, "WASH DETAIL BY VILLAGE").font = SUB_FONT
    r += 1
    det_h = ADMIN_HDRS_VILLAGE + ["Water Source Condition",
             "Clean Water Access", "Sanitation Access"]
    det_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)  # admin column count
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        wc = rec.get("water_infra_condition") or ""
        ws.cell(r, ac + 1, wc).font = D_FONT
        ws.cell(r, ac + 1).alignment = WRAP
        fill = INFRA_FILLS.get(wc)
        if fill:
            ws.cell(r, ac + 1).fill = fill
        cw = rec.get("svc_water") or ""
        ws.cell(r, ac + 2, cw).font = D_FONT
        ws.cell(r, ac + 2).alignment = WRAP
        fill = SVC_FILLS.get(cw)
        if fill:
            ws.cell(r, ac + 2).fill = fill
        san = rec.get("svc_sanitation") or ""
        ws.cell(r, ac + 3, san).font = D_FONT
        ws.cell(r, ac + 3).alignment = WRAP
        fill = SVC_FILLS.get(san)
        if fill:
            ws.cell(r, ac + 3).fill = fill
        r += 1

    from openpyxl.utils import get_column_letter
    if r > det_hdr_r + 1:
        add_table(ws, f"A{det_hdr_r}:{get_column_letter(ac + 3)}{r - 1}", "WASHDetail")

    auto_w(ws, ac + 3)
