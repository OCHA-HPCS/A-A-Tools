"""Sheet 12: Metadata & Methodology — data source, limitations, sheet descriptions."""

from datetime import datetime

from openpyxl.styles import Alignment

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, WRAP,
    ADM0_NAME, ADM0_PCODE, ADM1_PCODES,
    ADM2_PCODES, ADM3_PCODES, DATE_CUTOFF,
    add_logo,
)

_WRAP_LABEL = Alignment(wrap_text=True, vertical="top")
_ROW_HT_SINGLE = 30
_ROW_HT_MULTI = 60
_ROW_HT_LONG = 90


def _write_pair(ws, ri, label, text, *, merge=True, row_ht=_ROW_HT_MULTI):
    c_label = ws.cell(ri, 1, label)
    c_label.font = D_BOLD
    c_label.alignment = _WRAP_LABEL
    c_val = ws.cell(ri, 2, text)
    c_val.font = D_FONT
    c_val.alignment = WRAP
    if merge:
        ws.merge_cells(start_row=ri, start_column=2, end_row=ri, end_column=5)
    ws.row_dimensions[ri].height = row_ht


def _write_bullet(ws, ri, text, *, row_ht=_ROW_HT_MULTI):
    ws.cell(ri, 1, "\u2022").font = D_BOLD
    c = ws.cell(ri, 2, text)
    c.font = D_FONT
    c.alignment = WRAP
    ws.merge_cells(start_row=ri, start_column=2, end_row=ri, end_column=5)
    ws.row_dimensions[ri].height = row_ht


def write(wb, recs, totals):
    ws = wb.create_sheet("Metadata & Methodology")
    ws.sheet_properties.tabColor = "808080"
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 40
    ws.column_dimensions["D"].width = 40
    ws.column_dimensions["E"].width = 40

    ri = 1
    logo_rows = add_logo(ws, row=1, col=1)
    ri = logo_rows + 2 if logo_rows else 1
    ws.cell(ri, 1, "Metadata & Methodology").font = TITLE_FONT
    ri += 2

    # ── DATA SOURCE ──
    ws.cell(ri, 1, "DATA SOURCE").font = SUB_FONT
    ri += 1

    wards = set(r["ward_clean"] for r in recs)
    constituencies = set(r["constituency_clean"] for r in recs)

    meta_items = [
        ("Tool",
         "IOM KoBo Toolbox — Initial Damage Assessment (IDA). "
         "Mobile data-collection platform used by field assessors "
         "to record damage observations at community level.",
         _ROW_HT_MULTI),
        ("Form",
         "IDA — Solomon Islands (TC Maila WX042603). "
         "Standardised questionnaire covering housing damage, "
         "population demographics, infrastructure, WASH, food security, "
         "health, education, and protection.",
         _ROW_HT_MULTI),
        ("Data downloaded",
         None, _ROW_HT_SINGLE),  # filled dynamically below
        ("Analysis date",
         f"{datetime.now():%Y-%m-%d %H:%M}", _ROW_HT_SINGLE),
        ("Records",
         f"{len(recs)} valid affected records (85 community + 19 household) — "
         f"Choiseul and Western provinces, "
         f"{len(constituencies)} constituencies, {len(wards)} wards. "
         f"Date filter: submissions from {DATE_CUTOFF:%d %b %Y} onwards "
         f"(test/dummy data before this date excluded per NDMO).",
         _ROW_HT_LONG),
        ("Country",
         f"{ADM0_NAME} (P-code: {ADM0_PCODE})",
         _ROW_HT_SINGLE),
        ("Admin 1 (Province)",
         f"Choiseul (P-code: {ADM1_PCODES.get('Choiseul', 'SB01')})",
         _ROW_HT_SINGLE),
        ("Admin 2 (Constituency)",
         f"{len(ADM2_PCODES)} constituencies in Choiseul: "
         + ", ".join(f"{k} ({v})" for k, v in sorted(ADM2_PCODES.items())),
         _ROW_HT_SINGLE),
        ("Admin 3 (Ward)",
         f"{len(ADM3_PCODES)} wards in Choiseul: "
         + ", ".join(f"{k} ({v})" for k, v in sorted(ADM3_PCODES.items())),
         _ROW_HT_MULTI),
        ("P-code reference",
         "COD-AB Solomon Islands (OCHA/HDX). "
         "Full admin hierarchy: ADM0 = SB (Solomon Islands), "
         "ADM1 = SB01 (Choiseul Province), "
         "ADM2 = Constituency (e.g. SB010101 = South Choiseul), "
         "ADM3 = Ward (e.g. SB0101010104 = 104 Viviru). "
         "All P-codes are sourced from the official COD-AB gazetteer.",
         _ROW_HT_MULTI),
        ("Assessment type",
         "Community Assessment. All 74 valid records are community-level "
         "(not household-level). Demographic data covers community totals "
         "including age/sex breakdown.",
         _ROW_HT_MULTI),
        ("Severity phases",
         "IDA-derived severity scale (1–5). "
         "Phase 1 = Minimal Impact, Phase 2 = Low Impact, Phase 3 = Moderate Impact, "
         "Phase 4 = High Impact, Phase 5 = Extreme Impact. "
         "IDA-derived phases are computed in the 'Severity Derivation' "
         "sheet using six weighted pillars adapted for the Solomon Islands "
         "IDA form indicators.",
         _ROW_HT_MULTI),
    ]
    # Inject dynamic download timestamp
    from .core import download_ts_label
    for i, (label, text, ht) in enumerate(meta_items):
        if label == "Data downloaded":
            meta_items[i] = (label, download_ts_label(), ht)
    for label, text, ht in meta_items:
        _write_pair(ws, ri, label, text, row_ht=ht)
        ri += 1

    # ── METHODOLOGY ──
    ri += 1
    ws.cell(ri, 1, "METHODOLOGY").font = SUB_FONT
    ri += 1
    method_items = [
        ("Record filtering",
         "The IDA export contains all submissions. Only records where "
         "Q2 ('Is the location affected?') = 'Yes' are included in "
         "the analysis. Records with 'No' or blank are excluded. "
         f"Result: {len(recs)} affected records out of the full export.",
         _ROW_HT_LONG),
        ("Unit of analysis",
         "Ward (administrative level below Constituency). "
         "Multiple community assessments within the same ward are "
         "aggregated for summary tables and severity scoring.",
         _ROW_HT_MULTI),
        ("Geographic hierarchy",
         "Solomon Islands uses: Country → Province → Constituency → "
         "Ward → Village. The IDA form captures Province (ADM1), "
         "Constituency (ADM2), Ward (ADM3), and Village. COD-AB P-codes "
         "are assigned at all four admin levels: ADM0 (SB), ADM1 (SB01), "
         "ADM2 (e.g. SB010101 = South Choiseul), ADM3 (e.g. SB0101010104 = "
         "104 Viviru). All sheets include full admin hierarchy columns.",
         _ROW_HT_LONG),
        ("Aggregation",
         "Records are grouped by Ward. Within each ward, numeric "
         "fields (population, households, housing damage, casualties) "
         "are summed. Service access and infrastructure condition "
         "fields use frequency counts by severity level.",
         _ROW_HT_LONG),
        ("Severity scoring",
         "Six pillars are each scored 1–5 using configurable thresholds "
         "from config/ida_severity_policy.json, adapted for the Solomon "
         "Islands IDA form:\n"
         "  • Housing (25%) — % houses significant/destroyed of total\n"
         "  • Services Access (20%) — % communities with Severe/Moderate access\n"
         "  • Food Security (15%) — food garden damage + food service access\n"
         "  • Health (15%) — health facility functionality + health service access\n"
         "  • Infrastructure (15%) — roads/bridge/wharf destruction rate\n"
         "  • Mortality (10%) — dead + missing per 1,000 assessed pop\n"
         "A weighted composite produces the IDA-derived phase per ward.",
         _ROW_HT_LONG + 30),
        ("Confidence tiers",
         "Confidence is tagged per ward:\n"
         "  • High: ≥5 community records AND ≥500 assessed population\n"
         "  • Indicative: ≥2 records AND ≥100 assessed population\n"
         "  • Low: fewer records or insufficient data\n"
         "Single-record wards are expected in rapid assessment contexts.",
         _ROW_HT_LONG),
    ]
    for label, text, ht in method_items:
        _write_pair(ws, ri, label, text, row_ht=ht)
        ri += 1

    # ── LIMITATIONS ──
    ri += 1
    ws.cell(ri, 1, "LIMITATIONS").font = SUB_FONT
    ri += 1
    limitations = [
        ("This data comes from an Initial Damage Assessment (IDA). "
         "It captures early observations only and is NOT a complete "
         "picture of all damage caused by TC Maila.",
         _ROW_HT_MULTI),
        ("All records are from Choiseul and Western provinces only. Other affected "
         "provinces (if any) are not represented in this dataset.",
         _ROW_HT_MULTI),
        ("Data prior to 16 April 2026 has been excluded per NDMO guidance — "
         "those rows contained dummy/test entries created during form rollout "
         "(including fictitious deaths and missing persons).",
         _ROW_HT_MULTI),
        ("GPS GAPS: 22 of 104 records (21%) have no GPS coordinates at all "
         "(community or household). 16 community-level records are missing "
         "community GPS. This limits spatial analysis and mapping coverage.",
         _ROW_HT_MULTI),
        ("MIXED ASSESSMENT TYPES: The dataset contains 85 community-level and "
         "19 household-level assessments. Household records do not carry "
         "community demographic fields (total population, total households, "
         "total dwelling houses). These two types are not directly additive "
         "for population totals.",
         _ROW_HT_MULTI),
        ("MISSING PERSONS: 1 record reports 3 missing persons (male). NDMO "
         "indicated deaths and missing should be zero — this value may be "
         "a residual data-entry error and should be verified with field teams.",
         _ROW_HT_MULTI),
        ("Ward and Constituency names from the KoBo form are matched "
         "to COD-AB ADM2 (Constituency) and ADM3 (Ward) P-codes during "
         "analysis. Unmatched or misspelled names are flagged in the "
         "Data Quality sheet.",
         _ROW_HT_MULTI),
        ("Population and household figures are self-reported by "
         "community leaders during the assessment. They may differ "
         "from official census numbers.",
         _ROW_HT_MULTI),
        ("Data entry errors may be present. Not all fields are "
         "completed for every record.",
         _ROW_HT_MULTI),
        ("This assessment was conducted in the immediate aftermath "
         "of TC Maila. Conditions on the ground may have changed "
         "since the data was collected.",
         _ROW_HT_MULTI),
        ("Food garden damage, livestock impact, and cash crop damage "
         "are qualitative assessments by community leaders, not formal "
         "agricultural surveys.",
         _ROW_HT_MULTI),
        ("Service access ratings (Severe/Moderate/Low/No Problem) "
         "are subjective community assessments.",
         _ROW_HT_MULTI),
    ]
    for text, ht in limitations:
        _write_bullet(ws, ri, text, row_ht=ht)
        ri += 1

    # ── SHEET DESCRIPTIONS ──
    ri += 1
    ws.cell(ri, 1, "SHEET DESCRIPTIONS").font = SUB_FONT
    ri += 1
    sheets_desc = [
        ("Dashboard",
         "High-level overview: key numbers (population affected, "
         "houses destroyed, etc.), summary charts, ward summary table "
         "with COD-AB P-codes."),
        ("IDA All Data",
         "Every individual community assessment record with all key "
         "fields. Includes COD-AB P-codes. Excel Table with autofilter."),
        ("Demographics",
         "Population pyramid by age/sex brackets, vulnerable groups "
         "(pregnant, breastfeeding, disability), population by ward."),
        ("Shelter & NFI",
         "Housing damage by ward (Minor/Moderate/Significant/Destroyed), "
         "kitchen damage, evacuation centre availability."),
        ("WASH Analysis",
         "Water infrastructure condition, clean water service access, "
         "sanitation service access, per-village WASH detail."),
        ("Food Security",
         "Food garden damage, livestock and cash crop impacts, "
         "fisheries, food and market service access."),
        ("Health & Nutrition",
         "Casualty KPIs, health facility functionality, reasons for "
         "non-functionality, health service access."),
        ("Education",
         "School functionality, reasons for non-functioning, "
         "school children affected, education service access."),
        ("Protection & Security",
         "Security observations and general impact comments by village."),
        ("Infrastructure",
         "Infrastructure condition traffic-light gauges (roads, church, "
         "wharf, water, bridge) and 10-service access matrix."),
        ("Relief & Assistance",
         "Aid types received and providers (currently empty in data). "
         "Sankey diagram cross-tabulation for PowerBI."),
        ("Severity Derivation",
         "IDA-derived severity phases per ward using six weighted "
         "pillars adapted for Solomon Islands indicators."),
        ("Cross-Dimensional Summary",
         "Consolidated multi-sector aggregates at Ward (Admin 3) level. "
         "One row per ward with demographics, casualties, housing, WASH, "
         "food security, health, education, infrastructure, relief, and "
         "severity columns. Stacked bar chart of multi-sector impact."),
        ("Metadata & Methodology",
         "This sheet \u2014 explains where the data comes from, how it "
         "was processed, and what the limitations are."),
        ("Field Definitions",
         "Data dictionary for all fields used in the analysis, "
         "including IDA form fields, severity/analysis fields, "
         "and derived/computed fields with sources."),
        ("Data Quality",
         "Automated quality flags (14 checks), duplicate detection "
         "results, and severity confidence assessment. Flagged records "
         "are NOT removed — they are presented for analyst review."),
    ]
    for sheet_name, desc in sheets_desc:
        _write_pair(ws, ri, sheet_name, desc, row_ht=_ROW_HT_MULTI)
        ri += 1
