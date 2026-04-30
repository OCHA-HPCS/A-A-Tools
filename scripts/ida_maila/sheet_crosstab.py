"""Sheet: Cross-Dimensional Summary — consolidated multi-sector aggregates at Ward (Admin 2) level."""

from collections import Counter, defaultdict

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    RED_FILL, YEL_FILL, GRN_FILL, GRY_FILL, ORG_FILL,
    PH_FILLS, PH_FONTS, PHASE_LABELS,
    ADMIN_HDRS_WARD, SVC_COLS, INFRA_COLS,
    si, hdr_row, auto_w, add_logo, add_table, admin_vals_ward,
)

_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")


def _font_for_conf(conf):
    if conf == "low":
        return _LOW_CONF_FONT
    if conf == "indicative":
        return _IND_CONF_FONT
    return D_FONT


def _aggregate_sectors(recs):
    """Build per-ward multi-sector aggregates from raw records."""
    agg = defaultdict(lambda: {
        # Demographics
        "n": 0, "pop": 0, "hh": 0, "villages": set(),
        # Casualties
        "injured": 0, "missing": 0, "dead": 0,
        # Housing
        "houses": 0, "h_minor": 0, "h_moderate": 0,
        "h_significant": 0, "h_destroyed": 0,
        "kitchen_partial": 0, "kitchen_destroyed": 0,
        # WASH
        "water_damaged": 0, "water_no_access": 0, "sanit_no_access": 0,
        # Food Security
        "garden_destroyed": 0, "livestock_affected": 0,
        "cash_crops_affected": 0, "fisheries_affected": 0,
        "food_no_access": 0, "market_no_access": 0,
        # Health
        "health_not_functioning": 0, "health_no_access": 0,
        # Education
        "school_not_functioning": 0, "children_affected": 0,
        "edu_no_access": 0,
        # Infrastructure (count of destroyed/damaged)
        "infra_destroyed": 0, "infra_checks": 0,
        # Services access (count of Severe)
        "svc_severe": 0, "svc_checks": 0,
        # Relief
        "no_relief": 0,
        # Admin
        "constituency": "", "province": "",
        "adm2_pcode": "", "adm3_pcode": "",
    })

    for r in recs:
        w = r["ward_clean"]
        a = agg[w]
        a["n"] += 1
        a["pop"] += si(r.get("total_pop")) or 0
        a["hh"] += si(r.get("total_hh")) or 0
        a["houses"] += si(r.get("total_houses")) or 0
        a["villages"].add(r["village_clean"])

        # Casualties
        a["injured"] += r["injured_total"]
        a["missing"] += r["missing_total"]
        a["dead"] += r["dead_total"]

        # Housing
        a["h_minor"] += r["h_minor"]
        a["h_moderate"] += r["h_moderate"]
        a["h_significant"] += r["h_significant"]
        a["h_destroyed"] += r["h_destroyed"]
        a["kitchen_partial"] += si(r.get("kitchen_partial")) or 0
        a["kitchen_destroyed"] += si(r.get("kitchen_destroyed")) or 0

        # WASH
        wc = (r.get("water_infra_condition") or "").strip()
        if wc in ("Destroyed", "Damaged and not accessible",
                   "Damaged but repairable"):
            a["water_damaged"] += 1
        sw = (r.get("svc_water") or "").strip()
        if sw in ("Severe", "Moderate"):
            a["water_no_access"] += 1
        ss = (r.get("svc_sanitation") or "").strip()
        if ss in ("Severe", "Moderate"):
            a["sanit_no_access"] += 1

        # Food Security
        gd = (r.get("food_garden_damage") or "").strip()
        if gd in ("Destroyed", "Significant Damage"):
            a["garden_destroyed"] += 1
        if r.get("livestock_affected") and str(r["livestock_affected"]).strip().lower() == "yes":
            a["livestock_affected"] += 1
        if r.get("cash_crops_affected") and str(r["cash_crops_affected"]).strip().lower() == "yes":
            a["cash_crops_affected"] += 1
        if r.get("fisheries_affected") and str(r["fisheries_affected"]).strip().lower() == "yes":
            a["fisheries_affected"] += 1
        sf = (r.get("svc_food") or "").strip()
        if sf in ("Severe", "Moderate"):
            a["food_no_access"] += 1
        sm = (r.get("svc_market") or "").strip()
        if sm in ("Severe", "Moderate"):
            a["market_no_access"] += 1

        # Health
        hf = (r.get("health_functioning") or "").strip()
        if hf == "No":
            a["health_not_functioning"] += 1
        sh = (r.get("svc_health") or "").strip()
        if sh in ("Severe", "Moderate"):
            a["health_no_access"] += 1

        # Education
        ef = (r.get("school_functioning") or "").strip()
        if ef == "No":
            a["school_not_functioning"] += 1
        a["children_affected"] += si(r.get("school_children_affected")) or 0
        se = (r.get("svc_education") or "").strip()
        if se in ("Severe", "Moderate"):
            a["edu_no_access"] += 1

        # Infrastructure (count destroyed across all infra types)
        for col_key, _ in INFRA_COLS:
            ic = (r.get(col_key) or "").strip()
            a["infra_checks"] += 1
            if ic in ("Destroyed", "Damaged and not accessible"):
                a["infra_destroyed"] += 1

        # Services access (count Severe across all service types)
        for col_key, _ in SVC_COLS:
            sv = (r.get(col_key) or "").strip()
            a["svc_checks"] += 1
            if sv == "Severe":
                a["svc_severe"] += 1

        # Relief
        if r.get("hh_relief_none"):
            a["no_relief"] += 1

        # Admin (first seen)
        if not a["constituency"]:
            a["constituency"] = r["constituency_clean"]
            a["province"] = r["province_clean"]
            a["adm2_pcode"] = r.get("adm2_pcode", "")
            a["adm3_pcode"] = r.get("adm3_pcode", "")

    return dict(agg)


def write(wb, recs, sev_results=None):
    ws = wb.create_sheet("Cross-Dimensional Summary")
    ws.sheet_properties.tabColor = "A5A5A5"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1

    ws.cell(r, 1,
            "Cross-Dimensional Summary — TC Maila, Solomon Islands").font = TITLE_FONT
    ws.cell(r + 1, 1,
            "Consolidated multi-sector aggregates at Ward (Admin 2) analytical unit"
            ).font = D_FONT
    r += 3

    # Build aggregates
    xagg = _aggregate_sectors(recs)

    # ── HEADER ROW ──
    sector_hdrs = [
        # Demographics
        "Villages", "Records", "Population", "Households",
        # Casualties
        "Injured", "Missing", "Deceased",
        # Housing
        "Houses", "Minor", "Moderate", "Significant", "Destroyed",
        "Total Damaged", "% Damaged",
        # WASH
        "Water Src Damaged", "Water No Access", "Sanitation No Access",
        # Food Security
        "Gardens Destroyed", "Livestock Affected",
        "Cash Crops Affected", "Fisheries Affected",
        "Food No Access", "Market No Access",
        # Health
        "Health Fac Not Func", "Health No Access",
        # Education
        "Schools Not Func", "Children Affected", "Education No Access",
        # Infrastructure
        "Infra Destroyed", "Infra % Destroyed",
        # Services
        "Svc Severe Count", "Svc % Severe",
        # Relief
        "No Relief Received",
        # Severity
        "Severity Phase", "Severity Label", "Confidence",
    ]
    all_hdrs = ADMIN_HDRS_WARD + sector_hdrs
    xt_hdr_r = r
    hdr_row(ws, all_hdrs, row=r)
    ac = len(ADMIN_HDRS_WARD)
    data_start = r + 1
    r += 1

    # ── DATA ROWS (one per ward) ──
    for ward in sorted(xagg.keys()):
        a = xagg[ward]
        vals = admin_vals_ward(ward, a)
        conf = "indicative"
        if sev_results and ward in sev_results:
            conf = sev_results[ward].get("confidence", "indicative")
        fnt = _font_for_conf(conf)

        # Admin columns
        for ci, v in enumerate(vals, 1):
            ws.cell(r, ci, v).font = fnt

        c = ac + 1  # first sector column

        # Demographics
        ws.cell(r, c, len(a["villages"])).font = fnt; c += 1
        ws.cell(r, c, a["n"]).font = fnt; c += 1
        ws.cell(r, c, a["pop"]).font = fnt; c += 1
        ws.cell(r, c, a["hh"]).font = fnt; c += 1

        # Casualties
        ws.cell(r, c, a["injured"]).font = fnt; c += 1
        ws.cell(r, c, a["missing"]).font = fnt
        if a["missing"] > 0:
            ws.cell(r, c).fill = RED_FILL
        c += 1
        ws.cell(r, c, a["dead"]).font = fnt
        if a["dead"] > 0:
            ws.cell(r, c).fill = RED_FILL
        c += 1

        # Housing
        ws.cell(r, c, a["houses"]).font = fnt; c += 1
        ws.cell(r, c, a["h_minor"]).font = fnt; c += 1
        ws.cell(r, c, a["h_moderate"]).font = fnt; c += 1
        ws.cell(r, c, a["h_significant"]).font = fnt; c += 1
        ws.cell(r, c, a["h_destroyed"]).font = fnt
        if a["h_destroyed"] > 0:
            ws.cell(r, c).fill = RED_FILL
        c += 1
        total_dmg = a["h_minor"] + a["h_moderate"] + a["h_significant"] + a["h_destroyed"]
        ws.cell(r, c, total_dmg).font = D_BOLD; c += 1
        pct_dmg = round(total_dmg / a["houses"] * 100, 1) if a["houses"] > 0 else 0
        ws.cell(r, c, pct_dmg).font = fnt
        if pct_dmg > 60:
            ws.cell(r, c).fill = RED_FILL
        elif pct_dmg > 30:
            ws.cell(r, c).fill = YEL_FILL
        c += 1

        # WASH
        ws.cell(r, c, a["water_damaged"]).font = fnt; c += 1
        ws.cell(r, c, a["water_no_access"]).font = fnt; c += 1
        ws.cell(r, c, a["sanit_no_access"]).font = fnt; c += 1

        # Food Security
        ws.cell(r, c, a["garden_destroyed"]).font = fnt; c += 1
        ws.cell(r, c, a["livestock_affected"]).font = fnt; c += 1
        ws.cell(r, c, a["cash_crops_affected"]).font = fnt; c += 1
        ws.cell(r, c, a["fisheries_affected"]).font = fnt; c += 1
        ws.cell(r, c, a["food_no_access"]).font = fnt; c += 1
        ws.cell(r, c, a["market_no_access"]).font = fnt; c += 1

        # Health
        ws.cell(r, c, a["health_not_functioning"]).font = fnt; c += 1
        ws.cell(r, c, a["health_no_access"]).font = fnt; c += 1

        # Education
        ws.cell(r, c, a["school_not_functioning"]).font = fnt; c += 1
        ws.cell(r, c, a["children_affected"]).font = fnt; c += 1
        ws.cell(r, c, a["edu_no_access"]).font = fnt; c += 1

        # Infrastructure %
        ws.cell(r, c, a["infra_destroyed"]).font = fnt; c += 1
        pct_infra = round(a["infra_destroyed"] / a["infra_checks"] * 100, 1) if a["infra_checks"] > 0 else 0
        ws.cell(r, c, pct_infra).font = fnt
        if pct_infra > 50:
            ws.cell(r, c).fill = RED_FILL
        elif pct_infra > 25:
            ws.cell(r, c).fill = YEL_FILL
        c += 1

        # Services %
        ws.cell(r, c, a["svc_severe"]).font = fnt; c += 1
        pct_svc = round(a["svc_severe"] / a["svc_checks"] * 100, 1) if a["svc_checks"] > 0 else 0
        ws.cell(r, c, pct_svc).font = fnt
        if pct_svc > 30:
            ws.cell(r, c).fill = RED_FILL
        elif pct_svc > 15:
            ws.cell(r, c).fill = YEL_FILL
        c += 1

        # Relief
        ws.cell(r, c, a["no_relief"]).font = fnt
        if a["no_relief"] > 0:
            ws.cell(r, c).fill = RED_FILL
        c += 1

        # Severity
        if sev_results and ward in sev_results:
            sr = sev_results[ward]
            phase = sr["derived"]
            ws.cell(r, c, phase).font = D_BOLD
            ph_fill = PH_FILLS.get(phase)
            ph_font = PH_FONTS.get(phase)
            if ph_fill:
                ws.cell(r, c).fill = ph_fill
            if ph_font:
                ws.cell(r, c).font = ph_font
            c += 1
            ws.cell(r, c, PHASE_LABELS.get(phase, "")).font = fnt; c += 1
            ws.cell(r, c, conf.title()).font = fnt
        else:
            ws.cell(r, c, "").font = fnt; c += 1
            ws.cell(r, c, "").font = fnt; c += 1
            ws.cell(r, c, "").font = fnt

        # Grey out low-confidence rows
        if conf == "low":
            for ci in range(1, len(all_hdrs) + 1):
                ws.cell(r, ci).fill = GRY_FILL

        r += 1

    # Excel Table with autofilter (exclude TOTALS row)
    from openpyxl.utils import get_column_letter
    if r > xt_hdr_r + 1:
        add_table(ws, f"A{xt_hdr_r}:{get_column_letter(len(all_hdrs))}{r - 1}", "CrosstabSummary")

    # ── TOTALS ROW ──
    tot_r = r
    ws.cell(tot_r, ac, "TOTAL").font = D_BOLD
    for ci in range(ac + 1, ac + len(sector_hdrs) - 2):  # skip severity cols
        col_sum = 0
        for ri in range(data_start, tot_r):
            v = ws.cell(ri, ci).value
            if isinstance(v, (int, float)):
                col_sum += v
        ws.cell(tot_r, ci, col_sum).font = D_BOLD

    # ── STACKED BAR: Multi-sector damage by ward ──
    r = tot_r + 3
    n_wards = len(xagg)
    if n_wards:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "stacked"
        bar.title = "Multi-Sector Impact by Ward"
        bar.y_axis.title = "Count"
        bar.style = 10
        # Housing Destroyed, Water Damaged, Gardens Destroyed, Health Not Func, Schools Not Func
        impact_cols = [
            (ac + 12, "Houses Destroyed"),
            (ac + 15, "Water Src Damaged"),
            (ac + 19, "Gardens Destroyed"),
            (ac + 24, "Health Not Func"),
            (ac + 26, "Schools Not Func"),
        ]
        for col_idx, _ in impact_cols:
            bar.add_data(
                Reference(ws, min_col=col_idx, min_row=data_start - 1,
                          max_row=data_start + n_wards - 1),
                titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=ac - 1, min_row=data_start,
                      max_row=data_start + n_wards - 1))
        bar.width = 28
        bar.height = 16
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"A{r}")

    auto_w(ws, len(all_hdrs))
