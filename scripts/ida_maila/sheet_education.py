"""Sheet 8: Education — school functionality, barriers to attendance."""

from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, SVC_FILLS,
    ADMIN_HDRS_VILLAGE,
    si, hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_rec,
)


def write(wb, recs):
    ws = wb.create_sheet("Education")
    ws.sheet_properties.tabColor = "FFC000"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Education — TC Maila").font = TITLE_FONT
    r += 2

    # ── School Functionality (Traffic Light) ──
    ws.cell(r, 1, "SCHOOL FUNCTIONALITY").font = SUB_FONT
    r += 1
    sf_cnt = Counter((rec.get("school_functioning") or "N/A") for rec in recs)
    ws.cell(r, 1, "Functioning?").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    sf_start = r
    status_fills = {"Yes": GRN_FILL, "No": RED_FILL, "Partially": YEL_FILL}
    for i, (k, v) in enumerate(sorted(sf_cnt.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = status_fills.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{sf_start}", "Are Schools Functioning?",
            Reference(ws, min_col=1, min_row=sf_start + 1,
                      max_row=sf_start + len(sf_cnt)),
            Reference(ws, min_col=2, min_row=sf_start,
                      max_row=sf_start + len(sf_cnt)),
            w=14, h=10)

    # ── Reasons for Non-Attendance (Funnel data) ──  (after pie h=10)
    r = max(sf_start + len(sf_cnt) + 3, sf_start + 20) + 2
    ws.cell(r, 1, "REASONS SCHOOLS NOT FUNCTIONING").font = SUB_FONT
    r += 1
    reason_keys = [
        ("Materials destroyed",          "school_reason_materials"),
        ("No water",                     "school_reason_water"),
        ("Homes affected",              "school_reason_homes"),
        ("Building damaged/destroyed",   "school_reason_building"),
        ("Road damage blocks access",    "school_reason_road"),
        ("Other",                        "school_reason_other"),
    ]
    ws.cell(r, 1, "Reason").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    rs_start = r
    for i, (label, key) in enumerate(reason_keys, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT
    # Bar chart (funnel-style)
    if reason_keys:
        bar = BarChart()
        bar.type = "bar"
        bar.title = "Reasons Schools Not Functioning"
        bar.y_axis.title = "Reason"
        bar.x_axis.title = "Communities"
        bar.style = 10
        bar.add_data(
            Reference(ws, min_col=2, min_row=rs_start,
                      max_row=rs_start + len(reason_keys)),
            titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=rs_start + 1,
                      max_row=rs_start + len(reason_keys)))
        bar.width = 20
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"E{rs_start}")

    # ── School Children Affected ──  (after bar h=12)
    _bar_end = rs_start + 24 if reason_keys else rs_start
    r = max(rs_start + len(reason_keys) + 3, _bar_end) + 2
    ws.cell(r, 1, "SCHOOL CHILDREN AFFECTED").font = SUB_FONT
    r += 1
    total_children = sum(si(rec.get("school_children_affected")) or 0
                         for rec in recs)
    ws.cell(r, 1, "Total School Children Affected").font = D_FONT
    ws.cell(r, 2, total_children).font = D_BOLD
    if total_children > 0:
        ws.cell(r, 2).fill = RED_FILL

    # ── Education Service Access ──
    r += 3
    ws.cell(r, 1, "EDUCATION SERVICE ACCESS").font = SUB_FONT
    r += 1
    svc_edu = Counter((rec.get("svc_education") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    se_start = r
    for i, (k, v) in enumerate(sorted(svc_edu.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{se_start}", "Education Service Access",
            Reference(ws, min_col=1, min_row=se_start + 1,
                      max_row=se_start + len(svc_edu)),
            Reference(ws, min_col=2, min_row=se_start,
                      max_row=se_start + len(svc_edu)),
            w=12, h=9)

    # ── Per-village detail table ──  (after pie h=9)
    r = max(se_start + len(svc_edu) + 3, se_start + 18) + 2
    ws.cell(r, 1, "EDUCATION DETAIL BY VILLAGE").font = SUB_FONT
    r += 1
    det_h = ADMIN_HDRS_VILLAGE + [
        "School Functioning", "Children Affected", "Education Access",
    ]
    det_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)
    status_fills = {"Yes": GRN_FILL, "No": RED_FILL, "Partially": YEL_FILL}
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        sf = rec.get("school_functioning") or ""
        ws.cell(r, ac + 1, sf).font = D_FONT
        fill = status_fills.get(sf)
        if fill:
            ws.cell(r, ac + 1).fill = fill
        ws.cell(r, ac + 2, si(rec.get("school_children_affected")) or 0).font = D_FONT
        ea = rec.get("svc_education") or ""
        ws.cell(r, ac + 3, ea).font = D_FONT
        fill = SVC_FILLS.get(ea)
        if fill:
            ws.cell(r, ac + 3).fill = fill
        r += 1

    from openpyxl.utils import get_column_letter
    if r > det_hdr_r + 1:
        add_table(ws, f"A{det_hdr_r}:{get_column_letter(ac + 3)}{r - 1}", "EducationDetail")

    auto_w(ws, ac + 3)
