"""Sheet 9: Protection & Security — safety perceptions, fear reasons."""

from collections import Counter

from openpyxl.chart import Reference

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, WRAP,
    ADMIN_HDRS_VILLAGE,
    hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_rec,
)


def write(wb, recs):
    ws = wb.create_sheet("Protection & Security")
    ws.sheet_properties.tabColor = "7030A0"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Protection & Security — TC Maila").font = TITLE_FONT
    r += 2

    # ── Security Situation Observations ──
    ws.cell(r, 1, "SECURITY SITUATION DETAIL").font = SUB_FONT
    r += 1
    det_h = ADMIN_HDRS_VILLAGE + ["Security Observation"]
    sec_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        obs = rec.get("security_obs") or ""
        if not obs:
            continue
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        ws.cell(r, ac + 1, obs).font = D_FONT
        ws.cell(r, ac + 1).alignment = WRAP
        r += 1

    from openpyxl.utils import get_column_letter
    if r > sec_hdr_r + 1:
        add_table(ws, f"A{sec_hdr_r}:{get_column_letter(ac + 1)}{r - 1}", "SecurityDetail")

    # ── People seeking relief from other places ──
    r += 2
    ws.cell(r, 1, "PEOPLE SEEKING RELIEF FROM OTHER PLACES").font = SUB_FONT
    r += 1
    # Column 133 = Q43: Are there people from other places seeking relief
    other_ppl = Counter()
    for rec in recs:
        # The column for this is mapped via the raw row
        # We check presence in rec dict
        pass
    # Use the impact_comments for general summary
    r += 1
    ws.cell(r, 1, "GENERAL IMPACT COMMENTS").font = SUB_FONT
    r += 1
    comments_h = ADMIN_HDRS_VILLAGE + ["Impact Comment"]
    cmt_hdr_r = r
    hdr_row(ws, comments_h, row=r)
    r += 1
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        comment = rec.get("impact_comments") or ""
        if not comment:
            continue
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        ws.cell(r, ac + 1, comment).font = D_FONT
        ws.cell(r, ac + 1).alignment = WRAP
        r += 1

    if r > cmt_hdr_r + 1:
        add_table(ws, f"A{cmt_hdr_r}:{get_column_letter(ac + 1)}{r - 1}", "ImpactComments")

    auto_w(ws, ac + 1)
    ws.column_dimensions[chr(64 + ac + 1)].width = 60
