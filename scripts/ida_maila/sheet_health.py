"""Sheet 7: Health & Nutrition — casualties, health facility status, service access."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, SVC_FILLS,
    ADMIN_HDRS_WARD,
    si, hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_ward,
)


def write(wb, recs, ward_agg, totals):
    ws = wb.create_sheet("Health & Nutrition")
    ws.sheet_properties.tabColor = "C00000"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Health & Nutrition — TC Maila").font = TITLE_FONT
    r += 2

    # ── KPI Cards: casualties ──
    ws.cell(r, 1, "CASUALTY SUMMARY").font = SUB_FONT
    r += 1
    cas = [
        ("Total Injured", totals["injured"]),
        ("Total Missing", totals["missing"]),
        ("Total Deceased", totals["dead"]),
    ]
    for lbl, val in cas:
        ws.cell(r, 1, lbl).font = D_FONT
        ws.cell(r, 2, val).font = D_BOLD
        if val > 0:
            ws.cell(r, 2).fill = RED_FILL
        r += 1

    # ── Casualties by Ward (bar chart) ──
    r += 1
    ws.cell(r, 1, "CASUALTIES BY WARD").font = SUB_FONT
    r += 1
    cas_h = ADMIN_HDRS_WARD + ["Population",
             "Injured", "Missing", "Deceased"]
    cas_hdr_r = r
    hdr_row(ws, cas_h, row=r)
    cas_start = r + 1
    ac = len(ADMIN_HDRS_WARD)
    for ward, a in sorted(ward_agg.items()):
        vals = admin_vals_ward(ward, a)
        for ci, v in enumerate(vals, 1):
            ws.cell(cas_start, ci, v).font = D_FONT
        ws.cell(cas_start, ac + 1, a["pop"]).font = D_FONT
        ws.cell(cas_start, ac + 2, a["injured"]).font = D_FONT
        ws.cell(cas_start, ac + 2).fill = YEL_FILL if a["injured"] > 0 else GRN_FILL
        ws.cell(cas_start, ac + 3, a["missing"]).font = D_FONT
        ws.cell(cas_start, ac + 3).fill = RED_FILL if a["missing"] > 0 else GRN_FILL
        ws.cell(cas_start, ac + 4, a["dead"]).font = D_FONT
        ws.cell(cas_start, ac + 4).fill = RED_FILL if a["dead"] > 0 else GRN_FILL
        cas_start += 1

    from openpyxl.utils import get_column_letter
    if cas_start > cas_hdr_r + 1:
        add_table(ws, f"A{cas_hdr_r}:{get_column_letter(ac + 4)}{cas_start - 1}", "CasualtyByWard")

    n_wards = len(ward_agg)
    if n_wards:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Casualties by Ward"
        bar.y_axis.title = "People"
        bar.style = 10
        for ci in [ac + 2, ac + 3, ac + 4]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=r, max_row=r + n_wards),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=ac - 1, min_row=r + 1,
                      max_row=r + n_wards))
        bar.width = 22
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"H{r}")

    # ── Health Facility Functionality (Traffic Light Gauge) ──
    _bar_end = r + 24 if n_wards else cas_start  # bar h=12
    r = max(cas_start + 2, _bar_end) + 2
    ws.cell(r, 1, "HEALTH FACILITY STATUS").font = SUB_FONT
    r += 1
    hf = Counter((rec.get("health_functioning") or "N/A") for rec in recs)
    ws.cell(r, 1, "Functioning?").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    hf_start = r
    status_fills = {"Yes": GRN_FILL, "No": RED_FILL, "Partially": YEL_FILL}
    for i, (k, v) in enumerate(sorted(hf.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = status_fills.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{hf_start}", "Health Facilities Functioning?",
            Reference(ws, min_col=1, min_row=hf_start + 1,
                      max_row=hf_start + len(hf)),
            Reference(ws, min_col=2, min_row=hf_start,
                      max_row=hf_start + len(hf)),
            w=12, h=9)

    # Health facility non-functioning reasons  (after pie h=9)
    r = max(hf_start + len(hf) + 3, hf_start + 18) + 2
    ws.cell(r, 1, "REASONS HEALTH FACILITIES NOT FUNCTIONING").font = SUB_FONT
    r += 1
    reason_keys = [
        ("Building damaged/destroyed", "health_reason_building"),
        ("Equipment damaged",          "health_reason_equip"),
        ("No water",                   "health_reason_water"),
        ("No electricity",             "health_reason_elec"),
        ("No medicine",                "health_reason_med"),
        ("Road access blocked",        "health_reason_road"),
    ]
    ws.cell(r, 1, "Reason").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    for i, (label, key) in enumerate(reason_keys, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT

    # ── Health Service Access ──
    r = r + len(reason_keys) + 3
    ws.cell(r, 1, "HEALTH SERVICE ACCESS").font = SUB_FONT
    r += 1
    svc_h = Counter((rec.get("svc_health") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    sh_start = r
    for i, (k, v) in enumerate(sorted(svc_h.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{sh_start}", "Health Service Access",
            Reference(ws, min_col=1, min_row=sh_start + 1,
                      max_row=sh_start + len(svc_h)),
            Reference(ws, min_col=2, min_row=sh_start,
                      max_row=sh_start + len(svc_h)),
            w=12, h=9)

    auto_w(ws, 6)
