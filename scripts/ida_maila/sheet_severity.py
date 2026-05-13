"""Sheet 13: Severity Derivation — IDA field-data methodology and results for Solomon Islands."""

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    PH_FILLS, PH_FONTS, GRY_FILL, WRAP,
    PHASE_LABELS, PHASE_DEFINITIONS,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    hdr_row, auto_w, add_logo, add_table,
)
from .severity import PILLAR_W

_LOW_CONF_FONT = Font(name="Calibri", size=10, italic=True, color="999999")
_IND_CONF_FONT = Font(name="Calibri", size=10, color="666666")


def write(wb, sev_results):
    ws = wb.create_sheet("Severity Derivation")
    ws.sheet_properties.tabColor = "C80000"

    ri = 1
    logo_rows = add_logo(ws, row=1, col=1)
    ri = logo_rows + 2 if logo_rows else 1
    ws.cell(ri, 1,
            "Severity Derivation — TC Maila (Solomon Islands)").font = TITLE_FONT
    ri += 2

    # ── Methodology ──
    ws.cell(ri, 1, "METHODOLOGY").font = SUB_FONT
    ri += 1
    meth_text = [
        ("Purpose",
         "Derive severity phases (1-5) from IDA field indicators "
         "using a rapid initial assessment methodology aligned with "
         "humanitarian standards. Adapted for the Solomon Islands "
         "IDA form which uses service access levels, infrastructure "
         "conditions, and food garden damage as primary indicators. "
         "The result provides a transparent, data-driven severity "
         "assessment per Ward."),
        ("Unit of analysis",
         "Ward (administrative level below Constituency). "
         "Multiple community assessments within the same ward "
         "are aggregated."),
        ("Geographic context",
         f"Country: {ADM0_NAME} ({ADM0_PCODE}). "
         f"Provinces: Choiseul ({ADM1_PCODES.get('Choiseul', 'SB01')}), "
         f"Western ({ADM1_PCODES.get('Western', 'SB02')}). "
         "Ward names from IDA form mapped to COD-AB P-codes."),
        ("Scoring approach",
         "Six pillars are each scored 1-5 using SLB-adapted thresholds. "
         "A weighted composite produces the IDA-derived phase. "
         "Confidence is tagged as high (≥5 records, ≥500 pop), "
         "indicative (≥2 records, ≥100 pop), or low (insufficient data)."),
    ]
    for k, v in meth_text:
        ws.cell(ri, 1, k).font = D_BOLD
        ws.cell(ri, 2, v).font = D_FONT
        ws.merge_cells(start_row=ri, start_column=2,
                       end_row=ri, end_column=6)
        ws.cell(ri, 2).alignment = WRAP
        ws.row_dimensions[ri].height = 60
        ri += 1

    # ── Severity scale definitions ──
    ri += 1
    ws.cell(ri, 1, "SEVERITY SCALE (IDA-DERIVED)").font = SUB_FONT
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
        ws.cell(ri, 3).alignment = WRAP
        ws.row_dimensions[ri].height = 45
        ri += 1

    # ── Pillar definitions (SLB-adapted) ──
    ri += 1
    ws.cell(ri, 1,
            "PILLAR DEFINITIONS & THRESHOLDS (Solomon Islands)").font = SUB_FONT
    ri += 1
    pillar_defs = [
        ("Pillar", "Weight", "Indicator",
         "Phase 5", "Phase 4",
         "Phase 3", "Phase 2", "Phase 1"),
        ("Housing", "25%",
         "% houses significant/destroyed of total",
         "≥80%", "≥50%", "≥25%", ">5%", "≤5%"),
        ("Services Access", "20%",
         "% communities with Severe/Moderate access "
         "(health, education, water, food)",
         "≥90%", "≥70%", "≥40%", ">10%", "≤10%"),
        ("Food Security", "15%",
         "Composite: 60% food garden damage level + "
         "40% food service access impairment",
         "≥90%", "≥70%", "≥40%", ">10%", "≤10%"),
        ("Health", "15%",
         "Composite: 50% health facility non-functional + "
         "50% health service access impairment",
         "≥90%", "≥70%", "≥40%", ">10%", "≤10%"),
        ("Infrastructure", "15%",
         "% infrastructure checks destroyed/inaccessible "
         "(roads, bridge, wharf, water, church)",
         "≥80%", "≥60%", "≥30%", ">5%", "≤5%"),
        ("Mortality", "10%",
         "Dead + missing per 1,000 assessed pop",
         "≥10", "≥3", "≥1", ">0", "0"),
    ]
    for row_data in pillar_defs:
        for ci, val in enumerate(row_data, 1):
            c = ws.cell(ri, ci, val)
            if row_data == pillar_defs[0]:
                c.font = HDR_FONT
                c.fill = HDR_FILL
            else:
                c.font = D_FONT
                c.alignment = WRAP
        ws.row_dimensions[ri].height = 40
        ri += 1

    # ── Composite formula ──
    ri += 1
    ws.cell(ri, 1, "COMPOSITE FORMULA").font = SUB_FONT
    ri += 1
    formula_txt = (
        "Derived Phase = round( "
        "Housing×0.25 + Services×0.20 + Food×0.15 + "
        "Health×0.15 + Infrastructure×0.15 + Mortality×0.10 ), "
        "clamped to [1, 5]"
    )
    ws.cell(ri, 1, formula_txt).font = D_FONT
    ws.merge_cells(start_row=ri, start_column=1,
                   end_row=ri, end_column=6)

    # ── Ward results table ──
    ri += 2
    ws.cell(ri, 1,
            "WARD SEVERITY SCORES").font = SUB_FONT
    ri += 1
    sev_h = [
        "Ward", "Constituency",
        "ADM0 P-code", "ADM1 P-code",
        "Records", "Pop", "Houses",
        "Housing (25%)", "Services (20%)", "Food (15%)",
        "Health (15%)", "Infra (15%)", "Mortality (10%)",
        "Weighted", "IDA Phase", "Confidence", "Notes",
    ]
    hdr_row(ws, sev_h, ri)
    sev_hdr_r = ri
    sev_data_start = ri + 1
    ri += 1

    for w in sorted(sev_results.keys()):
        sr = sev_results[w]
        p = sr["pillars"]
        a = sr["agg"]
        derived = sr["derived"]
        phase_label = PHASE_LABELS.get(derived, str(derived))

        vals = [
            w, a.get("constituency", ""),
            ADM0_PCODE, ADM1_PCODES.get("Choiseul", "SB01"),
            a["n"], a["pop"], a["houses"],
            p["Housing"], p["Services Access"], p["Food Security"],
            p["Health"], p["Infrastructure"], p["Mortality"],
            round(sr["weighted"], 2), phase_label,
            sr["confidence"],
            "; ".join(sr.get("notes", [])),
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
            c.alignment = WRAP
            # Colour pillar score cells (columns 8-13)
            if 8 <= ci <= 13 and isinstance(v, int):
                if v in PH_FILLS:
                    c.fill = PH_FILLS[v]
                    if v in PH_FONTS:
                        c.font = PH_FONTS[v]
            # Colour derived phase cell (column 15)
            if ci == 15 and isinstance(v, str):
                pn = {lbl: n for n, lbl in PHASE_LABELS.items()}.get(v)
                if pn and pn in PH_FILLS:
                    c.fill = PH_FILLS[pn]
                    if pn in PH_FONTS:
                        c.font = PH_FONTS[pn]
            # Grey out low-confidence non-score cells
            if conf == "low" and ci not in range(8, 16):
                c.fill = GRY_FILL
        ri += 1

    from openpyxl.utils import get_column_letter
    if ri > sev_hdr_r + 1:
        add_table(ws, f"A{sev_hdr_r}:{get_column_letter(len(sev_h))}{ri - 1}", "SeverityScores")

    # ── Bar chart ──
    if sev_results:
        bar = BarChart()
        bar.type = "col"
        bar.grouping = "clustered"
        bar.title = "IDA-Derived Severity Phase by Ward"
        bar.y_axis.title = "Severity Phase"
        bar.y_axis.scaling.min = 0
        bar.y_axis.scaling.max = 5
        bar.style = 10
        # Weighted score column (14)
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

    auto_w(ws, len(sev_h))
