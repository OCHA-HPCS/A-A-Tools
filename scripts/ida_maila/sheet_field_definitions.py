"""Sheet 14: Field Definitions — data dictionary with sources and collection info."""

from openpyxl.styles import Alignment

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    THIN, WRAP, hdr_row, auto_w, add_logo,
)

# Placeholder — replaced dynamically in write() from actual record dates
_IDA_COLLECTION_RANGE = "collection period unknown"

_IDA_FIELDS = [
    ("Country (ADM0)", "All sheets",
     "Country name: Solomon Islands",
     "COD-AB Solomon Islands (OCHA/HDX)", "Static reference"),
    ("ADM0 P-code", "All sheets",
     "Country-level P-code: SB",
     "COD-AB Solomon Islands (OCHA/HDX)", "Static reference"),
    ("Province (ADM1)", "All sheets",
     "Province name from KoBo form (e.g. Choiseul)",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("ADM1 P-code", "All sheets",
     "Province-level P-code from COD-AB (e.g. SB01 = Choiseul)",
     "COD-AB Solomon Islands (OCHA/HDX)", "Matched during analysis"),
    ("Constituency", "Dashboard, IDA All Data, Severity Derivation",
     "Constituency within Province (sub-ADM1). No COD-AB P-code exists.",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Ward", "Dashboard, IDA All Data, Severity Derivation",
     "Ward within Constituency. Unit of aggregation for analysis.",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Village", "IDA All Data",
     "Village or community name within the Ward",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Assessment Date", "IDA All Data",
     "Date the field assessment was conducted (YYYY-MM-DD)",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Assessment Type", "IDA All Data",
     "Community Assessment or Household Assessment",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Total Population", "Dashboard, Demographics, IDA All Data",
     "Total population in the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Total Households", "Dashboard, IDA All Data",
     "Number of households in the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Total Houses", "Dashboard, Shelter & NFI, IDA All Data",
     "Total dwelling houses in the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Pop M/F by age bracket", "Demographics",
     "Population disaggregated by sex and age (0-5, 5-10, 10-20, 20-40, 40-60, 60+)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Injured (F/M)", "Dashboard, Health & Nutrition, IDA All Data",
     "Number of injured people disaggregated by sex",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Missing (F/M)", "Dashboard, Health & Nutrition, IDA All Data",
     "Number of missing people disaggregated by sex",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Deceased (F/M)", "Dashboard, Health & Nutrition, IDA All Data",
     "Number of deaths disaggregated by sex",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Minor", "Shelter & NFI, IDA All Data",
     "Number of houses with minor damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Moderate", "Shelter & NFI, IDA All Data",
     "Number of houses with moderate damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Significant", "Shelter & NFI, IDA All Data",
     "Number of houses with significant structural damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Destroyed", "Dashboard, Shelter & NFI, IDA All Data",
     "Number of houses completely destroyed / total loss",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Kitchen Partial / Destroyed", "Shelter & NFI",
     "Number of kitchen houses partially damaged or fully destroyed",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Evac Centre Exists", "Shelter & NFI",
     "Whether an evacuation centre is available (Yes/No)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("School Functioning", "Education, Severity Derivation",
     "Is the school functioning? (Yes/No/Partially)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Health Functioning", "Health & Nutrition, Severity Derivation",
     "Is the health facility functioning? (Yes/No/Partially)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Road / Church / Wharf / Water / Bridge Condition", "Infrastructure, Severity Derivation",
     "Infrastructure condition: Destroyed / Damaged and not accessible / "
     "Damaged but repairable / Damaged but still accessible / Not damaged",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Food Garden Damage", "Food Security, Severity Derivation",
     "Level of food garden damage: Completely / Significant Damage / Minor Damage / No Damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Livestock / Cash Crops / Fisheries Affected", "Food Security",
     "Whether livelihoods are affected (Yes/No) with sub-type breakdowns",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Service Access (10 categories)", "Infrastructure, Severity Derivation",
     "Service access severity: Severe / Moderate / Low / No Problem. "
     "Categories: Health, Education, Water, Food, Market, Cooking, "
     "Transport, Fuel, Comms, Sanitation.",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Security Observation", "Protection & Security",
     "Free text observation about community security situation",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Impact Comments", "Protection & Security",
     "Free text general impact observation",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Lat / Lon", "IDA All Data, GIS Export",
     "GPS coordinates of the assessment location (WGS84). "
     "Community GPS preferred; falls back to household GPS.",
     "IOM KoBo Toolbox IDA form (device GPS)", _IDA_COLLECTION_RANGE),
    ("IDA-Derived Phase", "Severity Derivation",
     "IDA-derived severity phase (1-5) computed from six weighted pillars "
     "using IDA field data. Cross-check against official severity.",
     "Computed during analysis", "Computed at analysis time"),
    ("Confidence", "Severity Derivation, Cross-Dimensional Summary",
     "Confidence tier: High, Indicative, or Low. Based on record "
     "count and assessed population per ward.",
     "Computed during analysis", "Computed at analysis time"),
]

_SEVERITY_FIELDS = [
    ("Housing Score (25%)", "Severity Derivation",
     "Pillar score 1–5 based on the percentage of houses with significant "
     "damage or destroyed out of total houses reported. Thresholds: "
     "Phase 5 ≥80%, Phase 4 ≥50%, Phase 3 ≥25%, Phase 2 ≥5%, Phase 1 <5%.",
     "Computed from IDA housing fields",
     "Computed at analysis time"),
    ("Services Access Score (20%)", "Severity Derivation",
     "Pillar score 1–5 based on the percentage of communities with Severe "
     "or Moderate service-access ratings across 10 service categories. "
     "Thresholds: Phase 5 ≥90%, Phase 4 ≥70%, Phase 3 ≥40%, Phase 2 ≥10%.",
     "Computed from IDA service-access fields",
     "Computed at analysis time"),
    ("Food Security Score (15%)", "Severity Derivation",
     "Pillar score 1–5 based on a composite of food garden damage and "
     "food-related service-access severity. "
     "Thresholds: Phase 5 ≥90%, Phase 4 ≥70%, Phase 3 ≥40%, Phase 2 ≥10%.",
     "Computed from IDA food security and garden damage fields",
     "Computed at analysis time"),
    ("Health Score (15%)", "Severity Derivation",
     "Pillar score 1–5 based on a composite of health facility functioning "
     "and health service-access severity. "
     "Thresholds: Phase 5 ≥90%, Phase 4 ≥70%, Phase 3 ≥40%, Phase 2 ≥10%.",
     "Computed from IDA health fields",
     "Computed at analysis time"),
    ("Infrastructure Score (15%)", "Severity Derivation",
     "Pillar score 1–5 based on the percentage of infrastructure assets "
     "rated Destroyed or Damaged and not accessible. "
     "Thresholds: Phase 5 ≥80%, Phase 4 ≥50%, Phase 3 ≥25%, Phase 2 ≥5%.",
     "Computed from IDA infrastructure condition fields",
     "Computed at analysis time"),
    ("Mortality Score (10%)", "Severity Derivation",
     "Pillar score 1–5 based on dead + missing per 1,000 assessed population. "
     "Thresholds: Phase 5 ≥10, Phase 4 ≥3, Phase 3 ≥1, Phase 2 >0, Phase 1 = 0.",
     "Computed from IDA casualty and population fields",
     "Computed at analysis time"),
    ("Weighted Composite", "Severity Derivation",
     "Weighted average of the six pillar scores: "
     "Housing×0.25 + Services×0.20 + Food×0.15 + Health×0.15 "
     "+ Infrastructure×0.15 + Mortality×0.10. Rounded to two decimal places.",
     "Computed during analysis (configurable via ida_severity_policy.json)",
     "Computed at analysis time"),
    ("IDA Phase", "Severity Derivation, Cross-Dimensional Summary",
     "IDA-derived severity phase (1–5) obtained by rounding the weighted "
     "composite score and clamping to the range 1–5. This is an independent "
     "analytical cross-check of impact severity per ward.",
     "Computed during analysis (IDA-derived methodology)",
     "Computed at analysis time"),
    ("Severity Notes", "Severity Derivation",
     "Free-text notes generated during severity scoring, e.g. reasons "
     "for low confidence, missing pillar data, or single-record caveats.",
     "Computed during analysis",
     "Computed at analysis time"),
]

_DERIVED_FIELDS = [
    ("IDA Records (per ward)", "Dashboard, Cross-Dimensional Summary",
     "Count of deduplicated IDA assessment records per ward",
     "Computed from IDA data", "Computed at analysis time"),
    ("Dedup Score", "Data Quality",
     "Pairwise duplicate similarity score (0-1) from multi-signal model: "
     "GPS proximity, date, village name, numeric fields, reporter identity",
     "Computed during analysis", "Computed at analysis time"),
    ("Quality Flags", "IDA All Data, Data Quality",
     "Automated quality flags (e.g. GPS_BOGUS, LIKELY_DUPLICATE, "
     "POP_RATIO_HIGH, HH_POP_MISMATCH, DATE_OUT_OF_RANGE, etc.)",
     "Computed during analysis", "Computed at analysis time"),
    ("Constituency (clean)", "All sheets",
     "Standardised constituency name matched from raw KoBo value "
     "to COD-AB ADM2 (e.g. South Choiseul, NW Choiseul, East Choiseul)",
     "Computed during analysis", "Matched at analysis time"),
    ("Ward (clean)", "All sheets",
     "Standardised ward name matched from raw KoBo value "
     "to COD-AB ADM3",
     "Computed during analysis", "Matched at analysis time"),
    ("Village (clean)", "All sheets",
     "Standardised village name after trimming and normalisation",
     "Computed during analysis", "Matched at analysis time"),
    ("ADM2 P-code", "All sheets with admin columns",
     "Constituency-level P-code from COD-AB (e.g. SB010101 = South Choiseul)",
     "COD-AB Solomon Islands (OCHA/HDX)", "Matched during analysis"),
    ("ADM3 P-code", "All sheets with admin columns",
     "Ward-level P-code from COD-AB (e.g. SB0101010104 = 104 Viviru)",
     "COD-AB Solomon Islands (OCHA/HDX)", "Matched during analysis"),
    ("Injured Total", "Dashboard, Health & Nutrition, Cross-Dimensional Summary",
     "Sum of injured female + injured male per record",
     "Computed from IDA fields", "Computed at analysis time"),
    ("Missing Total", "Dashboard, Health & Nutrition, Cross-Dimensional Summary",
     "Sum of missing female + missing male per record",
     "Computed from IDA fields", "Computed at analysis time"),
    ("Deceased Total", "Dashboard, Health & Nutrition, Cross-Dimensional Summary",
     "Sum of deceased female + deceased male per record",
     "Computed from IDA fields", "Computed at analysis time"),
    ("Housing Damaged Total", "Dashboard, Shelter & NFI, Cross-Dimensional Summary",
     "Sum of minor + moderate + significant + destroyed per record",
     "Computed from IDA housing fields", "Computed at analysis time"),
    ("% Damaged", "Shelter & NFI, Cross-Dimensional Summary",
     "Percentage of total houses damaged or destroyed",
     "Computed from IDA housing fields", "Computed at analysis time"),
]


def write(wb, recs):
    global _IDA_COLLECTION_RANGE
    # Compute actual collection date range from records
    _dates = sorted(set(
        str(r.get("date_parsed", ""))[:10]
        for r in recs if r.get("date_parsed")
    ))
    if _dates:
        _IDA_COLLECTION_RANGE = f"{_dates[0]} to {_dates[-1]}"

    ws = wb.create_sheet("Field Definitions")
    ws.sheet_properties.tabColor = "666666"

    ri = 1
    logo_rows = add_logo(ws, row=1, col=1)
    ri = logo_rows + 2 if logo_rows else 1
    ws.cell(ri, 1, "Field Definitions — Data Dictionary").font = TITLE_FONT
    ws.cell(ri + 1, 1,
            "All fields used in this workbook with sources "
            "and collection periods").font = D_FONT
    ri += 3

    # ── Data Sources Summary ──
    ws.cell(ri, 1, "DATA SOURCES").font = SUB_FONT
    ri += 1
    sources = [
        ("IOM KoBo Toolbox IDA",
         "Initial Damage Assessment form — self-reported by field assessors "
         "for TC Maila in Solomon Islands (Choiseul Province)",
         _IDA_COLLECTION_RANGE,
         "Semi-structured field surveys via mobile devices"),
        ("COD-AB Solomon Islands",
         "Common Operational Dataset — Administrative Boundaries, "
         "Solomon Islands (ADM0–ADM3: Country, Province, Constituency, Ward)",
         "Static reference (updated periodically by OCHA via HDX)",
         "Official boundary polygons, P-codes, admin hierarchy"),
        ("IDA Severity Policy",
         "Configurable severity thresholds and pillar weights "
         "(ida_severity_policy.json)",
         "Analysis configuration",
         "Six-pillar IDA-derived scoring: Housing 25%, Services 20%, "
         "Food 15%, Health 15%, Infrastructure 15%, Mortality 10%"),
    ]
    src_hdrs = ["Source", "Description", "Collection / Acquisition Period",
                "Method"]
    hdr_row(ws, src_hdrs, row=ri)
    ri += 1
    for src in sources:
        for ci, v in enumerate(src, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = WRAP
        ws.row_dimensions[ri].height = 45
        ri += 1

    # ── IDA Fields ──
    ri += 1
    ws.cell(ri, 1, "IDA FIELD DEFINITIONS").font = SUB_FONT
    ri += 1
    hdr = ["Field", "Used In Sheet(s)", "Definition", "Source", "Collection Period"]
    hdr_row(ws, hdr, row=ri)
    ri += 1
    for field_name, sheets, defn, source, period in _IDA_FIELDS:
        ws.cell(ri, 1, field_name).font = D_BOLD
        ws.cell(ri, 2, sheets).font = D_FONT
        ws.cell(ri, 2).alignment = WRAP
        ws.cell(ri, 3, defn).font = D_FONT
        ws.cell(ri, 3).alignment = WRAP
        ws.cell(ri, 4, source).font = D_FONT
        ws.cell(ri, 4).alignment = WRAP
        ws.cell(ri, 5, period).font = D_FONT
        ws.row_dimensions[ri].height = 45
        ri += 1

    # ── Severity / Analysis Fields ──
    ri += 1
    ws.cell(ri, 1, "SEVERITY / ANALYSIS FIELDS").font = SUB_FONT
    ws.cell(ri + 1, 1,
            "These fields are NOT part of the original IDA form. They are "
            "computed during analysis using the methodology described in "
            "the Severity Derivation and Metadata sheets.").font = D_FONT
    ws.merge_cells(start_row=ri + 1, start_column=1,
                   end_row=ri + 1, end_column=5)
    ws.cell(ri + 1, 1).alignment = WRAP
    ri += 2
    hdr_row(ws, hdr, row=ri)
    ri += 1
    for fld in _SEVERITY_FIELDS:
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = WRAP
        ws.row_dimensions[ri].height = 50
        ri += 1

    # ── Other Derived / Computed Fields ──
    ri += 1
    ws.cell(ri, 1, "OTHER DERIVED / COMPUTED FIELDS").font = SUB_FONT
    ri += 1
    hdr_row(ws, hdr, row=ri)
    ri += 1
    for fld in _DERIVED_FIELDS:
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = WRAP
        ws.row_dimensions[ri].height = 45
        ri += 1

    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 55
    ws.column_dimensions["D"].width = 40
    ws.column_dimensions["E"].width = 30
