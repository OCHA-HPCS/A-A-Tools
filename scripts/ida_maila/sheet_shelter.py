"""Sheet 4: Shelter & NFI — housing damage, kitchen damage, displacement/evacuation."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, ORG_FILL, GRN_FILL,
    ADMIN_HDRS_WARD,
    si, hdr_row, auto_w, add_pie, add_logo, add_table, admin_vals_ward,
)


def write(wb, recs, ward_agg, totals):
    ws = wb.create_sheet("Shelter & NFI")
    ws.sheet_properties.tabColor = "ED7D31"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1,
            "Shelter & Non-Food Items — TC Maila").font = TITLE_FONT
    r += 2

    # ── Housing damage by ward (stacked column chart) ──
    h_h = ADMIN_HDRS_WARD + [
           "Minor", "Moderate", "Significant", "Destroyed",
           "Total Damaged", "% Damaged"]
    hdr_row(ws, h_h, row=r)
    tbl_start = r + 1
    ac = len(ADMIN_HDRS_WARD)  # admin column count
    for ward, a in sorted(ward_agg.items()):
        total = a["h_minor"] + a["h_moderate"] + a["h_significant"] + a["h_destroyed"]
        pct = round(total / a["houses"] * 100, 1) if a["houses"] > 0 else 0
        vals = admin_vals_ward(ward, a)
        for ci, v in enumerate(vals, 1):
            ws.cell(tbl_start, ci, v).font = D_FONT
        ws.cell(tbl_start, ac + 1, a["h_minor"]).font = D_FONT
        ws.cell(tbl_start, ac + 2, a["h_moderate"]).font = D_FONT
        ws.cell(tbl_start, ac + 3, a["h_significant"]).font = D_FONT
        ws.cell(tbl_start, ac + 4, a["h_destroyed"]).font = D_FONT
        ws.cell(tbl_start, ac + 4).fill = RED_FILL if a["h_destroyed"] > 0 else GRN_FILL
        ws.cell(tbl_start, ac + 5, total).font = D_BOLD
        ws.cell(tbl_start, ac + 6, pct).font = D_FONT
        if pct > 60:
            ws.cell(tbl_start, ac + 6).fill = RED_FILL
        elif pct > 30:
            ws.cell(tbl_start, ac + 6).fill = YEL_FILL
        tbl_start += 1

    # Excel Table with autofilter for housing damage
    from openpyxl.utils import get_column_letter
    if len(ward_agg):
        tbl_ref = f"A{r}:{get_column_letter(ac + 6)}{tbl_start - 1}"
        add_table(ws, tbl_ref, "ShelterDamage")

    # Stacked bar chart
    n_wards = len(ward_agg)
    if n_wards:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Housing Damage by Ward"
        bar.y_axis.title = "Houses"
        bar.style = 10
        for ci in [ac + 1, ac + 2, ac + 3, ac + 4]:
            bar.add_data(
                Reference(ws, min_col=ci, min_row=r, max_row=r + n_wards),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=ac - 1, min_row=r + 1,
                      max_row=r + n_wards))
        bar.width = 24
        bar.height = 14
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, "J" + str(r))

    # ── Overall Housing Damage Pie ──
    pie_r = tbl_start + 2
    ws.cell(pie_r, 1, "Damage Level").font = HDR_FONT
    ws.cell(pie_r, 1).fill = HDR_FILL
    ws.cell(pie_r, 2, "Houses").font = HDR_FONT
    ws.cell(pie_r, 2).fill = HDR_FILL
    levels = [
        ("Minor", totals["h_minor"]),
        ("Moderate", totals["h_moderate"]),
        ("Significant", totals["h_significant"]),
        ("Destroyed", totals["h_destroyed"]),
    ]
    for i, (lbl, val) in enumerate(levels, 1):
        ws.cell(pie_r + i, 1, lbl).font = D_FONT
        ws.cell(pie_r + i, 2, val).font = D_FONT
    add_pie(ws, f"D{pie_r}", "Overall Housing Damage Distribution",
            Reference(ws, min_col=1, min_row=pie_r + 1,
                      max_row=pie_r + len(levels)),
            Reference(ws, min_col=2, min_row=pie_r,
                      max_row=pie_r + len(levels)))

    # ── Kitchen Damage ──  (start after stacked bar & pie chart)
    _bar_end = r + 28 if n_wards else tbl_start
    _pie_end = pie_r + 20
    k_r = max(pie_r + len(levels) + 3, _bar_end, _pie_end) + 2
    ws.cell(k_r, 1, "KITCHEN DAMAGE").font = SUB_FONT
    k_r += 1
    ws.cell(k_r, 1, "Kitchens Partially Destroyed").font = D_FONT
    ws.cell(k_r, 2, totals["kitchen_partial"]).font = D_BOLD
    k_r += 1
    ws.cell(k_r, 1, "Kitchens Completely Destroyed").font = D_FONT
    ws.cell(k_r, 2, totals["kitchen_destroyed"]).font = D_BOLD

    # ── Displacement Status (Donut-style pie: evac centre) ──
    k_r += 3
    ws.cell(k_r, 1, "DISPLACEMENT / EVACUATION").font = SUB_FONT
    k_r += 1
    evac_cnt = Counter(
        (r.get("evac_centre_exists") or "N/A") for r in recs)
    ws.cell(k_r, 1, "Evac Centre?").font = HDR_FONT
    ws.cell(k_r, 1).fill = HDR_FILL
    ws.cell(k_r, 2, "Communities").font = HDR_FONT
    ws.cell(k_r, 2).fill = HDR_FILL
    evac_start = k_r
    for i, (k, v) in enumerate(sorted(evac_cnt.items()), 1):
        ws.cell(k_r + i, 1, k).font = D_FONT
        ws.cell(k_r + i, 2, v).font = D_FONT
    add_pie(ws, f"D{evac_start}", "Evacuation Centre Availability",
            Reference(ws, min_col=1, min_row=evac_start + 1,
                      max_row=evac_start + len(evac_cnt)),
            Reference(ws, min_col=2, min_row=evac_start,
                      max_row=evac_start + len(evac_cnt)),
            w=12, h=9)

    auto_w(ws, ac + 6)
