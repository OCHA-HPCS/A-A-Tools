"""Sheet 16: Field Definitions — data dictionary with sources and collection info."""

from openpyxl.styles import Alignment

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    THIN, hdr_row, auto_w,
)

# Placeholder — replaced dynamically by write() with actual date range
_IDA_COLLECTION_RANGE = "IDA collection period"

# (Field, Sheet(s), Definition, Source, Collection period / notes)
_IDA_FIELDS = [
    ("Municipality (raw)", "IDA All Data",
     "Municipality name as entered by the field assessor",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Municipality (official)", "IDA All Data",
     "Standardised municipality name matched to COD-AB ADM2",
     "COD-AB FSM Admin Level 2 (OCHA)",
     "Matched during analysis via exact/alias/fuzzy lookup"),
    ("Village", "IDA All Data",
     "Village or community name within the municipality",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Date", "IDA All Data",
     "Date the field assessment was conducted (YYYY-MM-DD)",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Disaster Name", "IDA All Data",
     "Name of the disaster event reported by assessor",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("HH", "IDA All Data",
     "Number of households in the assessed area",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Pop", "IDA All Data, Dashboard",
     "Total population in the assessed area",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Female", "IDA All Data",
     "Female population count",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Male", "IDA All Data",
     "Male population count",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Sick", "IDA All Data, Dashboard",
     "Number of people reported sick",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Injured", "IDA All Data, Dashboard",
     "Number of people reported injured",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Missing", "IDA All Data, Dashboard",
     "Number of people reported missing",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Dead", "IDA All Data, Dashboard",
     "Number of deaths reported",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses OK", "IDA All Data, Housing Analysis, Satellite Comparison",
     "Number of houses with no damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Minor", "IDA All Data, Housing Analysis, Satellite Comparison",
     "Number of houses with minor damage (cosmetic, non-structural)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Major", "IDA All Data, Housing Analysis, Satellite Comparison",
     "Number of houses with major structural damage",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Houses Destroyed", "IDA All Data, Housing Analysis, Dashboard, Satellite Comparison",
     "Number of houses completely destroyed / total loss",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Displaced HH", "IDA All Data, Displacement",
     "Number of displaced households",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Displaced Pop", "IDA All Data, Dashboard, Displacement",
     "Total displaced population",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Displaced F / Displaced M", "IDA All Data, Displacement",
     "Displaced population disaggregated by sex",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Food Supply", "IDA All Data, Food Security",
     "Duration of current food supply (e.g. 'One week', 'Two weeks')",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Safe", "IDA All Data, WASH Analysis",
     "Is safe drinking water available? (Yes/No)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Cook", "IDA All Data, WASH Analysis",
     "Is water for cooking available? (Yes/No)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Coping", "IDA All Data",
     "Coping mechanism description",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("School Access", "IDA All Data",
     "Can children access school? (Yes/No/Partially)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Health Access", "IDA All Data, Health & Wellbeing",
     "Can people access health facilities? (Yes/No/Partially)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Psychosocial", "IDA All Data, Health & Wellbeing",
     "Need for psychosocial support (Yes/No)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Medicines", "IDA All Data, Health & Wellbeing",
     "Availability of essential medicines (Available/Not Available/Limited)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Reporter", "IDA All Data",
     "Name of the field assessor who submitted the record",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Title", "IDA All Data",
     "Title/role of the field assessor",
     "IOM KoBo Toolbox IDA form", _IDA_COLLECTION_RANGE),
    ("Lat / Lon", "IDA All Data",
     "GPS coordinates of the assessment location (WGS84)",
     "IOM KoBo Toolbox IDA form (device GPS)", _IDA_COLLECTION_RANGE),
    ("P-code", "IDA All Data, Dashboard, Coverage, Satellite Comparison",
     "Administrative boundary place code (ADM2 level, e.g. FM205)",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Match", "IDA All Data",
     "P-code match type: exact, alias, or fuzzy (prefix)",
     "Computed during analysis", "Computed at analysis time"),
    ("Phase", "IDA All Data, Sinlaku Detail",
     "JIAF severity phase (1-5) from SDR/chuuk_severity.csv",
     "SDR severity assessment (OCHA/IOM)", "2026-04-22"),
    ("Region", "IDA All Data, Dashboard, Cross Tabulations, Satellite Comparison",
     "Geographic region within Chuuk/Yap (e.g. Chuuk Lagoon, Northwest, Mortlocks, Yap - Lamotrek/Satawal)",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Sub-group", "IDA All Data, Dashboard, Satellite Comparison",
     "Island sub-group classification within region",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Main/Outer", "IDA All Data, Dashboard, Satellite Comparison",
     "Whether municipality is on a Main island or Outer island",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Pop 2024", "IDA All Data",
     "Official 2024 census population for the municipality",
     "COD-AB FSM Admin Level 2 (OCHA)", "2024 census"),
    ("Flags", "IDA All Data, Data Quality",
     "Automated quality flags (e.g. GPS_BOGUS, LIKELY_DUPLICATE, "
     "TEMPORAL_CLUSTER, CROSS_MUNI_GPS, POP_RATIO_HIGH, etc.)",
     "Computed during analysis", "Computed at analysis time"),
    ("Confidence", "Dashboard, Cross Tabulations, Severity Derivation, Satellite Comparison",
     "MIRA-aligned confidence tier: High, Indicative, or Low. "
     "Based on record count, data completeness, and cross-source agreement.",
     "Computed during analysis (MIRA methodology)", "Computed at analysis time"),
    ("Affected Population (Central)", "Affected Population, GIS Export, Severity CSV",
     "Estimated affected population per municipality using the Severity – Central "
     "model (Phase 4=100%, Phase 3=80%, Phase 2=40%, Phase 1=10%). Pure "
     "severity-proportional estimate without IDA floor adjustments.",
     "Computed: severity phase fraction × municipal population (2024 est.)",
     "Computed at analysis time"),
]

_SAT_FIELDS = [
    ("Municipality (ADM2)", "Sat Imagery All Data, Satellite Comparison",
     "Municipality assigned via spatial join (point-in-polygon to ADM2 boundaries)",
     "Copernicus EMS + COD-AB FSM ADM2 spatial join",
     "Post-event imagery; spatial join computed at analysis time"),
    ("P-code (ADM2)", "Sat Imagery All Data, Satellite Comparison",
     "Administrative boundary code from ADM2 spatial join",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Object Type", "Sat Imagery All Data",
     "Type of built-up structure identified in imagery",
     "Copernicus EMS post-event damage assessment", "Post-event satellite imagery"),
    ("Object Category", "Sat Imagery All Data",
     "Category of structure: Residential, Non residential, or unclassified",
     "Copernicus EMS post-event damage assessment", "Post-event satellite imagery"),
    ("Damage Grade", "Sat Imagery All Data, Satellite Comparison",
     "Satellite-assessed damage level: Destroyed, Damaged, or Possibly damaged. "
     "Based on photo-interpretation of high-resolution imagery.",
     "Copernicus EMS post-event damage assessment", "Post-event satellite imagery"),
    ("Detection Method", "Sat Imagery All Data",
     "Method used to detect damage (e.g. photo-interpretation)",
     "Copernicus EMS post-event damage assessment", "Post-event satellite imagery"),
    ("Latitude / Longitude", "Sat Imagery All Data",
     "WGS84 coordinates of the damaged structure centroid",
     "Copernicus EMS post-event damage assessment", "Post-event satellite imagery"),
    ("ADM1 Name / ADM1 P-code", "Sat Imagery All Data",
     "State-level administrative attribution (Chuuk)",
     "Copernicus EMS original attribution", "Post-event satellite imagery"),
    ("Sat Total", "Satellite Comparison",
     "Total satellite-detected structures in the municipality",
     "Copernicus EMS (aggregated during analysis)",
     "Post-event satellite imagery"),
    ("Sat Destroyed", "Satellite Comparison",
     "Count of structures graded 'Destroyed' by satellite in the municipality",
     "Copernicus EMS (aggregated during analysis)",
     "Post-event satellite imagery"),
    ("Sat Damaged", "Satellite Comparison",
     "Count of structures graded 'Damaged' by satellite in the municipality",
     "Copernicus EMS (aggregated during analysis)",
     "Post-event satellite imagery"),
    ("Sat Possibly Damaged", "Satellite Comparison",
     "Count of structures graded 'Possibly damaged' by satellite in the municipality",
     "Copernicus EMS (aggregated during analysis)",
     "Post-event satellite imagery"),
    ("Divergence", "Satellite Comparison",
     "DIVERGENT flag triggered when IDA and satellite 'destroyed' counts "
     "differ by >3x for the same municipality. Shows ratio (e.g. DIVERGENT(7.9x)). "
     "Highlights need for field verification, not an error in either source.",
     "Computed during analysis", "Computed at analysis time"),
]

_WFP_FIELDS = [
    ("ADM0 Name / ADM0 P-code", "WFP Sat All Data",
     "Country-level attribution (Federated States of Micronesia / FSM)",
     "COD-AB FSM", "Static reference dataset"),
    ("ADM1 Name / ADM1 P-code", "WFP Sat All Data",
     "State-level attribution (Chuuk / FM02)",
     "COD-AB FSM", "Static reference dataset"),
    ("Municipality (ADM2)", "WFP Sat All Data, Satellite Comparison",
     "Municipality assigned via spatial join (point-in-polygon to ADM2 boundaries)",
     "WFP/Vantor + COD-AB FSM ADM2 spatial join",
     "Post-event imagery; spatial join computed at analysis time"),
    ("P-code (ADM2)", "WFP Sat All Data, Satellite Comparison",
     "Administrative boundary code from ADM2 spatial join",
     "COD-AB FSM Admin Level 2 (OCHA)", "Static reference dataset"),
    ("Damage Score", "WFP Sat All Data",
     "AI-predicted damage probability (0-1). Higher score = more likely damaged. "
     "Thresholds: >=0.70 = Likely Damaged, 0.50-0.70 = Possibly Damaged, <0.50 = Likely Undamaged.",
     "WFP / Vantor AI zero-shot classification", "Post-event 30cm imagery"),
    ("Cloud Score", "WFP Sat All Data",
     "Cloud cover score for the building location (0-1). Higher = more cloud.",
     "WFP / Vantor AI", "Post-event 30cm imagery"),
    ("Damage Grade", "WFP Sat All Data, Satellite Comparison",
     "Classified damage category: Likely Damaged (score>=0.70), "
     "Possibly Damaged (0.50-0.70), Likely Undamaged (<0.50).",
     "Computed from WFP Damage Score during analysis", "Computed at analysis time"),
    ("Damage Flag", "WFP Sat All Data",
     "Original WFP binary damage classification: True (damaged) or False (not damaged). "
     "WFP uses score>=0.85 threshold for True.",
     "WFP / Vantor AI", "Post-event 30cm imagery"),
    ("Cloud Flag", "WFP Sat All Data",
     "Whether the building is affected by cloud cover (Yes/empty)",
     "WFP / Vantor AI", "Post-event 30cm imagery"),
    ("Building ID", "WFP Sat All Data",
     "Unique identifier for the building in the WFP dataset",
     "WFP / Vantor AI", "Post-event 30cm imagery"),
    ("Plus Code", "WFP Sat All Data",
     "Google Plus Code for the building location",
     "WFP / Vantor AI", "Post-event 30cm imagery"),
    ("WFP Likely Dmg", "Satellite Comparison, Satellite Tri-Comparison",
     "Count of WFP buildings with damage score >= 0.70 per municipality",
     "Computed from WFP data during analysis", "Computed at analysis time"),
    ("WFP Avg Score", "Satellite Comparison, Satellite Tri-Comparison",
     "Average WFP damage score across all buildings in the municipality",
     "Computed from WFP data during analysis", "Computed at analysis time"),
]

_SEVERITY_FIELDS = [
    ("Housing Score (25%)", "Severity Derivation",
     "Pillar score 1–5 based on the percentage of houses destroyed or "
     "major-damaged out of total houses reported. Thresholds: "
     "Phase 5 ≥90%, Phase 4 ≥60%, Phase 3 ≥30%, Phase 2 >0%, Phase 1 = 0%.",
     "Computed from IDA housing fields",
     "Computed at analysis time"),
    ("Displacement Score (20%)", "Severity Derivation",
     "Pillar score 1–5 based on displaced population as a fraction of "
     "assessed population. Thresholds: "
     "Phase 5 ≥80%, Phase 4 ≥50%, Phase 3 ≥20%, Phase 2 >0%, Phase 1 = 0%.",
     "Computed from IDA displacement fields",
     "Computed at analysis time"),
    ("WASH Score (20%)", "Severity Derivation",
     "Pillar score 1–5 based on the percentage of records where water "
     "is NOT safe to drink. Thresholds: "
     "Phase 5 ≥95%, Phase 4 ≥70%, Phase 3 ≥40%, Phase 2 >0%, Phase 1 = 0%.",
     "Computed from IDA WASH fields",
     "Computed at analysis time"),
    ("Food Security Score (15%)", "Severity Derivation",
     "Pillar score 1–5 based on the worst (shortest) food supply duration "
     "reported across all records in the municipality. Thresholds: "
     "Phase 5 = <1 wk & 2+ records, Phase 4 = <1 wk or 1 wk, "
     "Phase 3 = 2 wks, Phase 2 = 3 wks, Phase 1 = ≥4 wks.",
     "Computed from IDA food security fields",
     "Computed at analysis time"),
    ("Health Score (10%)", "Severity Derivation",
     "Pillar score 1–5 based on the average of (% with no health access) "
     "and (% with medicines unavailable). Thresholds: "
     "Phase 5 ≥90%, Phase 4 ≥70%, Phase 3 ≥40%, Phase 2 >0%, Phase 1 = 0%.",
     "Computed from IDA health fields",
     "Computed at analysis time"),
    ("Mortality Score (10%)", "Severity Derivation",
     "Pillar score 1–5 based on dead + missing per 1,000 assessed population. "
     "Thresholds: Phase 5 ≥10, Phase 4 ≥3, Phase 3 ≥1, Phase 2 >0, Phase 1 = 0.",
     "Computed from IDA casualty and population fields",
     "Computed at analysis time"),
    ("Weighted Composite", "Severity Derivation",
     "Weighted average of the six pillar scores: "
     "Housing×0.25 + Displacement×0.20 + WASH×0.20 + Food×0.15 "
     "+ Health×0.10 + Mortality×0.10. Rounded to two decimal places.",
     "Computed during analysis (configurable via ida_severity_policy.json)",
     "Computed at analysis time"),
    ("IDA Phase", "Severity Derivation",
     "IDA-derived severity phase (1–5) obtained by rounding the weighted "
     "composite score and clamping to the range 1–5. IDA takes precedence "
     "as field-verified ground truth in the 3-tier merge (IDA > Satellite > SDR).",
     "Computed during analysis (MIRA-aligned methodology)",
     "Computed at analysis time"),
    ("Severity Notes", "Severity Derivation",
     "Free-text notes generated during severity scoring, e.g. reasons "
     "for low confidence, missing pillar data, or single-record caveats.",
     "Computed during analysis",
     "Computed at analysis time"),
]

_DERIVED_FIELDS = [
    ("IDA Records", "Dashboard, Satellite Comparison",
     "Count of deduplicated IDA assessment records per municipality",
     "Computed from IDA data", "Computed at analysis time"),
    ("Dedup Score", "Data Quality",
     "Pairwise duplicate similarity score (0-1) from 5-signal model: "
     "GPS proximity (0.30), date (0.10), village name (0.15), "
     "numeric fields (0.25), reporter identity (0.20)",
     "Computed during analysis", "Computed at analysis time"),
    ("Category", "IDA All Data",
     "Record classification: Sinlaku (Chuuk, date>=2026-04-08), "
     "Training/Test (date in 2025), Other Event (remainder)",
     "Computed during analysis", "Computed at analysis time"),
]

# ── NEW QUESTIONNAIRE SECTION FIELDS ──────────────────────────
_SECTION_FIELDS = [
    # Q1 Means of Access
    ("Access Road (Yes/No)", "Q1 Means of Access, GIS Export",
     "Whether road access is available to the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Access Boat (Yes/No)", "Q1 Means of Access, GIS Export",
     "Whether boat access is available to the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Access Air (Yes/No)", "Q1 Means of Access, GIS Export",
     "Whether air access is available to the assessed community",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Access Foot Only (Yes/No)", "Q1 Means of Access, GIS Export",
     "Whether the community is only accessible on foot",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Access Comment", "Q1 Means of Access",
     "Free-text comment on access conditions",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q2 Communications
    ("Comm Radio (Yes/No)", "Q2 Communications, GIS Export",
     "Whether radio communication is available",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Comm Phone (Yes/No)", "Q2 Communications, GIS Export",
     "Whether phone communication is available",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Comm Internet (Yes/No)", "Q2 Communications, GIS Export",
     "Whether internet connectivity is available",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Comm Satellite (Yes/No)", "Q2 Communications, GIS Export",
     "Whether satellite communication is available",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q3 Demographics
    ("Female Child (0-5)", "Q3 Demographics, GIS Export",
     "Number of female children aged 0-5 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Female Adolescent (6-17)", "Q3 Demographics, GIS Export",
     "Number of female adolescents aged 6-17 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Female Adult (18-54)", "Q3 Demographics, GIS Export",
     "Number of female adults aged 18-54 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Female Elderly (55+)", "Q3 Demographics, GIS Export",
     "Number of female elderly aged 55 and above",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Male Child (0-5)", "Q3 Demographics, GIS Export",
     "Number of male children aged 0-5 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Male Adolescent (6-17)", "Q3 Demographics, GIS Export",
     "Number of male adolescents aged 6-17 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Male Adult (18-54)", "Q3 Demographics, GIS Export",
     "Number of male adults aged 18-54 years",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Male Elderly (55+)", "Q3 Demographics, GIS Export",
     "Number of male elderly aged 55 and above",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Pregnant / Breastfeeding", "Q3 Demographics, GIS Export",
     "Number of pregnant or breastfeeding women",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("PWD Blind / Deaf", "Q3 Demographics, GIS Export",
     "Number of persons with visual or hearing disability",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("PWD Immobile", "Q3 Demographics, GIS Export",
     "Number of persons with mobility disability",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("PWD Other", "Q3 Demographics, GIS Export",
     "Number of persons with other disabilities",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Wellbeing Concern (Yes/No)", "Q3 Demographics, GIS Export",
     "Whether wellbeing or psychosocial concerns were reported",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q3.6 Displaced disaggregation
    ("Displaced Female Child / Adolescent / Adult / Elderly",
     "Q3 Demographics, GIS Export",
     "Displaced population disaggregated by sex and age group "
     "(children 0-5, adolescents 6-17, adults 18-54, elderly 55+)",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Displaced Male Child / Adolescent / Adult / Elderly",
     "Q3 Demographics, GIS Export",
     "Displaced male population disaggregated by age group",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q3.7 Displaced settlement
    ("Displaced Settlement Type", "Q3 Demographics, GIS Export",
     "Where displaced persons are staying: relatives/friends, church, "
     "school shelter, left village, or other shelter. Counts per type.",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q4 WASH detail
    ("Water Source: Shallow Well", "Q4 WASH Detail, GIS Export",
     "Count of shallow wells as drinking water source",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Source: Deep Well", "Q4 WASH Detail, GIS Export",
     "Count of deep wells as drinking water source",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Source: River / Stream", "Q4 WASH Detail, GIS Export",
     "Count of river/stream sources",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Source: Piped", "Q4 WASH Detail, GIS Export",
     "Count of piped water connections",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Source: Tank / Cistern", "Q4 WASH Detail, GIS Export",
     "Count of water tanks / cisterns",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Source Damage (OK/Minor/Major/Destroyed)",
     "Q4 WASH Detail",
     "Damage status per water source type: shallow well, deep well, "
     "river, piped, tank, other — each classified as OK, minor, "
     "major, or destroyed",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Drink Enough / Cook Enough", "Q4 WASH Detail, GIS Export",
     "Whether sufficient water is available for drinking and cooking",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Water Treatment Method", "Q4 WASH Detail, GIS Export",
     "Water treatment practices: boiling, filtration, chlorination, "
     "none, or other",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Public Water Sources Damaged", "Q4 WASH Detail, GIS Export",
     "Total number of public water sources reported damaged",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q5 Infrastructure
    ("Schools OK / Minor / Major / Destroyed", "Q5 Infrastructure, GIS Export",
     "Damage status of school buildings",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Govt Buildings OK / Minor / Major / Destroyed",
     "Q5 Infrastructure, GIS Export",
     "Damage status of government buildings",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Health Facilities OK / Minor / Major / Destroyed",
     "Q5 Infrastructure, GIS Export",
     "Damage status of health facilities",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Power Systems OK / Minor / Major / Destroyed",
     "Q5 Infrastructure, GIS Export",
     "Damage status of power supply infrastructure",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Community Bldgs OK / Minor / Major / Destroyed",
     "Q5 Infrastructure, GIS Export",
     "Damage status of community buildings",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Churches OK / Minor / Major / Destroyed",
     "Q5 Infrastructure, GIS Export",
     "Damage status of church buildings",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q6 Shelter
    ("Shelter Schools (count / names)", "Q6 Shelter, GIS Export",
     "Number and names of schools being used as shelters",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Shelter Churches (count / names)", "Q6 Shelter, GIS Export",
     "Number and names of churches being used as shelters",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Shelter Other (count / names)", "Q6 Shelter, GIS Export",
     "Number and names of other buildings used as shelters",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q8 Education
    ("School Access (Yes / Limited / No)", "Q8 Education, GIS Export",
     "Whether children can access school after the disaster",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Safe to Resume Classes (Yes/No)", "Q8 Education, GIS Export",
     "Whether it is considered safe for classes to resume",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q10 Environment
    ("Aquaculture Damage (Yes/No)", "Q10 Environment, GIS Export",
     "Whether aquaculture or fisheries facilities were damaged",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("Forest Degradation (Yes/No)", "Q10 Environment, GIS Export",
     "Whether forest or vegetation degradation was reported",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    # Q11 Security
    ("Security Concern Level", "Q11 Security, GIS Export",
     "Level of safety/security concern: Secure, Minor Concern, "
     "Major Concern, or Not Secure",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
    ("PWD Access (Yes/No)", "Q11 Security, GIS Export",
     "Whether persons with disabilities have adequate access",
     "IOM KoBo Toolbox IDA form (self-reported)", _IDA_COLLECTION_RANGE),
]


def write(wb, sinlaku=None):
    """Write the Field Definitions data dictionary sheet."""
    global _IDA_COLLECTION_RANGE
    # Compute actual collection date range from records
    if sinlaku:
        _dates = sorted(r.get("date", "")[:10] for r in sinlaku if r.get("date"))
        if _dates:
            _IDA_COLLECTION_RANGE = f"{_dates[0]} to {_dates[-1]}"

    ws = wb.create_sheet("Field Definitions")
    ws.sheet_properties.tabColor = "A5A5A5"

    ws.cell(1, 1, "Field Definitions & Data Dictionary").font = TITLE_FONT
    ws.cell(2, 1, "All fields used in this workbook with sources "
            "and collection periods").font = D_FONT

    # Data sources summary
    ri = 4
    ws.cell(ri, 1, "DATA SOURCES").font = SUB_FONT
    ri += 1
    sources = [
        ("IOM KoBo Toolbox IDA",
         "Initial Damage Assessment form — self-reported by field assessors",
         _IDA_COLLECTION_RANGE,
         "Semi-structured field surveys via mobile devices"),
        ("COD-AB FSM Admin Level 2",
         "Common Operational Dataset — Administrative Boundaries, "
         "Federated States of Micronesia (40 Chuuk municipalities)",
         "Static reference (updated periodically by OCHA)",
         "Official boundary polygons, P-codes, region/sub-group classification"),
        ("SDR Severity Assessment",
         "Secondary Data Review severity phases (JIAF 1-5) by municipality",
         "2026-04-22",
         "Expert assessment based on multi-source secondary data"),
        ("Copernicus EMS",
         "Emergency Management Service — post-event satellite damage grading "
         "for builtup structures in Chuuk State",
         "Post-event satellite imagery (exact acquisition dates vary by tile)",
         "Photo-interpretation of high-resolution optical satellite imagery"),
        ("WFP / Vantor AI",
         "30cm resolution zero-shot AI damage classification for "
         "building-level damage in Chuuk State",
         "Post-event 30cm imagery (April 2026)",
         "AI-based damage scoring (0-1) with zero-shot classification"),
    ]
    src_hdrs = ["Source", "Description", "Collection / Acquisition Period",
                "Method"]
    for ci, h in enumerate(src_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for src in sources:
        ri += 1
        for ci, v in enumerate(src, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # IDA fields
    ri += 2
    ws.cell(ri, 1, "IDA FIELDS").font = SUB_FONT
    ri += 1
    field_hdrs = ["Field Name", "Appears In", "Definition",
                  "Source", "Collection Period"]
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _IDA_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # Satellite fields
    ri += 2
    ws.cell(ri, 1, "COPERNICUS SATELLITE IMAGERY FIELDS").font = SUB_FONT
    ri += 1
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _SAT_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # WFP satellite fields
    ri += 2
    ws.cell(ri, 1, "WFP / VANTOR AI SATELLITE FIELDS").font = SUB_FONT
    ri += 1
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _WFP_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # Derived / computed fields
    ri += 2
    ws.cell(ri, 1, "SEVERITY / ANALYSIS FIELDS").font = SUB_FONT
    ws.cell(ri + 1, 1,
            "These fields are NOT part of the original IDA form. They are "
            "computed during analysis using the methodology described in "
            "the Severity Derivation and Metadata sheets.").font = D_FONT
    ws.merge_cells(start_row=ri + 1, start_column=1,
                   end_row=ri + 1, end_column=5)
    ws.cell(ri + 1, 1).alignment = Alignment(wrap_text=True)
    ri += 2
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _SEVERITY_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # Other derived / computed fields
    ri += 2
    ws.cell(ri, 1, "OTHER DERIVED / COMPUTED FIELDS").font = SUB_FONT
    ri += 1
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _DERIVED_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # Questionnaire section fields (Q1-Q11)
    ri += 2
    ws.cell(ri, 1, "QUESTIONNAIRE SECTION FIELDS (Q1-Q11)").font = SUB_FONT
    ws.cell(ri + 1, 1,
            "These fields correspond to individual sections of the IDA "
            "questionnaire. They appear in the per-section analysis sheets "
            "(Q1 Means of Access through Q11 Security) and as aggregated "
            "columns in the GIS Export.").font = D_FONT
    ws.merge_cells(start_row=ri + 1, start_column=1,
                   end_row=ri + 1, end_column=5)
    ws.cell(ri + 1, 1).alignment = Alignment(wrap_text=True)
    ri += 2
    for ci, h in enumerate(field_hdrs, 1):
        ws.cell(ri, ci, h).font = HDR_FONT
        ws.cell(ri, ci).fill = HDR_FILL
    for fld in _SECTION_FIELDS:
        ri += 1
        for ci, v in enumerate(fld, 1):
            c = ws.cell(ri, ci, v)
            c.font = D_FONT
            c.border = THIN
            c.alignment = Alignment(wrap_text=True)

    # Column widths
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 55
    ws.column_dimensions["D"].width = 40
    ws.column_dimensions["E"].width = 35
