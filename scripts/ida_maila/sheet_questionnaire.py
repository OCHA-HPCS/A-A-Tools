"""Sheet: Questionnaire Comparison — maps data collection questions to analysis outputs.

Shows which questionnaire questions feed into which analysis sheets,
coverage gaps (questions collected but not analysed), and analysis
questions (derived indicators not directly from questionnaire).
"""

from openpyxl.styles import PatternFill

from .core import (
    TITLE_FONT, SUB_FONT, D_FONT, D_BOLD, HDR_FONT, HDR_FILL,
    GRN_FILL, YEL_FILL, RED_FILL,
    WRAP, add_logo, add_table, auto_w, hdr_row,
    _HEADER_PATTERNS,
)

# ── Questionnaire sections and their variable keys ──
# Grouped to reflect the IDA form structure

QUESTIONNAIRE_SECTIONS = {
    "1. Identification & Location": [
        ("affected", "Affected by Disaster", "Filter"),
        ("assess_type", "Type of Assessment", "Dashboard, All Data"),
        ("province", "Province", "Dashboard, Demographics, All Data"),
        ("constituency", "Constituency", "Dashboard, Demographics, All Data"),
        ("ward", "Ward", "Dashboard, Demographics, All Data"),
        ("village", "Village Name", "Dashboard, Demographics, All Data"),
        ("lat_comm", "GPS Community (Latitude)", "GIS Export"),
        ("lon_comm", "GPS Community (Longitude)", "GIS Export"),
        ("lat_hh", "GPS Household (Latitude)", "GIS Export"),
        ("lon_hh", "GPS Household (Longitude)", "GIS Export"),
    ],
    "2. Assessor Information": [
        ("assessor", "Assessor Name", "Data Quality"),
        ("org", "Organisation", "Data Quality"),
        ("phone", "Phone Contact", "Data Quality"),
        ("assess_date", "Assessment Date", "Dashboard, Data Quality"),
    ],
    "3. Respondent Information": [
        ("focal_name", "Community Focal Point", "All Data"),
        ("focal_phone", "Focal Point Phone", "All Data"),
        ("interviewee", "Interviewee Name", "All Data"),
        ("interviewee_role", "Interviewee Role", "Data Quality"),
        ("interviewee_age", "Interviewee Age Group", "Data Quality"),
        ("interviewee_gender", "Interviewee Gender", "Data Quality"),
    ],
    "4. Population & Demographics": [
        ("total_pop", "Total Population", "Demographics, Dashboard"),
        ("total_hh", "Total Households", "Demographics, Dashboard"),
        ("total_houses", "Total Dwelling Houses", "Shelter"),
        ("pop_m_0_5", "Male 0-5 years", "Demographics"),
        ("pop_f_0_5", "Female 0-5 years", "Demographics"),
        ("pop_m_5_10", "Male 5-10 years", "Demographics"),
        ("pop_f_5_10", "Female 5-10 years", "Demographics"),
        ("pop_m_10_20", "Male 10-20 years", "Demographics"),
        ("pop_f_10_20", "Female 10-20 years", "Demographics"),
        ("pop_m_20_40", "Male 20-40 years", "Demographics"),
        ("pop_f_20_40", "Female 20-40 years", "Demographics"),
        ("pop_m_40_60", "Male 40-60 years", "Demographics"),
        ("pop_f_40_60", "Female 40-60 years", "Demographics"),
        ("pop_m_60p", "Male 60+ years", "Demographics"),
        ("pop_f_60p", "Female 60+ years", "Demographics"),
    ],
    "5. Casualties": [
        ("injured_f", "Females Injured", "Demographics, Dashboard"),
        ("injured_m", "Males Injured", "Demographics, Dashboard"),
        ("missing_f", "Females Missing", "Demographics, Dashboard"),
        ("missing_m", "Males Missing", "Demographics, Dashboard"),
        ("dead_f", "Females Deceased", "Demographics, Dashboard"),
        ("dead_m", "Males Deceased", "Demographics, Dashboard"),
    ],
    "6. Housing Damage": [
        ("h_minor_n", "Minor Damage - Houses", "Shelter, Severity"),
        ("h_minor_ppl", "Minor Damage - People", "Shelter"),
        ("h_moderate_n", "Moderate Damage - Houses", "Shelter, Severity"),
        ("h_moderate_ppl", "Moderate Damage - People", "Shelter"),
        ("h_signif_n", "Significant Damage - Houses", "Shelter, Severity"),
        ("h_signif_ppl", "Significant Damage - People", "Shelter"),
        ("h_destroyed_n", "Destroyed - Houses", "Shelter, Severity"),
        ("h_destroyed_ppl", "Destroyed - People", "Shelter"),
        ("kitchen_partial", "Kitchens Partially Damaged", "Shelter"),
        ("kitchen_destroyed", "Kitchens Completely Destroyed", "Shelter"),
    ],
    "7. Evacuation": [
        ("evac_centre_exists", "Evacuation Centre Exists", "Shelter"),
        ("evac_ppl_yn", "People in Evacuation Centre", "Shelter"),
        ("evac_f_lt1", "Evacuees Female <1yr", "Shelter"),
        ("evac_m_lt1", "Evacuees Male <1yr", "Shelter"),
        ("evac_f_1_5", "Evacuees Female 1-5", "Shelter"),
        ("evac_m_1_5", "Evacuees Male 1-5", "Shelter"),
        ("evac_f_6_14", "Evacuees Female 6-14", "Shelter"),
        ("evac_m_6_14", "Evacuees Male 6-14", "Shelter"),
        ("evac_f_15_24", "Evacuees Female 15-24", "Shelter"),
        ("evac_m_15_24", "Evacuees Male 15-24", "Shelter"),
        ("evac_f_25_59", "Evacuees Female 25-59", "Shelter"),
        ("evac_m_25_59", "Evacuees Male 25-59", "Shelter"),
        ("evac_f_60p", "Evacuees Female 60+", "Shelter"),
        ("evac_m_60p", "Evacuees Male 60+", "Shelter"),
        ("evac_type", "Type of Evacuation Centre", "Shelter"),
        ("evac_women_space", "Separate Space for Women", "Protection"),
        ("evac_children_space", "Safe Space for Children", "Protection"),
        ("evac_walk_time", "Walk Time to Evacuation Centre", "Shelter"),
        ("living_elsewhere", "People Living Elsewhere", "Shelter"),
    ],
    "8. HH Demographics (Household Level)": [
        ("hh_f_lt1", "HH Female <1yr", "Demographics"),
        ("hh_f_1_5", "HH Female 1-5", "Demographics"),
        ("hh_f_6_14", "HH Female 6-14", "Demographics"),
        ("hh_f_15_24", "HH Female 15-24", "Demographics"),
        ("hh_f_25_59", "HH Female 25-59", "Demographics"),
        ("hh_f_60p", "HH Female 60+", "Demographics"),
        ("hh_m_lt1", "HH Male <1yr", "Demographics"),
        ("hh_m_1_5", "HH Male 1-5", "Demographics"),
        ("hh_m_6_14", "HH Male 6-14", "Demographics"),
        ("hh_m_15_24", "HH Male 15-24", "Demographics"),
        ("hh_m_25_59", "HH Male 25-59", "Demographics"),
        ("hh_m_60p", "HH Male 60+", "Demographics"),
        ("hh_kitchen_damaged", "HH Cooking Material Damaged", "Shelter"),
        ("hh_house_damaged", "HH Main House Damaged", "Shelter"),
    ],
    "9. Vulnerability": [
        ("disability", "Persons with Disabilities", "Protection"),
        ("disability_seeing", "Difficulty Seeing", "Protection"),
        ("disability_hearing", "Difficulty Hearing", "Protection"),
        ("disability_walking", "Difficulty Walking", "Protection"),
        ("disability_remembering", "Difficulty Remembering", "Protection"),
        ("disability_selfcare", "Difficulty Self-Care", "Protection"),
        ("disability_communicating", "Difficulty Communicating", "Protection"),
        ("pregnant", "Pregnant Women", "Health, Protection"),
        ("breastfeeding", "Breastfeeding Mothers", "Health, Protection"),
    ],
    "10. Food Security (HH)": [
        ("hh_food_garden_impact", "Food Garden Impact", "Food Security"),
        ("hh_food_source", "Main Food Source After", "Food Security"),
        ("hh_meals_day", "Meals Per Day", "Food Security"),
        ("hh_income_source", "Income Source Before", "Food Security"),
        ("hh_income_affected", "Income Affected After", "Food Security"),
        ("hh_market_operating", "Markets/Shops Operating", "Food Security"),
    ],
    "11. Health (HH)": [
        ("hh_family_ill", "Family Members Ill", "Health"),
        ("hh_family_injured", "Family Members Injured", "Health"),
        ("hh_treatment_where", "Where to Get Treated", "Health"),
        ("hh_health_time", "Time to Health Facility", "Health, Severity"),
    ],
    "12. WASH (HH)": [
        ("hh_water_damaged", "Water Sources Damaged", "WASH, Severity"),
        ("hh_clean_water", "Enough Clean Water", "WASH"),
        ("hh_water_source", "Main Water Source After", "WASH"),
        ("hh_water_walk", "Walk to Water Source", "WASH"),
        ("hh_toilet_type", "Usual Toilet Type", "WASH"),
        ("hh_toilet_access", "Can Access Toilet", "WASH"),
        ("hh_toilet_walk", "Walk to Toilet", "WASH"),
    ],
    "13. Education (HH)": [
        ("hh_school_attend", "Children Able to Attend School", "Education"),
        ("hh_school_reason", "Reason Not Attending", "Education"),
    ],
    "14. Protection (HH)": [
        ("hh_feel_safe", "Feel Safe in Village", "Protection"),
        ("hh_fear_reasons", "Reasons for Fear", "Protection"),
    ],
    "15. Relief Received (HH)": [
        ("hh_relief_food", "Relief: Food", "Relief"),
        ("hh_relief_nfi", "Relief: Non-Food Items", "Relief"),
        ("hh_relief_water", "Relief: Water", "Relief"),
        ("hh_relief_cash", "Relief: Cash", "Relief"),
        ("hh_relief_none", "No Relief Received", "Relief"),
        ("hh_provider_govt", "Provider: Government", "Relief"),
        ("hh_provider_ngo", "Provider: NGO", "Relief"),
        ("hh_provider_rc", "Provider: Red Cross", "Relief"),
        ("hh_provider_un", "Provider: UN", "Relief"),
        ("hh_provider_wantok", "Provider: Wantoks", "Relief"),
        ("hh_provider_none", "Provider: No One", "Relief"),
    ],
    "16. Education (Community)": [
        ("school_functioning", "Schools Functioning", "Education, Severity"),
        ("school_reason", "Reason Not Functioning", "Education"),
        ("school_reason_materials", "Reason: Materials", "Education"),
        ("school_reason_water", "Reason: No Water", "Education"),
        ("school_reason_homes", "Reason: Children Unable", "Education"),
        ("school_reason_building", "Reason: Building Damaged", "Education"),
        ("school_reason_road", "Reason: Road Access", "Education"),
        ("school_reason_other", "Reason: Other", "Education"),
        ("school_children_affected", "School Children Affected", "Education"),
    ],
    "17. Health (Community)": [
        ("health_functioning", "Health Facilities Functioning", "Health, Severity"),
        ("health_reason", "Reason Not Functioning", "Health"),
        ("health_reason_building", "Reason: Building Damaged", "Health"),
        ("health_reason_equip", "Reason: Equipment Damaged", "Health"),
        ("health_reason_water", "Reason: No Water", "Health"),
        ("health_reason_elec", "Reason: No Electricity", "Health"),
        ("health_reason_med", "Reason: No Medicine", "Health"),
        ("health_reason_road", "Reason: Road Access", "Health"),
        ("health_reason_other", "Reason: Other", "Health"),
    ],
    "18. Infrastructure": [
        ("road_condition", "Road Condition", "Infrastructure, Severity"),
        ("church_condition", "Church Condition", "Infrastructure"),
        ("wharf_condition", "Wharf Condition", "Infrastructure"),
        ("water_infra_condition", "Water Infrastructure", "Infrastructure, Severity"),
        ("bridge_condition", "Bridge Condition", "Infrastructure, Severity"),
    ],
    "19. Food & Livelihoods (Community)": [
        ("food_garden_damage", "Food Garden Damage", "Food Security, Severity"),
        ("livestock_affected", "Livestock Affected", "Food Security"),
        ("livestock_piggery", "Livestock: Piggery", "Food Security"),
        ("livestock_poultry", "Livestock: Poultry", "Food Security"),
        ("livestock_cattle", "Livestock: Cattle", "Food Security"),
        ("livestock_goat", "Livestock: Goat", "Food Security"),
        ("cash_crops_affected", "Cash Crops Affected", "Food Security"),
        ("cash_coconut", "Cash Crop: Coconut", "Food Security"),
        ("cash_cocoa", "Cash Crop: Cocoa", "Food Security"),
        ("cash_kava", "Cash Crop: Kava", "Food Security"),
        ("cash_vanilla", "Cash Crop: Vanilla", "Food Security"),
        ("cash_noni", "Cash Crop: Noni", "Food Security"),
        ("cash_ginger", "Cash Crop: Ginger", "Food Security"),
        ("fisheries_affected", "Fisheries Affected", "Food Security"),
        ("fisheries_seaweed", "Fisheries: Seaweed", "Food Security"),
        ("fisheries_tilapia", "Fisheries: Tilapia", "Food Security"),
        ("crop_livestock_obs", "Crop & Livestock Observations", "Food Security"),
    ],
    "20. Services Access (Community)": [
        ("svc_health", "Access to Health Care", "Severity"),
        ("svc_education", "Access to Education", "Severity"),
        ("svc_water", "Clean Water Availability", "Severity"),
        ("svc_food", "Food Availability", "Severity"),
        ("svc_market", "Access to Markets", "Severity"),
        ("svc_cooking", "Cooking Utensils", "Severity"),
        ("svc_transport", "Transportation", "Severity"),
        ("svc_fuel", "Fuel Availability", "Severity"),
        ("svc_comms", "Information & Communication", "Severity"),
        ("svc_sanitation", "Sanitation Facilities", "Severity"),
    ],
    "21. Narrative": [
        ("security_obs", "Security Situation", "Protection"),
        ("impact_comments", "Impact Comments", "All Data"),
    ],
    "22. Metadata": [
        ("uuid", "Submission UUID", "Data Quality, Dedup"),
        ("submission_time", "Submission Time", "Data Quality"),
    ],
}

# Analysis sheets and what they produce (derived indicators)
DERIVED_INDICATORS = [
    ("Severity Phase", "Weighted 6-pillar composite score → Phase 1–5", "Severity, Cross-Tab"),
    ("Confidence Rating", "Record count + population threshold → High/Indicative/Low", "Severity, Data Quality"),
    ("Deduplication Score", "GPS + name + date similarity → duplicate flag", "Data Quality"),
    ("Quality Flags", "Outlier detection, missing fields, GPS bounds", "Data Quality"),
    ("Ward P-Code", "COD-AB lookup from ward name", "GIS Export, Cross-Tab"),
    ("Constituency P-Code", "COD-AB lookup from constituency name", "GIS Export, Cross-Tab"),
    ("Province P-Code", "COD-AB lookup from province name", "GIS Export"),
    ("Population Aggregation", "Sum by ward (community figures, HH sum where no community)", "Dashboard, Cross-Tab"),
    ("Housing Damage Rate", "% houses significantly damaged or destroyed", "Severity, Shelter"),
    ("Service Disruption %", "% services rated Severe/Moderate", "Severity"),
]


def _coverage_stats(recs):
    """Compute fill rates for each variable in _HEADER_PATTERNS."""
    n = len(recs) if recs else 1
    stats = {}
    for key in _HEADER_PATTERNS:
        filled = sum(1 for r in recs if r.get(key) not in (None, "", "N/A", 0, "0"))
        stats[key] = filled / n
    return stats


def write(wb, recs):
    """Write the Questionnaire Comparison sheet."""
    ws = wb.create_sheet("Questionnaire Comparison")
    ws.sheet_properties.tabColor = "4472C4"

    logo_rows = add_logo(ws, row=1, col=1)
    r = logo_rows + 2 if logo_rows else 1
    ws.cell(r, 1, "Questionnaire vs Analysis Comparison").font = TITLE_FONT
    r += 1
    ws.cell(r, 1,
            "Maps each data collection question to its analysis output sheets "
            "and shows data coverage rates.").font = D_FONT
    r += 2

    # Coverage stats
    fill_rates = _coverage_stats(recs)

    # Colour fills for coverage
    HIGH_FILL = GRN_FILL   # ≥ 70%
    MED_FILL = YEL_FILL    # 30–70%
    LOW_FILL = RED_FILL    # < 30%

    # ── SECTION 1: Questionnaire → Analysis Mapping ──
    ws.cell(r, 1, "QUESTIONNAIRE MAPPING").font = SUB_FONT
    r += 1

    # Headers
    hdrs = ["Section", "Variable Key", "Question Description",
            "Analysis Sheet(s)", "Coverage %", "Status"]
    for ci, h in enumerate(hdrs, 1):
        ws.cell(r, ci, h).font = HDR_FONT
        ws.cell(r, ci).fill = HDR_FILL
    tbl_start = r
    r += 1

    total_q = 0
    analysed_q = 0

    for section, questions in QUESTIONNAIRE_SECTIONS.items():
        for var_key, desc, sheets in questions:
            total_q += 1
            if sheets and sheets != "Filter":
                analysed_q += 1

            ws.cell(r, 1, section).font = D_FONT
            ws.cell(r, 2, var_key).font = D_FONT
            ws.cell(r, 3, desc).font = D_FONT
            ws.cell(r, 3).alignment = WRAP
            ws.cell(r, 4, sheets).font = D_FONT
            ws.cell(r, 4).alignment = WRAP

            # Coverage
            rate = fill_rates.get(var_key, 0)
            ws.cell(r, 5, f"{rate:.0%}").font = D_FONT
            if rate >= 0.70:
                ws.cell(r, 5).fill = HIGH_FILL
            elif rate >= 0.30:
                ws.cell(r, 5).fill = MED_FILL
            else:
                ws.cell(r, 5).fill = LOW_FILL

            # Status
            if sheets == "Filter":
                status = "Filter Only"
            elif rate >= 0.70:
                status = "Well Covered"
            elif rate >= 0.30:
                status = "Partial"
            elif rate > 0:
                status = "Low Coverage"
            else:
                status = "No Data"
            ws.cell(r, 6, status).font = D_FONT
            r += 1

    # Table formatting
    tbl_end = r - 1
    tbl_ref = f"A{tbl_start}:F{tbl_end}"
    add_table(ws, tbl_ref, "QuestMapping", style="TableStyleMedium2")
    r += 2

    # ── SECTION 2: Derived Indicators ──
    ws.cell(r, 1, "DERIVED INDICATORS (not directly from questionnaire)").font = SUB_FONT
    r += 1

    der_hdrs = ["Indicator", "Derivation Method", "Output Sheet(s)"]
    for ci, h in enumerate(der_hdrs, 1):
        ws.cell(r, ci, h).font = HDR_FONT
        ws.cell(r, ci).fill = HDR_FILL
    der_start = r
    r += 1

    for name, method, sheets in DERIVED_INDICATORS:
        ws.cell(r, 1, name).font = D_FONT
        ws.cell(r, 2, method).font = D_FONT
        ws.cell(r, 2).alignment = WRAP
        ws.cell(r, 3, sheets).font = D_FONT
        r += 1

    der_end = r - 1
    add_table(ws, f"A{der_start}:C{der_end}", "DerivedIndicators",
              style="TableStyleMedium9")
    r += 2

    # ── SECTION 3: Summary Statistics ──
    ws.cell(r, 1, "COVERAGE SUMMARY").font = SUB_FONT
    r += 1

    summary = [
        ("Total questionnaire variables", str(total_q)),
        ("Variables used in analysis", str(analysed_q)),
        ("Coverage rate (used/total)", f"{analysed_q/total_q:.0%}"),
        ("Derived indicators", str(len(DERIVED_INDICATORS))),
        ("Total analysis outputs", str(analysed_q + len(DERIVED_INDICATORS))),
        ("Variables with ≥70% fill", str(sum(1 for v in fill_rates.values() if v >= 0.70))),
        ("Variables with <30% fill", str(sum(1 for v in fill_rates.values() if v < 0.30))),
    ]
    for label, val in summary:
        ws.cell(r, 1, label).font = D_BOLD
        ws.cell(r, 2, val).font = D_FONT
        r += 1

    # Column widths
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 36
    ws.column_dimensions["D"].width = 32
    ws.column_dimensions["E"].width = 14
    ws.column_dimensions["F"].width = 16
