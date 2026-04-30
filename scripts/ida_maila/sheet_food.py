"""Sheet 6: Food Security & Livelihoods — garden damage, livestock, cash crops, fisheries."""

from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, ORG_FILL, GRN_FILL, SVC_FILLS,
    ADMIN_HDRS_VILLAGE,
    si, hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_rec,
)


def write(wb, recs):
    ws = wb.create_sheet("Food Security")
    ws.sheet_properties.tabColor = "70AD47"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Food Security & Livelihoods — TC Maila").font = TITLE_FONT
    r += 2

    # ── Food Garden Impact (Q21/Treemap-style data) ──
    ws.cell(r, 1, "FOOD GARDEN DAMAGE").font = SUB_FONT
    r += 1
    fg = Counter((rec.get("food_garden_damage") or "N/A") for rec in recs)
    ws.cell(r, 1, "Damage Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    fg_start = r
    fg_fills = {
        "Destroyed": RED_FILL,
        "Significant Damage": RED_FILL,
        "Moderate Damage": ORG_FILL,
        "Minor Damage": YEL_FILL,
        "No Damage": GRN_FILL,
    }
    for i, (k, v) in enumerate(sorted(fg.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = fg_fills.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{fg_start}", "Food Garden Damage Level",
            Reference(ws, min_col=1, min_row=fg_start + 1,
                      max_row=fg_start + len(fg)),
            Reference(ws, min_col=2, min_row=fg_start,
                      max_row=fg_start + len(fg)),
            w=14, h=10)

    # ── Livestock Impact ──  (after pie h=10)
    r = max(fg_start + len(fg) + 3, fg_start + 20) + 2
    ws.cell(r, 1, "LIVESTOCK AFFECTED").font = SUB_FONT
    r += 1
    ls = Counter((rec.get("livestock_affected") or "N/A") for rec in recs)
    ws.cell(r, 1, "Affected?").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    ls_start = r
    for i, (k, v) in enumerate(sorted(ls.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
    add_pie(ws, f"E{ls_start}", "Livestock Affected?",
            Reference(ws, min_col=1, min_row=ls_start + 1,
                      max_row=ls_start + len(ls)),
            Reference(ws, min_col=2, min_row=ls_start,
                      max_row=ls_start + len(ls)),
            w=12, h=9)

    # Livestock types breakdown  (after pie h=9)
    r = max(ls_start + len(ls) + 3, ls_start + 18) + 2
    livestock_types = [
        ("Piggery",  "livestock_piggery"),
        ("Poultry",  "livestock_poultry"),
        ("Cattle",   "livestock_cattle"),
        ("Goat",     "livestock_goat"),
    ]
    ws.cell(r, 1, "Livestock Type").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities Reporting").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    lt_start = r
    for i, (label, key) in enumerate(livestock_types, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT

    # ── Cash Crops Affected ──
    r = lt_start + len(livestock_types) + 3
    ws.cell(r, 1, "CASH CROPS AFFECTED").font = SUB_FONT
    r += 1
    cc = Counter((rec.get("cash_crops_affected") or "N/A") for rec in recs)
    ws.cell(r, 1, "Affected?").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    cc_start = r
    for i, (k, v) in enumerate(sorted(cc.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
    add_pie(ws, f"E{cc_start}", "Cash Crops Affected?",
            Reference(ws, min_col=1, min_row=cc_start + 1,
                      max_row=cc_start + len(cc)),
            Reference(ws, min_col=2, min_row=cc_start,
                      max_row=cc_start + len(cc)),
            w=12, h=9)

    # Cash crop types breakdown (Treemap data)  (after pie h=9)
    r = max(cc_start + len(cc) + 3, cc_start + 18) + 2
    crop_types = [
        ("Coconut",  "cash_coconut"),
        ("Cocoa",    "cash_cocoa"),
        ("Kava",     "cash_kava"),
        ("Vanilla",  "cash_vanilla"),
        ("Noni",     "cash_noni"),
        ("Ginger",   "cash_ginger"),
    ]
    ws.cell(r, 1, "Cash Crop Type").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities Reporting").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    ct_start = r
    for i, (label, key) in enumerate(crop_types, 1):
        cnt = sum(1 for rec in recs if rec.get(key))
        ws.cell(r + i, 1, label).font = D_FONT
        ws.cell(r + i, 2, cnt).font = D_FONT
    # Bar chart for crop types
    if crop_types:
        bar = BarChart()
        bar.type = "col"
        bar.title = "Cash Crops Affected by Type"
        bar.y_axis.title = "Communities"
        bar.style = 10
        bar.add_data(
            Reference(ws, min_col=2, min_row=ct_start,
                      max_row=ct_start + len(crop_types)),
            titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=ct_start + 1,
                      max_row=ct_start + len(crop_types)))
        bar.width = 18
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"E{ct_start}")

    # ── Fisheries ──  (after crop types bar h=12)
    r = max(ct_start + len(crop_types) + 3, ct_start + 24) + 2
    ws.cell(r, 1, "FISHERIES AFFECTED").font = SUB_FONT
    r += 1
    fish = Counter((rec.get("fisheries_affected") or "N/A") for rec in recs)
    ws.cell(r, 1, "Affected?").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    for i, (k, v) in enumerate(sorted(fish.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT

    # ── Food Service Access ──
    r = r + len(fish) + 3
    ws.cell(r, 1, "FOOD SERVICE ACCESS").font = SUB_FONT
    r += 1
    svc_food = Counter((rec.get("svc_food") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    sf_start = r
    for i, (k, v) in enumerate(sorted(svc_food.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{sf_start}", "Food Availability (Service Access)",
            Reference(ws, min_col=1, min_row=sf_start + 1,
                      max_row=sf_start + len(svc_food)),
            Reference(ws, min_col=2, min_row=sf_start,
                      max_row=sf_start + len(svc_food)),
            w=12, h=9)

    # ── Market Access ──  (after pie h=9)
    r = max(sf_start + len(svc_food) + 3, sf_start + 18) + 2
    ws.cell(r, 1, "MARKET / SHOP ACCESS").font = SUB_FONT
    r += 1
    svc_market = Counter((rec.get("svc_market") or "N/A") for rec in recs)
    ws.cell(r, 1, "Access Level").font = HDR_FONT
    ws.cell(r, 1).fill = HDR_FILL
    ws.cell(r, 2, "Communities").font = HDR_FONT
    ws.cell(r, 2).fill = HDR_FILL
    sm_start = r
    for i, (k, v) in enumerate(sorted(svc_market.items()), 1):
        ws.cell(r + i, 1, k).font = D_FONT
        ws.cell(r + i, 2, v).font = D_FONT
        fill = SVC_FILLS.get(k)
        if fill:
            ws.cell(r + i, 1).fill = fill
    add_pie(ws, f"E{sm_start}", "Market/Shop Access",
            Reference(ws, min_col=1, min_row=sm_start + 1,
                      max_row=sm_start + len(svc_market)),
            Reference(ws, min_col=2, min_row=sm_start,
                      max_row=sm_start + len(svc_market)),
            w=12, h=9)

    # ── Per-village detail table ──  (after pie h=9)
    r = max(sm_start + len(svc_market) + 3, sm_start + 18) + 2
    ws.cell(r, 1, "FOOD SECURITY DETAIL BY VILLAGE").font = SUB_FONT
    r += 1
    det_h = ADMIN_HDRS_VILLAGE + [
        "Garden Damage", "Livestock Affected",
        "Cash Crops Affected", "Fisheries Affected",
        "Food Access", "Market Access",
    ]
    det_hdr_r = r
    hdr_row(ws, det_h, row=r)
    r += 1
    ac = len(ADMIN_HDRS_VILLAGE)
    fg_fills = {
        "Destroyed": RED_FILL, "Significant Damage": RED_FILL,
        "Moderate Damage": ORG_FILL, "Minor Damage": YEL_FILL,
        "No Damage": GRN_FILL,
    }
    for rec in sorted(recs, key=lambda x: (x["ward_clean"], x["village_clean"])):
        vals = admin_vals_rec(rec)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        gd = rec.get("food_garden_damage") or ""
        ws.cell(r, ac + 1, gd).font = D_FONT
        fill = fg_fills.get(gd)
        if fill:
            ws.cell(r, ac + 1).fill = fill
        ws.cell(r, ac + 2, rec.get("livestock_affected") or "").font = D_FONT
        ws.cell(r, ac + 3, rec.get("cash_crops_affected") or "").font = D_FONT
        ws.cell(r, ac + 4, rec.get("fisheries_affected") or "").font = D_FONT
        fa = rec.get("svc_food") or ""
        ws.cell(r, ac + 5, fa).font = D_FONT
        fill = SVC_FILLS.get(fa)
        if fill:
            ws.cell(r, ac + 5).fill = fill
        ma = rec.get("svc_market") or ""
        ws.cell(r, ac + 6, ma).font = D_FONT
        fill = SVC_FILLS.get(ma)
        if fill:
            ws.cell(r, ac + 6).fill = fill
        r += 1

    from openpyxl.utils import get_column_letter
    if r > det_hdr_r + 1:
        add_table(ws, f"A{det_hdr_r}:{get_column_letter(ac + 6)}{r - 1}", "FoodDetail")

    auto_w(ws, ac + 6)
