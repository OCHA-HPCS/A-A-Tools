"""Sheet 1: Dashboard — TC Maila KPIs, geographic summary, impact overview with logo."""

from collections import Counter
from datetime import datetime, timezone, timedelta

from openpyxl.chart import Reference
from openpyxl.styles import numbers

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, GRN_FILL, YEL_FILL, ORG_FILL,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    ADMIN_HDRS_WARD, DATE_CUTOFF,
    add_pie, add_bar, add_logo, add_table, hdr_row, auto_w, si, admin_vals_ward,
)

# Excel number format: comma thousands, no decimals
_COMMA = "#,##0"


def _kpi(ws, r, label, val, font=D_BOLD, fill=None):
    """Write a KPI row with comma-formatted value."""
    ws.cell(r, 1, label).font = D_FONT
    c = ws.cell(r, 2, val)
    c.font = font
    c.number_format = _COMMA
    if fill:
        c.fill = fill


def write(wb, recs, ward_agg, totals):
    ws = wb.create_sheet("Dashboard", 0)
    ws.sheet_properties.tabColor = "2F5496"

    # Logo
    logo_rows = add_logo(ws, row=1, col=1)
    start = logo_rows + 2 if logo_rows else 1

    # ── Data collection date range ──
    dates = [r["date_parsed"] for r in recs if r.get("date_parsed")]
    if dates:
        d_min, d_max = min(dates), max(dates)
        date_range = f"Data collection: {d_min:%d %b %Y} — {d_max:%d %b %Y}"
    else:
        date_range = "Data collection: dates unavailable"

    _CEST = timezone(timedelta(hours=2))
    _now = datetime.now(_CEST)

    from .core import download_ts_label
    _download_ts = download_ts_label()

    ws.cell(start, 1,
            "TC Maila — Initial Damage Assessment Dashboard").font = TITLE_FONT
    ws.cell(start + 1, 1,
            f"Source: NDMO / IOM KoBo Toolbox | "
            f"Downloaded: {_download_ts[:10]} | "
            f"Analysis: {_now:%d %b %Y %H:%M} CEST").font = D_FONT
    ws.cell(start + 2, 1,
            f"{date_range} | Filter: records from "
            f"{DATE_CUTOFF:%d %b %Y} onwards").font = D_FONT
    provinces = sorted({a.get("province", "") for a in ward_agg.values() if a.get("province")})
    scope_prov = ", ".join(provinces) if provinces else "Choiseul"
    ws.cell(start + 3, 1,
            f"Scope: {scope_prov} Province(s), Solomon Islands — Community Assessments"
            ).font = D_FONT

    # ── KEY METRICS (KPI Cards) ──
    r = start + 5
    ws.cell(r, 1, "KEY METRICS").font = SUB_FONT
    r += 1
    metrics = [
        ("Total IDA Records", totals["n"]),
        ("Provinces Assessed", len(set(x["province_clean"] for x in recs))),
        ("Constituencies Assessed", len(set(x["constituency_clean"] for x in recs))),
        ("Wards Assessed", len(ward_agg)),
        ("Villages Assessed", len(set(x["village_clean"] for x in recs))),
    ]
    for lbl, val in metrics:
        _kpi(ws, r, lbl, val)
        r += 1

    # ── HUMAN IMPACT OVERVIEW (KPI Cards — Q9) ──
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

    # ── HOUSING DAMAGE SUMMARY ──
    r += 1
    ws.cell(r, 1, "HOUSING DAMAGE SUMMARY").font = SUB_FONT
    r += 1
    housing = [
        ("Minor Damage", totals["h_minor"], None),
        ("Moderate Damage", totals["h_moderate"], None),
        ("Significant Damage", totals["h_significant"], ORG_FILL if totals["h_significant"] else None),
        ("Completely Destroyed", totals["h_destroyed"], RED_FILL if totals["h_destroyed"] else None),
        ("Total Damaged/Destroyed", totals["h_total_damaged"], RED_FILL if totals["h_total_damaged"] else None),
        ("Kitchens Partially Destroyed", totals["kitchen_partial"], None),
        ("Kitchens Completely Destroyed", totals["kitchen_destroyed"], RED_FILL if totals["kitchen_destroyed"] else None),
    ]
    for lbl, val, fill in housing:
        _kpi(ws, r, lbl, val, fill=fill)
        r += 1

    # ── DISPLACEMENT / EVACUATION ──
    r += 1
    ws.cell(r, 1, "DISPLACEMENT / EVACUATION").font = SUB_FONT
    r += 1
    evac_yes = sum(1 for x in recs if (x.get("evac_centre_exists") or "").strip() == "Yes")
    evac_ppl = sum(x.get("evac_ppl", 0) for x in recs)
    _kpi(ws, r, "Communities with Evacuation Centres", evac_yes)
    r += 1
    _kpi(ws, r, "People in Evacuation Centres", evac_ppl)
    r += 1

    # ── FOOD SECURITY & LIVELIHOODS ──
    r += 1
    ws.cell(r, 1, "FOOD SECURITY & LIVELIHOODS").font = SUB_FONT
    r += 1
    fg = Counter((x.get("food_garden_damage") or "N/A").strip() for x in recs)
    gardens_destroyed = fg.get("Destroyed", 0) + fg.get("Significant Damage", 0)
    livestock_affected = sum(1 for x in recs if (x.get("livestock_affected") or "").strip() == "Yes")
    cash_affected = sum(1 for x in recs if (x.get("cash_crops_affected") or "").strip() == "Yes")
    fisheries_affected = sum(1 for x in recs if (x.get("fisheries_affected") or "").strip() == "Yes")
    _kpi(ws, r, "Food Gardens Destroyed/Significant Damage", gardens_destroyed, fill=RED_FILL if gardens_destroyed else None)
    r += 1
    _kpi(ws, r, "Communities: Livestock Affected", livestock_affected)
    r += 1
    _kpi(ws, r, "Communities: Cash Crops Affected", cash_affected)
    r += 1
    _kpi(ws, r, "Communities: Fisheries Affected", fisheries_affected)
    r += 1

    # ── HEALTH ──
    r += 1
    ws.cell(r, 1, "HEALTH").font = SUB_FONT
    r += 1
    hf = Counter((x.get("health_functioning") or "N/A").strip() for x in recs)
    health_not_func = hf.get("No", 0) + hf.get("Partially", 0)
    preg = sum(1 for x in recs if (x.get("pregnant") or "").strip() == "Yes")
    bf = sum(1 for x in recs if (x.get("breastfeeding") or "").strip() == "Yes")
    disability = sum(1 for x in recs if (x.get("disability") or "").strip() == "Yes")
    _kpi(ws, r, "Health Facilities Not/Partially Functioning", health_not_func, fill=RED_FILL if health_not_func else None)
    r += 1
    _kpi(ws, r, "Communities Reporting Pregnant Women", preg)
    r += 1
    _kpi(ws, r, "Communities Reporting Breastfeeding Mothers", bf)
    r += 1
    _kpi(ws, r, "Communities Reporting Disability Needs", disability)
    r += 1

    # ── EDUCATION ──
    r += 1
    ws.cell(r, 1, "EDUCATION").font = SUB_FONT
    r += 1
    sf_cnt = Counter((x.get("school_functioning") or "N/A").strip() for x in recs)
    schools_not_func = sf_cnt.get("No", 0) + sf_cnt.get("Partially", 0)
    children_affected = sum(si(x.get("school_children_affected")) or 0 for x in recs)
    _kpi(ws, r, "Schools Not/Partially Functioning", schools_not_func, fill=RED_FILL if schools_not_func else None)
    r += 1
    _kpi(ws, r, "School Children Affected", children_affected, fill=ORG_FILL if children_affected else None)
    r += 1

    # ── RELIEF & ASSISTANCE ──
    r += 1
    ws.cell(r, 1, "RELIEF & ASSISTANCE").font = SUB_FONT
    r += 1
    no_relief = sum(1 for x in recs if (x.get("hh_relief_none") or "").strip() in ("1", "True", "Yes"))
    _kpi(ws, r, "Communities: No Relief Received", no_relief, fill=RED_FILL if no_relief else None)
    r += 1

    # ── WARD SUMMARY TABLE ──
    wt_r = start + 4
    wt_hdrs = ADMIN_HDRS_WARD + [
               "Villages", "Records",
               "Population", "Households", "Injured", "Missing",
               "Deceased", "Houses Destroyed"]
    ac = len(ADMIN_HDRS_WARD)  # admin column count
    col_offset = 4  # table starts at column 4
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

    # Excel Table with autofilter for ward summary
    from openpyxl.utils import get_column_letter
    if len(ward_agg):
        tbl_end_col = get_column_letter(col_offset + len(wt_hdrs) - 1)
        tbl_start_col = get_column_letter(col_offset)
        add_table(ws, f"{tbl_start_col}{wt_r}:{tbl_end_col}{wt_start + len(ward_agg) - 1}", "DashboardWardSummary")

    # ── PIE: Records by Ward ──
    ward_col = col_offset + ac - 1  # ADM3_Name column (ward)
    rec_col = col_offset + ac + 1   # Records column
    destr_col = col_offset + ac + 7 # Houses Destroyed column
    n_wards = len(ward_agg)
    if n_wards:
        add_pie(ws, f"S{wt_r}", "IDA Records by Ward",
                Reference(ws, min_col=ward_col, min_row=wt_start,
                          max_row=wt_start + n_wards - 1),
                Reference(ws, min_col=rec_col, min_row=wt_r,
                          max_row=wt_start + n_wards - 1),
                w=15, h=12)

    # ── BAR: Houses Destroyed by Ward ──
    _pie_end = wt_r + 24 if n_wards else wt_r  # pie h=12
    bar_r = max(wt_start + n_wards + 2, _pie_end) + 2
    if n_wards:
        add_bar(ws, f"S{bar_r}", "Houses Destroyed by Ward",
                Reference(ws, min_col=ward_col, min_row=wt_start,
                          max_row=wt_start + n_wards - 1),
                Reference(ws, min_col=destr_col, min_row=wt_r,
                          max_row=wt_start + n_wards - 1),
                ytitle="Houses Destroyed", w=22, h=14)

    # Column widths
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 14
    for col in "DEFGHIJKLMNOPQRS":
        ws.column_dimensions[col].width = 16
