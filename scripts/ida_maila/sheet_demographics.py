"""Sheet 3: Demographics — population pyramid data by age/gender bracket."""

from collections import defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    BLU_FILL, ORG_FILL,
    ADMIN_HDRS_WARD, ADM2_PCODES, ADM3_PCODES,
    ADM0_PCODE, ADM1_PCODES,
    si, hdr_row, auto_w, add_logo, add_table, admin_vals_ward,
)

AGE_BRACKETS = [
    ("0-5 yrs",   "pop_m_0_5",  "pop_f_0_5"),
    ("5-10 yrs",  "pop_m_5_10", "pop_f_5_10"),
    ("10-20 yrs", "pop_m_10_20","pop_f_10_20"),
    ("20-40 yrs", "pop_m_20_40","pop_f_20_40"),
    ("40-60 yrs", "pop_m_40_60","pop_f_40_60"),
    ("60+ yrs",   "pop_m_60p",  "pop_f_60p"),
]


def write(wb, recs, totals):
    ws = wb.create_sheet("Demographics")
    ws.sheet_properties.tabColor = "9DC3E6"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1

    ws.cell(r, 1,
            "Demographic Profile — TC Maila, Solomon Islands").font = TITLE_FONT
    r += 2

    # ── Overall population summary ──
    ws.cell(r, 1, "POPULATION OVERVIEW").font = SUB_FONT
    r += 1
    ws.cell(r, 1, "Total Population Assessed").font = D_FONT
    ws.cell(r, 2, totals["pop"]).font = D_BOLD
    r += 1
    ws.cell(r, 1, "Total Households").font = D_FONT
    ws.cell(r, 2, totals["hh"]).font = D_BOLD
    r += 2

    # ── Population Pyramid Data (aggregated) ──
    ws.cell(r, 1, "POPULATION PYRAMID").font = SUB_FONT
    r += 1
    pyr_hdrs = ["Age Bracket", "Male", "Female", "Total"]
    hdr_row(ws, pyr_hdrs, row=r)
    pyr_start = r + 1
    grand_m = 0
    grand_f = 0
    for i, (label, m_key, f_key) in enumerate(AGE_BRACKETS):
        m_val = sum(si(rec.get(m_key)) or 0 for rec in recs)
        f_val = sum(si(rec.get(f_key)) or 0 for rec in recs)
        grand_m += m_val
        grand_f += f_val
        ri = pyr_start + i
        ws.cell(ri, 1, label).font = D_FONT
        ws.cell(ri, 2, m_val).font = D_FONT
        ws.cell(ri, 3, f_val).font = D_FONT
        ws.cell(ri, 4, m_val + f_val).font = D_BOLD
    # Totals row
    tot_r = pyr_start + len(AGE_BRACKETS)
    ws.cell(tot_r, 1, "TOTAL").font = D_BOLD
    ws.cell(tot_r, 2, grand_m).font = D_BOLD
    ws.cell(tot_r, 3, grand_f).font = D_BOLD
    ws.cell(tot_r, 4, grand_m + grand_f).font = D_BOLD

    # ── Population Pyramid Chart (back-to-back bars) ──
    if grand_m + grand_f > 0:
        bar = BarChart()
        bar.type = "bar"
        bar.title = "Population Pyramid — Age/Gender Breakdown"
        bar.y_axis.title = "Age Bracket"
        bar.x_axis.title = "Population"
        bar.style = 10
        bar.width = 22
        bar.height = 14
        bar.add_data(Reference(ws, min_col=2, min_row=r,
                               max_row=pyr_start + len(AGE_BRACKETS) - 1),
                     titles_from_data=True)
        bar.add_data(Reference(ws, min_col=3, min_row=r,
                               max_row=pyr_start + len(AGE_BRACKETS) - 1),
                     titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=1, min_row=pyr_start,
                                     max_row=pyr_start + len(AGE_BRACKETS) - 1))
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"F{r}")

    # ── Vulnerable Groups ──  (start after pyramid chart h=14)
    _chart_end = r + 28 if (grand_m + grand_f > 0) else tot_r
    r = max(tot_r + 3, _chart_end) + 2
    ws.cell(r, 1, "VULNERABLE GROUPS").font = SUB_FONT
    r += 1
    pregnant = sum(1 for rec in recs
                   if rec.get("pregnant") and str(rec["pregnant"]).strip().lower() == "yes")
    breastfeeding = sum(1 for rec in recs
                        if rec.get("breastfeeding") and str(rec["breastfeeding"]).strip().lower() == "yes")
    disability = sum(1 for rec in recs
                     if rec.get("disability") and str(rec["disability"]).strip().lower() == "yes")
    vuln = [
        ("Communities reporting pregnant women", pregnant),
        ("Communities reporting breastfeeding mothers", breastfeeding),
        ("Communities reporting disability needs", disability),
    ]
    for lbl, val in vuln:
        ws.cell(r, 1, lbl).font = D_FONT
        ws.cell(r, 2, val).font = D_BOLD
        r += 1

    # ── Ward-level population table ──
    r += 2
    ws.cell(r, 1, "POPULATION BY WARD").font = SUB_FONT
    r += 1
    ward_hdrs = ADMIN_HDRS_WARD + ["Village Count", "Population", "Households"]
    ward_hdr_r = r
    hdr_row(ws, ward_hdrs, row=r)
    r += 1
    ward_pop = defaultdict(lambda: {"pop": 0, "hh": 0, "villages": set(),
                                     "constituency": "", "province": "",
                                     "adm2_pcode": "", "adm3_pcode": ""})
    for rec in recs:
        w = rec["ward_clean"]
        ward_pop[w]["pop"] += si(rec.get("total_pop")) or 0
        ward_pop[w]["hh"] += si(rec.get("total_hh")) or 0
        ward_pop[w]["villages"].add(rec["village_clean"])
        if not ward_pop[w]["constituency"]:
            ward_pop[w]["constituency"] = rec["constituency_clean"]
            ward_pop[w]["province"] = rec["province_clean"]
            ward_pop[w]["adm2_pcode"] = rec.get("adm2_pcode", "")
            ward_pop[w]["adm3_pcode"] = rec.get("adm3_pcode", "")
    for ward, d in sorted(ward_pop.items()):
        vals = admin_vals_ward(ward, d)
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = D_FONT
        c = len(vals) + 1
        ws.cell(r, c, len(d["villages"])).font = D_FONT
        ws.cell(r, c + 1, d["pop"]).font = D_FONT
        ws.cell(r, c + 2, d["hh"]).font = D_FONT
        r += 1

    from openpyxl.utils import get_column_letter
    if r > ward_hdr_r + 1:
        add_table(ws, f"A{ward_hdr_r}:{get_column_letter(len(ward_hdrs))}{r - 1}", "DemoWardPop")

    auto_w(ws, len(ward_hdrs))
