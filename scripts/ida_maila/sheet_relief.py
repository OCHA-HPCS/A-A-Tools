"""Sheet 11: Relief & Assistance — aid received, provider tracking (Sankey data)."""

from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL,
    ADMIN_HDRS_VILLAGE,
    hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_rec,
)

# Relief types and providers mapped from multi-select columns
RELIEF_TYPES = [
    ("Food Relief",  "hh_relief_food"),
    ("Non-Food Items", "hh_relief_nfi"),
    ("Water",        "hh_relief_water"),
    ("Cash",         "hh_relief_cash"),
    ("No Relief",    "hh_relief_none"),
]

PROVIDERS = [
    ("Government",  "hh_provider_govt"),
    ("NGO",         "hh_provider_ngo"),
    ("Red Cross",   "hh_provider_rc"),
    ("UN Agencies", "hh_provider_un"),
    ("Wantoks",     "hh_provider_wantok"),
    ("No one",      "hh_provider_none"),
]


def write(wb, recs):
    ws = wb.create_sheet("Relief & Assistance")
    ws.sheet_properties.tabColor = "00B050"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Relief & Assistance Tracking — TC Maila").font = TITLE_FONT
    r += 2

    # ── Relief Types Received ──
    ws.cell(r, 1, "ASSISTANCE RECEIVED BY TYPE").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Relief Type").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Assessments Reporting").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    rt_start = r
    for i, (label, key) in enumerate(RELIEF_TYPES, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT
        if label == "No Relief" and cnt > 0:
            ws.cell(r + i, 2).fill = RED_FILL
    # Bar chart
    if RELIEF_TYPES:
        bar = BarChart()
        bar.type = "col"
        bar.title = "Relief Types Received"
        bar.y_axis.title = "Assessments"
        bar.style = 10
        bar.add_data(
            Reference(ws, min_col=2, min_row=rt_start,
                      max_row=rt_start + len(RELIEF_TYPES)),
            titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=rt_start + 1,
                      max_row=rt_start + len(RELIEF_TYPES)))
        bar.width = 18
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"E{rt_start}")

    # ── Relief Providers ──  (after bar h=12)
    r = max(rt_start + len(RELIEF_TYPES) + 3, rt_start + 24) + 2
    ws.cell(r, 1, "RELIEF PROVIDERS").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Provider").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Assessments Reporting").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    prov_start = r
    for i, (label, key) in enumerate(PROVIDERS, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT
        if label == "No one" and cnt > 0:
            ws.cell(r + i, 2).fill = RED_FILL
    # Bar chart for providers
    if PROVIDERS:
        bar = BarChart()
        bar.type = "col"
        bar.title = "Relief Providers"
        bar.y_axis.title = "Assessments"
        bar.style = 10
        bar.add_data(
            Reference(ws, min_col=2, min_row=prov_start,
                      max_row=prov_start + len(PROVIDERS)),
            titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=prov_start + 1,
                      max_row=prov_start + len(PROVIDERS)))
        bar.width = 18
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"E{prov_start}")

    # ── Sankey Data Table (for PowerBI Sankey diagram) ──  (after bar h=12)
    r = max(prov_start + len(PROVIDERS) + 3, prov_start + 24) + 2
    ws.cell(r, 1, "SANKEY DIAGRAM DATA (Provider → Relief Type)").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Provider").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Relief Type").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    ws.cell(r, 3, "Count").font = HDR_FONT
    ws.cell(r, 3).fill = HDR_FILL
    r += 1
    # Build cross-tabulation for Sankey
    for prov_label, prov_key in PROVIDERS:
        if prov_label == "No one":
            continue
        for relief_label, relief_key in RELIEF_TYPES:
            if relief_label == "No Relief":
                continue
            cnt = sum(1 for rec in recs
                      if rec.get(prov_key) and rec.get(relief_key))
            if cnt > 0:
                ws.cell(r, 1, prov_label).font = D_FONT
                ws.cell(r, 2, relief_label).font = D_FONT
                ws.cell(r, 3, cnt).font = D_FONT
                r += 1

    # ── Per-village relief detail table ──
    r += 2
    ws.cell(r, 1, "RELIEF DETAIL BY VILLAGE").font = SUB_FONT
    r += 1
    relief_labels = [lbl for lbl, _ in RELIEF_TYPES if lbl != "No Relief"]
    det_h = ADMIN_HDRS_VILLAGE + relief_labels + ["Provider(s)"]
    det_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        for ci, (lbl, key) in enumerate(
                [(l, k) for l, k in RELIEF_TYPES if l != "No Relief"], ac + 1):
            ws.cell(r, ci, "Yes" if rec.get(key) else "").font = D_FONT
        # Provider summary
        provs = [lbl for lbl, key in PROVIDERS
                 if lbl != "No one" and rec.get(key)]
        ws.cell(r, ac + len(relief_labels) + 1,
                ", ".join(provs) if provs else "None").font = D_FONT
        if not provs:
            ws.cell(r, ac + len(relief_labels) + 1).fill = RED_FILL
        r += 1

    from openpyxl.utils import get_column_letter
    if r > det_hdr_r + 1:
        add_table(ws, f"A{det_hdr_r}:{get_column_letter(ac + len(relief_labels) + 1)}{r - 1}", "ReliefDetail")

    auto_w(ws, ac + len(relief_labels) + 1)
