"""Province Dashboard tabs — one tab per province + an 'All Provinces' tab.

Each tab contains province-filtered KPIs, ward summary table, and embedded
openpyxl charts (pie + bar) so NDMO can browse by province without macros.
"""

from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta

from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import numbers

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, YEL_FILL, ORG_FILL, BLU_FILL,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    ADMIN_HDRS_WARD, DATE_CUTOFF, SVC_COLS, INFRA_COLS,
    add_pie, add_bar, add_stacked_bar, add_logo, hdr_row, auto_w,
    si, admin_vals_ward,
)

_COMMA = "#,##0"


def _kpi(ws, r, label, val, font=D_BOLD, fill=None):
    ws.cell(r, 1, label).font = D_FONT
    c = ws.cell(r, 2, val)
    c.font = font
    c.number_format = _COMMA
    if fill:
        c.fill = fill


def _filter_recs(recs, province):
    """Filter records by province (None = all)."""
    if province is None:
        return recs
    return [r for r in recs if r["province_clean"] == province]


def _filter_ward_agg(ward_agg, province):
    """Filter ward_agg by province (None = all)."""
    if province is None:
        return ward_agg
    return {w: a for w, a in ward_agg.items() if a["province"] == province}


def _build_dashboard(wb, recs, ward_agg, totals, sev_results, province, tab_name):
    """Build a single province dashboard tab."""
    ws = wb.create_sheet(tab_name)
    ws.sheet_properties.tabColor = "2F5496" if province is None else "548235"

    logo_rows = add_logo(ws, row=1, col=1)
    start = logo_rows + 2 if logo_rows else 1

    # Date range
    dates = [r["date_parsed"] for r in recs if r.get("date_parsed")]
    if dates:
        d_min, d_max = min(dates), max(dates)
        date_range = f"Data collection: {d_min:%d %b %Y} — {d_max:%d %b %Y}"
    else:
        date_range = "Data collection: dates unavailable"

    _CEST = timezone(timedelta(hours=2))
    _now = datetime.now(_CEST)

    scope = province if province else "All Provinces"
    ws.cell(start, 1,
            f"TC Maila — Dashboard: {scope}").font = TITLE_FONT
    ws.cell(start + 1, 1,
            f"Source: NDMO / IOM KoBo Toolbox | "
            f"Analysis: {_now:%d %b %Y %H:%M} CEST").font = D_FONT
    ws.cell(start + 2, 1,
            f"{date_range} | Filter: records from "
            f"{DATE_CUTOFF:%d %b %Y} onwards").font = D_FONT
    ws.cell(start + 3, 1,
            f"Scope: {scope}, Solomon Islands — Community Assessments"
            ).font = D_FONT

    # ── KEY METRICS ──
    r = start + 5
    ws.cell(r, 1, "KEY METRICS").font = SUB_FONT
    r += 1
    provinces = set(x["province_clean"] for x in recs)
    metrics = [
        ("Total IDA Records", totals["n"]),
        ("Provinces Assessed", len(provinces)),
        ("Constituencies Assessed", len(set(x["constituency_clean"] for x in recs))),
        ("Wards Assessed", len(ward_agg)),
        ("Villages Assessed", len(set(x["village_clean"] for x in recs))),
    ]
    for lbl, val in metrics:
        _kpi(ws, r, lbl, val)
        r += 1

    # ── HUMAN IMPACT ──
    r += 1
    ws.cell(r, 1, "HUMAN IMPACT OVERVIEW").font = SUB_FONT
    r += 1
    impact = [
        ("Total Population Assessed", totals["pop"], None),
        ("Total Households", totals["hh"], None),
        ("Total Dwelling Houses", totals["houses"], None),
        ("Injured", totals["injured"], None),
        ("Missing", totals["missing"], RED_FILL if totals["missing"] else None),
        ("Deceased", totals["dead"], RED_FILL if totals["dead"] else None),
    ]
    for lbl, val, fill in impact:
        _kpi(ws, r, lbl, val, fill=fill)
        r += 1

    # ── HOUSING DAMAGE ──
    r += 1
    ws.cell(r, 1, "HOUSING DAMAGE SUMMARY").font = SUB_FONT
    r += 1
    housing = [
        ("Minor Damage", totals["h_minor"], None),
        ("Moderate Damage", totals["h_moderate"], None),
        ("Significant Damage", totals["h_significant"],
         ORG_FILL if totals["h_significant"] else None),
        ("Completely Destroyed", totals["h_destroyed"],
         RED_FILL if totals["h_destroyed"] else None),
        ("Total Damaged/Destroyed", totals["h_total_damaged"],
         RED_FILL if totals["h_total_damaged"] else None),
        ("Kitchens Partially Destroyed", totals["kitchen_partial"], None),
        ("Kitchens Completely Destroyed", totals["kitchen_destroyed"],
         RED_FILL if totals["kitchen_destroyed"] else None),
    ]
    for lbl, val, fill in housing:
        _kpi(ws, r, lbl, val, fill=fill)
        r += 1

    # ── HOUSING PIE CHART ──
    h_total_dmg = totals["h_total_damaged"]
    undamaged = max(0, totals.get("houses", 0) - h_total_dmg)
    pie_r = r + 1
    pie_hdrs = ["Category", "Count"]
    ws.cell(pie_r, 1, pie_hdrs[0]).font = HDR_FONT
    ws.cell(pie_r, 1).fill = HDR_FILL
    ws.cell(pie_r, 2, pie_hdrs[1]).font = HDR_FONT
    ws.cell(pie_r, 2).fill = HDR_FILL
    pie_data = [
        ("Undamaged", undamaged),
        ("Minor", totals["h_minor"]),
        ("Moderate", totals["h_moderate"]),
        ("Significant", totals["h_significant"]),
        ("Destroyed", totals["h_destroyed"]),
    ]
    for i, (cat, val) in enumerate(pie_data):
        ws.cell(pie_r + 1 + i, 1, cat).font = D_FONT
        ws.cell(pie_r + 1 + i, 2, val).font = D_FONT

    add_pie(ws, f"A{pie_r + len(pie_data) + 2}",
            f"Housing Damage — {scope}",
            Reference(ws, min_col=1, min_row=pie_r + 1,
                      max_row=pie_r + len(pie_data)),
            Reference(ws, min_col=2, min_row=pie_r,
                      max_row=pie_r + len(pie_data)),
            w=14, h=10)

    # ── DISPLACEMENT / EVACUATION ──
    evac_section_r = pie_r + len(pie_data) + 22
    ws.cell(evac_section_r, 1, "DISPLACEMENT / EVACUATION").font = SUB_FONT
    evac_section_r += 1
    evac_yes = sum(1 for x in recs if (x.get("evac_centre_exists") or "").strip() == "Yes")
    evac_ppl = sum(x.get("evac_ppl", 0) for x in recs)
    _kpi(ws, evac_section_r, "Communities with Evacuation Centres", evac_yes)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "People in Evacuation Centres", evac_ppl)
    evac_section_r += 1

    # ── FOOD SECURITY ──
    evac_section_r += 1
    ws.cell(evac_section_r, 1, "FOOD SECURITY & LIVELIHOODS").font = SUB_FONT
    evac_section_r += 1
    fg = Counter((x.get("food_garden_damage") or "N/A").strip() for x in recs)
    gardens_destroyed = fg.get("Destroyed", 0) + fg.get("Significant Damage", 0)
    livestock = sum(1 for x in recs if (x.get("livestock_affected") or "").strip() == "Yes")
    cash = sum(1 for x in recs if (x.get("cash_crops_affected") or "").strip() == "Yes")
    fisheries = sum(1 for x in recs if (x.get("fisheries_affected") or "").strip() == "Yes")
    _kpi(ws, evac_section_r, "Food Gardens Destroyed/Significant Damage",
         gardens_destroyed, fill=RED_FILL if gardens_destroyed else None)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities: Livestock Affected", livestock)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities: Cash Crops Affected", cash)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities: Fisheries Affected", fisheries)
    evac_section_r += 1

    # ── HEALTH ──
    evac_section_r += 1
    ws.cell(evac_section_r, 1, "HEALTH").font = SUB_FONT
    evac_section_r += 1
    hf = Counter((x.get("health_functioning") or "N/A").strip() for x in recs)
    health_not_func = hf.get("No", 0) + hf.get("Partially", 0)
    preg = sum(1 for x in recs if (x.get("pregnant") or "").strip() == "Yes")
    bf = sum(1 for x in recs if (x.get("breastfeeding") or "").strip() == "Yes")
    disability = sum(1 for x in recs if (x.get("disability") or "").strip() == "Yes")
    _kpi(ws, evac_section_r, "Health Facilities Not/Partially Functioning",
         health_not_func, fill=RED_FILL if health_not_func else None)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities Reporting Pregnant Women", preg)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities Reporting Breastfeeding Mothers", bf)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "Communities Reporting Disability Needs", disability)
    evac_section_r += 1

    # ── EDUCATION ──
    evac_section_r += 1
    ws.cell(evac_section_r, 1, "EDUCATION").font = SUB_FONT
    evac_section_r += 1
    sf_cnt = Counter((x.get("school_functioning") or "N/A").strip() for x in recs)
    schools_not_func = sf_cnt.get("No", 0) + sf_cnt.get("Partially", 0)
    children_affected = sum(si(x.get("school_children_affected")) or 0 for x in recs)
    _kpi(ws, evac_section_r, "Schools Not/Partially Functioning",
         schools_not_func, fill=RED_FILL if schools_not_func else None)
    evac_section_r += 1
    _kpi(ws, evac_section_r, "School Children Affected",
         children_affected, fill=ORG_FILL if children_affected else None)
    evac_section_r += 1

    # ── WARD SUMMARY TABLE ──
    wt_r = start + 4
    wt_hdrs = ADMIN_HDRS_WARD + [
               "Villages", "Records",
               "Population", "Households", "Injured", "Missing",
               "Deceased", "Houses Destroyed"]
    ac = len(ADMIN_HDRS_WARD)
    col_offset = 4
    for ci, h in enumerate(wt_hdrs):
        ws.cell(wt_r, col_offset + ci, h).font = HDR_FONT
        ws.cell(wt_r, col_offset + ci).fill = HDR_FILL
    wt_start = wt_r + 1
    for i, (ward, a) in enumerate(sorted(ward_agg.items())):
        ri = wt_start + i
        vals = admin_vals_ward(ward, a)
        for ci, v in enumerate(vals):
            ws.cell(ri, col_offset + ci, v).font = D_FONT
        c = col_offset + ac
        ws.cell(ri, c, len(a["villages"])).font = D_FONT
        ws.cell(ri, c + 1, a["n"]).font = D_FONT
        _c = ws.cell(ri, c + 2, a["pop"]); _c.font = D_FONT; _c.number_format = _COMMA
        _c = ws.cell(ri, c + 3, a["hh"]); _c.font = D_FONT; _c.number_format = _COMMA
        ws.cell(ri, c + 4, a["injured"]).font = D_FONT
        ws.cell(ri, c + 5, a["missing"]).font = D_FONT
        ws.cell(ri, c + 6, a["dead"]).font = D_FONT
        ws.cell(ri, c + 6).fill = RED_FILL if a["dead"] > 0 else GRN_FILL
        ws.cell(ri, c + 7, a["h_destroyed"]).font = D_FONT
        ws.cell(ri, c + 7).fill = RED_FILL if a["h_destroyed"] > 0 else GRN_FILL

    # ── PIE: Records by Ward ──
    ward_col = col_offset + ac - 1
    rec_col = col_offset + ac + 1
    destr_col = col_offset + ac + 7
    n_wards = len(ward_agg)
    if n_wards:
        add_pie(ws, f"S{wt_r}", f"IDA Records by Ward — {scope}",
                Reference(ws, min_col=ward_col, min_row=wt_start,
                          max_row=wt_start + n_wards - 1),
                Reference(ws, min_col=rec_col, min_row=wt_r,
                          max_row=wt_start + n_wards - 1),
                w=15, h=12)

    # ── BAR: Houses Destroyed by Ward ──
    _pie_end = wt_r + 24 if n_wards else wt_r
    bar_r = max(wt_start + n_wards + 2, _pie_end) + 2
    if n_wards:
        add_bar(ws, f"S{bar_r}", f"Houses Destroyed by Ward — {scope}",
                Reference(ws, min_col=ward_col, min_row=wt_start,
                          max_row=wt_start + n_wards - 1),
                Reference(ws, min_col=destr_col, min_row=wt_r,
                          max_row=wt_start + n_wards - 1),
                ytitle="Houses Destroyed", w=22, h=14)

    # ── STACKED BAR: Housing damage categories by ward ──
    # Build a small data block for the stacked chart
    stk_r = bar_r + 18 if n_wards else bar_r
    ws.cell(stk_r, col_offset, "Ward").font = HDR_FONT
    ws.cell(stk_r, col_offset).fill = HDR_FILL
    for di, lbl in enumerate(["Minor", "Moderate", "Significant", "Destroyed"], 1):
        ws.cell(stk_r, col_offset + di, lbl).font = HDR_FONT
        ws.cell(stk_r, col_offset + di).fill = HDR_FILL
    for i, (ward, a) in enumerate(sorted(ward_agg.items())):
        ri = stk_r + 1 + i
        ws.cell(ri, col_offset, ward).font = D_FONT
        ws.cell(ri, col_offset + 1, a["h_minor"]).font = D_FONT
        ws.cell(ri, col_offset + 2, a["h_moderate"]).font = D_FONT
        ws.cell(ri, col_offset + 3, a["h_significant"]).font = D_FONT
        ws.cell(ri, col_offset + 4, a["h_destroyed"]).font = D_FONT

    if n_wards:
        cats_ref = Reference(ws, min_col=col_offset, min_row=stk_r + 1,
                             max_row=stk_r + n_wards)
        data_refs = [
            Reference(ws, min_col=col_offset + di, min_row=stk_r,
                      max_row=stk_r + n_wards)
            for di in range(1, 5)
        ]
        add_stacked_bar(ws, f"S{stk_r}",
                        f"Housing Damage by Ward — {scope}",
                        cats_ref, data_refs,
                        ytitle="Houses", w=22, h=14)

    # ── SERVICES ACCESS HEATMAP TABLE ──
    svc_r = stk_r + n_wards + 20
    ws.cell(svc_r, 1, "SERVICES ACCESS BY WARD").font = SUB_FONT
    svc_r += 1
    svc_labels = [lbl for _, lbl in SVC_COLS]
    svc_hdrs = ["Ward"] + svc_labels
    for ci, h in enumerate(svc_hdrs):
        ws.cell(svc_r, ci + 1, h).font = HDR_FONT
        ws.cell(svc_r, ci + 1).fill = HDR_FILL
    svc_r += 1

    from .core import SVC_FILLS
    ward_svc = defaultdict(lambda: defaultdict(str))
    for rec in recs:
        w = rec["ward_clean"]
        for key, lbl in SVC_COLS:
            val = (rec.get(key) or "").strip()
            if val:
                ward_svc[w][lbl] = val  # last-write wins for community forms

    for ward in sorted(ward_agg.keys()):
        ws.cell(svc_r, 1, ward).font = D_FONT
        for ci, lbl in enumerate(svc_labels, 2):
            val = ward_svc.get(ward, {}).get(lbl, "")
            cell = ws.cell(svc_r, ci, val)
            cell.font = D_FONT
            if val in SVC_FILLS:
                cell.fill = SVC_FILLS[val]
        svc_r += 1

    # ── INFRASTRUCTURE CONDITION TABLE ──
    svc_r += 1
    ws.cell(svc_r, 1, "INFRASTRUCTURE CONDITION BY WARD").font = SUB_FONT
    svc_r += 1
    infra_labels = [lbl for _, lbl in INFRA_COLS]
    infra_hdrs = ["Ward"] + infra_labels
    for ci, h in enumerate(infra_hdrs):
        ws.cell(svc_r, ci + 1, h).font = HDR_FONT
        ws.cell(svc_r, ci + 1).fill = HDR_FILL
    svc_r += 1

    from .core import INFRA_FILLS
    ward_infra = defaultdict(lambda: defaultdict(str))
    for rec in recs:
        w = rec["ward_clean"]
        for key, lbl in INFRA_COLS:
            val = (rec.get(key) or "").strip()
            if val:
                ward_infra[w][lbl] = val

    for ward in sorted(ward_agg.keys()):
        ws.cell(svc_r, 1, ward).font = D_FONT
        for ci, lbl in enumerate(infra_labels, 2):
            val = ward_infra.get(ward, {}).get(lbl, "")
            cell = ws.cell(svc_r, ci, val)
            cell.font = D_FONT
            if val in INFRA_FILLS:
                cell.fill = INFRA_FILLS[val]
        svc_r += 1

    # Column widths
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 14
    for col in "DEFGHIJKLMNOPQRS":
        ws.column_dimensions[col].width = 16


def write(wb, recs, ward_agg, totals, sev_results):
    """Write province dashboard tabs: one per province + 'All Provinces'.

    Args:
        wb: openpyxl Workbook.
        recs: list of record dicts (all provinces).
        ward_agg: dict of ward aggregations (all provinces).
        totals: dict of event-wide totals (all provinces).
        sev_results: dict of severity results by ward.
    """
    from .core import compute_totals

    provinces = sorted(set(r["province_clean"] for r in recs))

    # Per-province tabs
    for prov in provinces:
        p_recs = _filter_recs(recs, prov)
        p_ward_agg = _filter_ward_agg(ward_agg, prov)
        p_totals = compute_totals(p_recs)
        p_sev = {w: s for w, s in sev_results.items()
                 if w in p_ward_agg}
        tab = f"Dashboard-{prov}"
        _build_dashboard(wb, p_recs, p_ward_agg, p_totals, p_sev, prov, tab)

    # All provinces tab
    _build_dashboard(wb, recs, ward_agg, totals, sev_results, None, "Dashboard-All")


def write_province_workbook(recs, ward_agg, totals, sev_results,
                            province, output_path):
    """Create a standalone workbook for a single province.

    Includes all analysis sheets (matching consolidated format) filtered to
    the province.

    Args:
        recs: all records.
        ward_agg: all ward aggregations.
        totals: all event totals (will be recomputed for province).
        sev_results: all severity results.
        province: province name to filter on.
        output_path: Path for the output .xlsx.

    Returns: Path to saved workbook.
    """
    from openpyxl import Workbook as WB
    from .core import compute_totals
    from . import (
        sheet_all_data, sheet_shelter, sheet_severity,
        sheet_demographics, sheet_health, sheet_food,
        sheet_wash, sheet_infrastructure, sheet_crosstab,
        sheet_education, sheet_protection, sheet_relief,
        sheet_metadata, sheet_field_definitions,
        sheet_questionnaire,
    )

    p_recs = _filter_recs(recs, province)
    p_ward_agg = _filter_ward_agg(ward_agg, province)
    p_totals = compute_totals(p_recs)
    p_sev = {w: s for w, s in sev_results.items() if w in p_ward_agg}

    wb = WB()
    wb.remove(wb.active)

    # Dashboard
    _build_dashboard(wb, p_recs, p_ward_agg, p_totals, p_sev, province,
                     f"Dashboard")

    # All Data
    sheet_all_data.write(wb, p_recs)

    # Demographics
    sheet_demographics.write(wb, p_recs, p_totals)

    # Shelter
    sheet_shelter.write(wb, p_recs, p_ward_agg, p_totals)

    # WASH
    sheet_wash.write(wb, p_recs)

    # Food Security
    sheet_food.write(wb, p_recs)

    # Health
    sheet_health.write(wb, p_recs, p_ward_agg, p_totals)

    # Education
    sheet_education.write(wb, p_recs)

    # Protection
    sheet_protection.write(wb, p_recs)

    # Infrastructure
    sheet_infrastructure.write(wb, p_recs)

    # Relief
    sheet_relief.write(wb, p_recs)

    # Severity
    if p_sev:
        sheet_severity.write(wb, p_sev)

    # Crosstab
    if p_sev:
        sheet_crosstab.write(wb, p_recs, p_sev)

    # Metadata
    sheet_metadata.write(wb, p_recs, p_totals)

    # Field Definitions
    sheet_field_definitions.write(wb, p_recs)

    # Questionnaire Comparison
    sheet_questionnaire.write(wb, p_recs)

    from pathlib import Path as P
    P(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
