"""Sheet 10: Infrastructure — road/bridge/wharf/church status + services access matrix."""

from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, ORG_FILL, GRN_FILL,
    SVC_FILLS, SVC_COLS, INFRA_FILLS, INFRA_COLS, WRAP,
    ADMIN_HDRS_VILLAGE,
    hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_rec,
)


def write(wb, recs):
    ws = wb.create_sheet("Infrastructure")
    ws.sheet_properties.tabColor = "808080"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Infrastructure & Services — TC Maila").font = TITLE_FONT
    r += 2

    # ── Infrastructure Condition Summary (Traffic Light Gauges) ──
    ws.cell(r, 1, "INFRASTRUCTURE CONDITION").font = SUB_FONT
    r += 1
    for col_key, label in INFRA_COLS:
        ws.cell(r, 1, label).font = D_BOLD
        r += 1
        cond = Counter((rec.get(col_key) or "N/A") for rec in recs)
        ws.cell(r, 1, "Condition").font = HDR_FONT
        ws.cell(r, 1).fill = HDR_FILL
        ws.cell(r, 2, "Communities").font = HDR_FONT
        ws.cell(r, 2).fill = HDR_FILL
        sect_start = r
        for i, (k, v) in enumerate(sorted(cond.items()), 1):
            ws.cell(r + i, 1, k).font = D_FONT
            ws.cell(r + i, 2, v).font = D_FONT
            fill = INFRA_FILLS.get(k)
            if fill:
                ws.cell(r + i, 1).fill = fill
        add_pie(ws, f"E{sect_start}", f"{label} Condition",
                Reference(ws, min_col=1, min_row=sect_start + 1,
                          max_row=sect_start + len(cond)),
                Reference(ws, min_col=2, min_row=sect_start,
                          max_row=sect_start + len(cond)),
                w=12, h=9)
        r = max(sect_start + len(cond) + 3, sect_start + 18) + 2  # after pie h=9

    # ── Services Access Matrix (Traffic Light) ──
    ws.cell(r, 1, "SERVICES ACCESS MATRIX").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Service").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Severe").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    ws.cell(r, 3, "Moderate").font = HDR_FONT
    ws.cell(r, 3).fill = HDR_FILL
    ws.cell(r, 4, "Low").font = HDR_FONT
    ws.cell(r, 4).fill = HDR_FILL
    ws.cell(r, 5, "No Problem").font = HDR_FONT
    ws.cell(r, 5).fill = HDR_FILL
    ws.cell(r, 6, "N/A").font = HDR_FONT
    ws.cell(r, 6).fill = HDR_FILL
    svc_start = r
    r += 1
    for col_key, label in SVC_COLS:
        cnt = Counter((rec.get(col_key) or "N/A") for rec in recs)
        ws.cell(r, 1, label).font = D_FONT
        ws.cell(r, 2, cnt.get("Severe", 0)).font = D_FONT
        if cnt.get("Severe", 0) > 0:
            ws.cell(r, 2).fill = RED_FILL
        ws.cell(r, 3, cnt.get("Moderate", 0)).font = D_FONT
        if cnt.get("Moderate", 0) > 0:
            ws.cell(r, 3).fill = ORG_FILL
        ws.cell(r, 4, cnt.get("Low", 0)).font = D_FONT
        if cnt.get("Low", 0) > 0:
            ws.cell(r, 4).fill = YEL_FILL
        ws.cell(r, 5, cnt.get("No Problem", 0)).font = D_FONT
        if cnt.get("No Problem", 0) > 0:
            ws.cell(r, 5).fill = GRN_FILL
        ws.cell(r, 6, cnt.get("N/A", 0)).font = D_FONT
        r += 1

    # Stacked bar for services access
    n_svcs = len(SVC_COLS)
    if n_svcs:
        bar = BarChart()
        bar.type = "bar"
        bar.grouping = "stacked"
        bar.title = "Services Access by Severity"
        bar.y_axis.title = "Service"
        bar.x_axis.title = "Communities"
        bar.style = 10
        for ci in [2, 3, 4, 5]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=svc_start,
                          max_row=svc_start + n_svcs),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=svc_start + 1,
                      max_row=svc_start + n_svcs))
        bar.width = 24
        bar.height = 16
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"H{svc_start}")

    # ── Per-village infrastructure detail ──  (after stacked bar h=16)
    _bar_end = svc_start + 32 if n_svcs else 0
    r = max(r + 2, _bar_end) + 2
    ws.cell(r, 1, "INFRASTRUCTURE DETAIL BY VILLAGE").font = SUB_FONT
    r += 1
    det_h = ADMIN_HDRS_VILLAGE + [lbl for _, lbl in INFRA_COLS]
    det_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        for ci, (col_key, _) in enumerate(INFRA_COLS, ac + 1):
            val = rec.get(col_key) or ""
            ws.cell(r, ci, val).font = D_FONT
            ws.cell(r, ci).alignment = WRAP
            fill = INFRA_FILLS.get(val)
            if fill:
                ws.cell(r, ci).fill = fill
        r += 1

    from openpyxl.utils import get_column_letter
    if r > det_hdr_r + 1:
        add_table(ws, f"A{det_hdr_r}:{get_column_letter(ac + len(INFRA_COLS))}{r - 1}", "InfraDetail")

    auto_w(ws, ac + len(INFRA_COLS))
