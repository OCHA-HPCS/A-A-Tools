"""Sheet 12: Severity Derivation — IDA field-data methodology and results."""

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    PH_FILLS, PH_FONTS, GRY_FILL,
    PHASE_LABELS, PHASE_DEFINITIONS,
    hdr_row, auto_w,
)
from .severity import PILLAR_W

_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")


def write(wb, sev_results, pcm):
    ws = wb.create_sheet("Severity Derivation")
    ws.sheet_properties.tabColor = "C80000"

    ri = 1
    ws.cell(ri, 1,
            "Severity Derivation — IDA Field-Data Methodology").font = TITLE_FONT
    ri += 2

    # Methodology
    ws.cell(ri, 1, "METHODOLOGY").font = SUB_FONT
    ri += 1
    meth_text = [
        ("Purpose",
         "Derive severity phases (1-5) using a 3-tier priority: "
         "(1) IDA field verification (highest — 39 municipalities), "
         "(2) Satellite imagery where no IDA exists, "
         "(3) SDR secondary data as fallback. "
         "IDA takes precedence as ground-truth field data. "
         "Single-record municipalities are expected and valid."),
        ("Unit of analysis",
         "Municipality (matched via P-code). Multiple IDA records "
         "per municipality are aggregated where available."),
        ("Scoring approach",
         "Six pillars are each scored 1-5 using configurable thresholds "
         "(from config/ida_severity_policy.json). A weighted composite "
         "produces the IDA-derived phase. Confidence is tagged as "
         "high (>=2 records, >=100 pop), indicative (>=1 record, "
         ">=50 pop), or low (insufficient data)."),
    ]
    for k, v in meth_text:
        ws.cell(ri, 1, k).font = D_BOLD
        ws.cell(ri, 2, v).font = D_FONT
        ws.merge_cells(start_row=ri, start_column=2,
                       end_row=ri, end_column=5)
        ws.cell(ri, 2).alignment = Alignment(wrap_text=True)
        ri += 1

    # Severity scale definitions
    ri += 1
    ws.cell(ri, 1, "SEVERITY SCALE").font = SUB_FONT
    ri += 1
    scale_hdr = ["Phase", "Classification", "Qualitative Definition"]
    for ci, val in enumerate(scale_hdr, 1):
        c = ws.cell(ri, ci, val)
        c.font = HDR_FONT
        c.fill = HDR_FILL
    ri += 1
    for phase_num in (5, 4, 3, 2, 1):
        label = PHASE_LABELS[phase_num]
        defn = PHASE_DEFINITIONS[phase_num]
        ws.cell(ri, 1, phase_num).font = D_BOLD
        if phase_num in PH_FILLS:
            ws.cell(ri, 1).fill = PH_FILLS[phase_num]
            ws.cell(ri, 1).font = PH_FONTS.get(phase_num, D_BOLD)
        ws.cell(ri, 2, label).font = D_BOLD
        ws.cell(ri, 3, defn).font = D_FONT
        ws.merge_cells(start_row=ri, start_column=3,
                       end_row=ri, end_column=8)
        ws.cell(ri, 3).alignment = Alignment(wrap_text=True)
        ri += 1

    # Pillar definitions
    ri += 1
    ws.cell(ri, 1, "PILLAR DEFINITIONS & THRESHOLDS").font = SUB_FONT
    ri += 1
    pillar_defs = [
        ("Pillar", "Weight", "Indicator",
         "Phase 5 – Extreme impact", "Phase 4 – High impact",
         "Phase 3 – Moderate impact", "Phase 2 – Low impact", "Phase 1 – Minimal impact"),
        ("Housing", "25%",
         "% houses destroyed + major-damaged / total",
         ">=90%", ">=60%", ">=30%", ">0%", "0% or no data"),
        ("Displacement", "20%",
         "Displaced pop / assessed pop",
         ">=80%", ">=50%", ">=20%", ">0%", "0% or no data"),
        ("WASH", "20%",
         "% records where water is NOT safe to drink",
         ">=95%", ">=70%", ">=40%", ">0%", "0% or no data"),
        ("Food Security", "15%",
         "Worst food-supply duration across records",
         "<1wk & 2+ recs", "<1wk or =1wk", "2 weeks", "3 weeks", ">=4 weeks"),
        ("Health", "10%",
         "Avg of (% no health access, % medicines unavailable)",
         ">=90%", ">=70%", ">=40%", ">0%", "0% or no data"),
        ("Mortality", "10%",
         "Dead + missing per 1,000 assessed pop",
         ">=10", ">=3", ">=1", ">0", "0 or no data"),
    ]
    for row_data in pillar_defs:
        for ci, val in enumerate(row_data, 1):
            c = ws.cell(ri, ci, val)
            if row_data == pillar_defs[0]:
                c.font = HDR_FONT
                c.fill = HDR_FILL
            else:
                c.font = D_FONT
        ri += 1
    # Colour header row
    for ci in range(1, 9):
        ws.cell(ri - len(pillar_defs), ci).font = HDR_FONT
        ws.cell(ri - len(pillar_defs), ci).fill = HDR_FILL

    # Composite formula
    ri += 1
    ws.cell(ri, 1, "COMPOSITE FORMULA").font = SUB_FONT
    ri += 1
    formula_txt = (
        "Derived Phase = round( "
        "Housing\u00d70.25 + Displacement\u00d70.20 + WASH\u00d70.20 + "
        "Food\u00d70.15 + Health\u00d70.10 + Mortality\u00d70.10 ), "
        "clamped to [1, 5]"
    )
    ws.cell(ri, 1, formula_txt).font = D_FONT
    ws.merge_cells(start_row=ri, start_column=1,
                   end_row=ri, end_column=5)

    # Municipality results table
    ri += 2
    ws.cell(ri, 1,
            "MUNICIPALITY SEVERITY SCORES").font = SUB_FONT
    ri += 1
    sev_h = ["Municipality", "Region", "Sub-group", "Main/Outer",
             "Source Type", "Records", "Pop",
             "Housing (25%)", "Displacement (20%)", "WASH (20%)",
             "Food (15%)", "Health (10%)", "Mortality (10%)",
             "Weighted", "IDA Phase", "Confidence", "Notes"]
    hdr_row(ws, sev_h, ri)
    sev_data_start = ri + 1
    ri += 1

    for m in sorted(sev_results.keys()):
        sr = sev_results[m]
        p = sr["pillars"]
        a = sr["agg"]
        pc_info = pcm.get(m.lower())
        region = pc_info["region"] if pc_info else ""
        sub_grp = pc_info.get("sub_group", "") if pc_info else ""
        main_out = pc_info.get("main_outer", "") if pc_info else ""

        derived = sr["derived"]
        phase_label = PHASE_LABELS.get(derived, str(derived))
        src_type = "IDA"  # all sev_results entries are IDA-derived
        vals = [
            m, region, sub_grp, main_out, src_type,
            a["n"], a["pop"],
            p["Housing"], p["Displacement"], p["WASH"],
            p["Food Security"], p["Health"], p["Mortality"],
            round(sr["weighted"], 2), phase_label,
            sr["confidence"],
            ", ".join(sr.get("notes", [])),
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            conf = sr["confidence"]
            if conf == "low":
                c.font = _LOW_CONF_FONT
            elif conf == "indicative":
                c.font = _IND_CONF_FONT
            else:
                c.font = D_FONT
            if 8 <= ci <= 13 and isinstance(v, int):
                if v in PH_FILLS:
                    c.fill = PH_FILLS[v]
                    c.font = PH_FONTS.get(v, D_FONT)
            if ci == 15 and isinstance(v, str) and v in PHASE_LABELS.values():
                pn = {lbl: n for n, lbl in PHASE_LABELS.items()}[v]
                if pn in PH_FILLS:
                    c.fill = PH_FILLS[pn]
                    c.font = PH_FONTS.get(pn, D_FONT)
            if conf == "low" and ci not in range(8, 16):
                c.fill = GRY_FILL
        ri += 1

    # Bar chart
    if sev_results:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "clustered"
        bar.title = "IDA-Derived Severity Phase by Municipality"
        bar.y_axis.title = "Severity Phase"
        bar.y_axis.scaling.min = 0
        bar.y_axis.scaling.max = 5
        bar.style = 10
        bar.add_data(
            Reference(ws, min_col=14, min_row=sev_data_start - 1,
                      max_row=ri - 1), titles_from_data=True)
        bar.set_categories(
            Reference(ws, min_col=1, min_row=sev_data_start,
                      max_row=ri - 1))
        bar.width = 24
        bar.height = 12
        dl = DataLabelList()
        dl.showVal = True
        for s in bar.series:
            s.dLbls = dl
        ws.add_chart(bar, f"A{ri + 1}")

    # Notes
    ri += 18
    ws.cell(ri, 1, "NOTES").font = SUB_FONT
    ri += 1
    sev_notes = [
        "This analysis uses a rapid initial assessment "
        "methodology aligned with humanitarian severity standards. "
        "Single-record municipalities are normal for IDA "
        "and are rated 'indicative' confidence, not 'low'.",
        "IDA-derived severity takes precedence over SDR/satellite "
        "phases. The 3-tier merge priority is: IDA (field) > "
        "Satellite (Copernicus/WFP) > SDR (secondary data).",
        "IDA-derived severity is computed for municipalities with field "
        "data; remaining municipalities retain SDR/satellite-assigned phase.",
        "Thresholds and weights are configurable via "
        "config/ida_severity_policy.json.",
        "Low-confidence rows (greyed) indicate insufficient data "
        "(very small population or missing records). Indicative rows "
        "have lighter text to signal single-record data.",
        "Housing score uses destroyed + major-damaged houses as "
        "fraction of total houses reported (not total housing stock).",
        "Food security score uses the WORST (shortest supply) "
        "reported across all records for that municipality.",
    ]
    for note in sev_notes:
        ws.cell(ri, 1, "\u2022").font = D_BOLD
        ws.cell(ri, 2, note).font = D_FONT
        ws.merge_cells(start_row=ri, start_column=2,
                       end_row=ri, end_column=5)
        ws.cell(ri, 2).alignment = Alignment(wrap_text=True)
        ri += 1

    auto_w(ws, len(sev_h))
