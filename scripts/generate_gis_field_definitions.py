"""Generate GIS Field Definitions reference document (DOCX).

Creates a Word document listing every field in the IDA GIS Export,
organised by thematic section with field name, type, unit, and description.

Output: docs/IDA_GIS_Field_Definitions.docx
"""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = (ROOT / "data" / "events" / "sinlaku-fsm" / "needs-assessment"
            / "IDA_GIS_Field_Definitions.docx")

# ── Field definitions: (field_name, type, unit, description) ──

SECTIONS = [
    ("Administrative Hierarchy", [
        ("adm0_pcode", "Text", "", "ISO country code (FSM)"),
        ("adm0_name", "Text", "", "Country name (Federated States of Micronesia)"),
        ("adm1_pcode", "Text", "", "ADM1 (State) P-code from COD-AB (e.g. FM2 = Chuuk)"),
        ("adm1_name", "Text", "", "State name (Chuuk, Yap, Pohnpei, Kosrae)"),
        ("adm2_pcode", "Text", "", "ADM2 (Municipality) P-code from COD-AB (e.g. FM201 = Weno)"),
        ("adm2_name", "Text", "", "Municipality name as per COD-AB"),
        ("region", "Text", "", "Geographic region within state (Lagoon, Mortlocks, Northern, Northwest)"),
        ("sub_group", "Text", "", "Sub-group classification within region"),
        ("main_outer", "Text", "", "Main island vs Outer island classification"),
    ]),
    ("Population & Coverage", [
        ("population_census", "Integer", "persons", "Population from 2010 census"),
        ("population_2024_est", "Integer", "persons", "Estimated 2024 population projection"),
        ("records", "Integer", "count", "Number of IDA assessment records for this municipality"),
        ("population_assessed", "Integer", "persons", "Total population covered by IDA assessments"),
        ("households", "Integer", "count", "Total households covered by IDA assessments"),
    ]),
    ("Casualties & Mortality", [
        ("dead", "Integer", "persons", "Total reported deaths"),
        ("injured", "Integer", "persons", "Total reported injuries"),
        ("missing", "Integer", "persons", "Total reported missing persons"),
    ]),
    ("Housing Damage", [
        ("houses_ok", "Integer", "houses", "Houses with no damage"),
        ("houses_minor_damage", "Integer", "houses", "Houses with minor damage (habitable with repair)"),
        ("houses_major_damage", "Integer", "houses", "Houses with major damage (uninhabitable without repair)"),
        ("houses_destroyed", "Integer", "houses", "Houses completely destroyed"),
        ("houses_total", "Integer", "houses", "Total houses assessed (ok + minor + major + destroyed)"),
        ("pct_houses_damaged", "Float", "%", "Percentage of assessed houses with major damage or destroyed"),
    ]),
    ("Displacement", [
        ("displaced_pop", "Integer", "persons", "Total displaced population"),
        ("pct_displaced", "Float", "%", "Displaced as percentage of assessed population"),
    ]),
    ("WASH (Water, Sanitation & Hygiene)", [
        ("water_unsafe_records", "Integer", "count", "Records reporting unsafe water"),
        ("pct_water_unsafe", "Float", "%", "Percentage of records reporting unsafe water"),
    ]),
    ("Health Access", [
        ("health_no_access_records", "Integer", "count", "Records reporting no access to health services"),
        ("medicines_unavailable_records", "Integer", "count", "Records reporting medicines unavailable"),
    ]),
    ("Food Security", [
        ("food_worst_duration", "Text", "", "Worst reported food shortage duration category"),
    ]),
    ("Severity & IDA Classification", [
        ("severity_phase_ida", "Integer", "1-5", "Derived IDA severity phase (1=Minimal, 2=Stress, 3=Severe, 4=Extreme, 5=Catastrophic)"),
        ("ida_confidence", "Text", "", "Confidence level of severity classification (Low/Medium/High)"),
        ("pillar_housing", "Float", "score", "Housing pillar score (0-5 scale)"),
        ("pillar_displacement", "Float", "score", "Displacement pillar score (0-5 scale)"),
        ("pillar_wash", "Float", "score", "WASH pillar score (0-5 scale)"),
        ("pillar_food_security", "Float", "score", "Food Security pillar score (0-5 scale)"),
        ("pillar_health", "Float", "score", "Health pillar score (0-5 scale)"),
        ("pillar_mortality", "Float", "score", "Mortality pillar score (0-5 scale)"),
        ("ida_weighted_score", "Float", "score", "Weighted composite severity score across all pillars"),
    ]),
    ("Centroids & Geolocation", [
        ("centroid_lat", "Float", "degrees", "Validated latitude (WGS84). Bad GPS corrected using ADM2 polygon centroid. Safe for mapping."),
        ("centroid_lon", "Float", "degrees", "Validated longitude (WGS84). Bad GPS corrected using ADM2 polygon centroid. Safe for mapping."),
        ("centroid_lat_original", "Float", "degrees", "Original latitude from IDA GPS average (may contain errors, e.g. Pennsylvania coordinates)"),
        ("centroid_lon_original", "Float", "degrees", "Original longitude from IDA GPS average (may contain errors)"),
        ("centroid_source", "Text", "", "Source of validated centroid: 'gps' = valid IDA GPS, 'adm2_polygon' = from COD shapefile centroid, 'adm1_polygon' = state-level fallback, suffix '_corrected' = original GPS was outside FSM bounding box"),
    ]),
    ("Copernicus Satellite Damage Assessment", [
        ("cop_sat_total", "Integer", "structures", "Total structures assessed by Copernicus EMS"),
        ("cop_sat_destroyed", "Integer", "structures", "Structures classified as destroyed (Copernicus)"),
        ("cop_sat_damaged", "Integer", "structures", "Structures classified as damaged (Copernicus)"),
        ("cop_sat_possibly_damaged", "Integer", "structures", "Structures classified as possibly damaged (Copernicus)"),
    ]),
    ("WFP/Vantor Satellite Damage Assessment", [
        ("wfp_sat_total", "Integer", "structures", "Total structures assessed by WFP/Vantor satellite analysis"),
        ("wfp_sat_likely_damaged", "Integer", "structures", "Structures likely damaged (WFP score ≥ 0.70)"),
        ("wfp_sat_possibly_damaged", "Integer", "structures", "Structures possibly damaged (WFP score 0.30-0.69)"),
        ("wfp_sat_undamaged", "Integer", "structures", "Structures likely undamaged (WFP score < 0.30)"),
        ("wfp_sat_avg_score", "Float", "0-1", "Average WFP damage probability score for municipality"),
    ]),
    ("Q1: Access", [
        ("access_road_pct", "Float", "%", "Percentage of records reporting road access available"),
        ("access_boat_pct", "Float", "%", "Percentage of records reporting boat access available"),
        ("access_air_pct", "Float", "%", "Percentage of records reporting air access available"),
        ("access_foot_only_pct", "Float", "%", "Percentage of records reporting foot-only access"),
    ]),
    ("Q2: Communications", [
        ("comm_radio_pct", "Float", "%", "Percentage of records reporting radio communications available"),
        ("comm_phone_pct", "Float", "%", "Percentage of records reporting phone communications available"),
        ("comm_internet_pct", "Float", "%", "Percentage of records reporting internet available"),
        ("comm_satellite_pct", "Float", "%", "Percentage of records reporting satellite communications available"),
    ]),
    ("Q3: Demographics Detail", [
        ("female_child_0_5", "Integer", "persons", "Female children aged 0-5"),
        ("female_adolescent_6_17", "Integer", "persons", "Female adolescents aged 6-17"),
        ("female_adult_18_54", "Integer", "persons", "Female adults aged 18-54"),
        ("female_elderly_55plus", "Integer", "persons", "Female elderly aged 55+"),
        ("male_child_0_5", "Integer", "persons", "Male children aged 0-5"),
        ("male_adolescent_6_17", "Integer", "persons", "Male adolescents aged 6-17"),
        ("male_adult_18_54", "Integer", "persons", "Male adults aged 18-54"),
        ("male_elderly_55plus", "Integer", "persons", "Male elderly aged 55+"),
        ("pregnant_breastfeeding", "Integer", "persons", "Pregnant or breastfeeding women"),
        ("pwd_blind_deaf", "Integer", "persons", "Persons with disability — blind or deaf"),
        ("pwd_immobile", "Integer", "persons", "Persons with disability — immobile"),
        ("pwd_other", "Integer", "persons", "Persons with disability — other"),
        ("pwd_total", "Integer", "persons", "Total persons with disabilities"),
        ("wellbeing_concern_yes_pct", "Float", "%", "Percentage of records reporting wellbeing concerns"),
    ]),
    ("Q3.6: Displaced Disaggregation", [
        ("disp_female_child", "Integer", "persons", "Displaced female children"),
        ("disp_female_adolescent", "Integer", "persons", "Displaced female adolescents"),
        ("disp_female_adult", "Integer", "persons", "Displaced female adults"),
        ("disp_female_elderly", "Integer", "persons", "Displaced female elderly"),
        ("disp_male_child", "Integer", "persons", "Displaced male children"),
        ("disp_male_adolescent", "Integer", "persons", "Displaced male adolescents"),
        ("disp_male_adult", "Integer", "persons", "Displaced male adults"),
        ("disp_male_elderly", "Integer", "persons", "Displaced male elderly"),
    ]),
    ("Q3.7: Displaced Settlement Type", [
        ("disp_relatives_friends", "Integer", "persons", "Displaced staying with relatives/friends"),
        ("disp_church", "Integer", "persons", "Displaced staying at church facilities"),
        ("disp_shelter_school", "Integer", "persons", "Displaced in schools used as shelters"),
        ("disp_left_village", "Integer", "persons", "Displaced who left the village entirely"),
        ("disp_other_shelter", "Integer", "persons", "Displaced in other shelter arrangements"),
    ]),
    ("Q4: WASH Detail", [
        ("water_src_shallow_well", "Integer", "sources", "Number of shallow well water sources"),
        ("water_src_deep_well", "Integer", "sources", "Number of deep well water sources"),
        ("water_src_river", "Integer", "sources", "Number of river water sources"),
        ("water_src_piped", "Integer", "sources", "Number of piped water sources"),
        ("water_src_tank", "Integer", "sources", "Number of tank/rainwater sources"),
        ("water_sources_total_damaged", "Integer", "sources", "Total water sources damaged (minor + major + destroyed across all types)"),
        ("water_drink_enough_pct", "Float", "%", "Percentage of records reporting enough drinking water"),
        ("water_cook_enough_pct", "Float", "%", "Percentage of records reporting enough water for cooking"),
        ("water_treatment_boiling_pct", "Float", "%", "Percentage of records reporting boiling as water treatment"),
        ("water_treatment_none_pct", "Float", "%", "Percentage of records reporting no water treatment"),
        ("public_water_sources_damaged", "Integer", "sources", "Public water sources damaged"),
    ]),
    ("Q5: Infrastructure Damage", [
        ("infra_schools_damaged", "Integer", "facilities", "School facilities damaged (minor + major + destroyed)"),
        ("infra_govt_damaged", "Integer", "facilities", "Government buildings damaged"),
        ("infra_health_damaged", "Integer", "facilities", "Health facilities damaged"),
        ("infra_power_damaged", "Integer", "facilities", "Power infrastructure damaged"),
        ("infra_community_damaged", "Integer", "facilities", "Community buildings damaged"),
        ("infra_church_damaged", "Integer", "facilities", "Church buildings damaged"),
        ("infra_total_damaged", "Integer", "facilities", "Total infrastructure facilities damaged"),
    ]),
    ("Q6: Shelter", [
        ("shelter_schools_count", "Integer", "facilities", "Number of schools used as emergency shelters"),
        ("shelter_churches_count", "Integer", "facilities", "Number of churches used as emergency shelters"),
        ("shelter_other_count", "Integer", "facilities", "Number of other buildings used as shelters"),
        ("shelter_total_count", "Integer", "facilities", "Total emergency shelter facilities in use"),
    ]),
    ("Q8: Education", [
        ("school_access_yes_pct", "Float", "%", "Percentage of records reporting school access available"),
        ("school_access_no_pct", "Float", "%", "Percentage of records reporting no school access"),
        ("edu_safe_resume_no_pct", "Float", "%", "Percentage reporting schools not safe to resume operations"),
    ]),
    ("Q10: Environment", [
        ("env_aquaculture_damage_pct", "Float", "%", "Percentage of records reporting aquaculture damage"),
        ("env_forest_damage_pct", "Float", "%", "Percentage of records reporting forest/crop damage"),
    ]),
    ("Q11: Security", [
        ("security_major_or_not_secure_pct", "Float", "%", "Percentage reporting major security concern or not secure"),
        ("pwd_access_no_pct", "Float", "%", "Percentage reporting persons with disabilities have no access to services"),
    ]),
    ("Q12: Coping", [
        ("coping_weak_pct", "Float", "%", "Percentage reporting weak/exhausted coping capacity"),
    ]),
    ("Pipeline Metadata", [
        ("data_downloaded", "Text", "datetime", "Timestamp when source data was downloaded from KoboToolbox"),
        ("analysis_date", "Text", "datetime", "Timestamp when this analysis was generated (CEST)"),
    ]),
]


def generate():
    """Generate the field definitions DOCX."""
    doc = Document()

    # Title
    title = doc.add_heading("IDA GIS Export — Field Definitions", level=0)
    title.runs[0].font.size = Pt(22)

    # Metadata paragraph
    meta = doc.add_paragraph()
    meta.add_run("Event: ").bold = True
    meta.add_run("TC Sinlaku — Federated States of Micronesia (Chuuk State)")
    meta.add_run("\n")
    meta.add_run("File: ").bold = True
    meta.add_run("IDA_GIS_Export.xlsx")
    meta.add_run("\n")
    meta.add_run("Feature Service: ").bold = True
    meta.add_run("https://services2.arcgis.com/RyJEMkDR4Jnx7PU8/arcgis/rest/services/20260429-fsm-ida/FeatureServer")
    meta.add_run("\n")
    meta.add_run("Sheet: ").bold = True
    meta.add_run("GIS_Export (single flat table, one row per ADM2 municipality)")
    meta.add_run("\n")
    meta.add_run("Coordinate Reference System: ").bold = True
    meta.add_run("WGS84 (EPSG:4326)")
    meta.add_run("\n\n")
    meta.add_run("Purpose: ").bold = True
    meta.add_run(
        "This document defines every column in the GIS Export file. "
        "The GIS Export is designed for direct consumption by ArcGIS Online, "
        "ArcGIS Pro, QGIS, and Power BI without manual cleaning or column renaming. "
        "Field names are stable across pipeline runs."
    )

    # Notes on centroids
    doc.add_heading("Important Notes", level=1)
    notes = doc.add_paragraph()
    notes.add_run("Centroid Validation: ").bold = True
    notes.add_run(
        "The centroid_lat and centroid_lon fields contain validated coordinates "
        "that are guaranteed to fall within the FSM bounding box (0°–15°N, 130°–170°E). "
        "Some IDA GPS recordings pointed to incorrect locations (e.g. Pennsylvania, USA). "
        "These have been automatically corrected using official ADM2 polygon centroids "
        "from the COD Administrative Boundaries shapefile. The original (uncorrected) "
        "GPS values are preserved in centroid_lat_original and centroid_lon_original. "
        "The centroid_source field indicates the origin of the validated coordinate."
    )

    doc.add_paragraph()  # spacer

    # Field count summary
    total_fields = sum(len(fields) for _, fields in SECTIONS)
    summary = doc.add_paragraph()
    summary.add_run(f"Total fields: {total_fields}").bold = True
    summary.add_run(f" across {len(SECTIONS)} thematic sections")

    doc.add_paragraph()  # spacer

    # Generate tables for each section
    field_num = 0
    for section_name, fields in SECTIONS:
        doc.add_heading(section_name, level=1)

        table = doc.add_table(rows=1, cols=5)
        table.style = "Light Grid Accent 1"
        table.alignment = WD_TABLE_ALIGNMENT.LEFT

        # Header row
        hdr = table.rows[0].cells
        hdr[0].text = "#"
        hdr[1].text = "Field Name"
        hdr[2].text = "Type"
        hdr[3].text = "Unit"
        hdr[4].text = "Description"

        # Bold headers
        for cell in hdr:
            for p in cell.paragraphs:
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(9)

        # Data rows
        for field_name, field_type, unit, desc in fields:
            field_num += 1
            row = table.add_row().cells
            row[0].text = str(field_num)
            row[1].text = field_name
            row[2].text = field_type
            row[3].text = unit
            row[4].text = desc

            # Style data rows
            for cell in row:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(9)
            # Monospace the field name
            for p in row[1].paragraphs:
                for run in p.runs:
                    run.font.name = "Consolas"
                    run.font.size = Pt(8.5)

        # Set column widths
        for row in table.rows:
            row.cells[0].width = Cm(1.0)
            row.cells[1].width = Cm(5.5)
            row.cells[2].width = Cm(1.8)
            row.cells[3].width = Cm(2.0)
            row.cells[4].width = Cm(8.5)

        doc.add_paragraph()  # spacer between tables

    # Footer
    doc.add_heading("Data Sources", level=1)
    sources = [
        ("IDA Records", "KoboToolbox IDA form (FSM), downloaded via API"),
        ("COD-AB", "OCHA Common Operational Dataset — Administrative Boundaries (FSM ADM2 shapefile)"),
        ("Population", "FSM 2010 Census + 2024 estimates from fsm_population_adm2.csv"),
        ("Severity", "IDA severity derivation using 6-pillar weighted methodology"),
        ("Copernicus EMS", "Copernicus Emergency Management Service satellite damage grading"),
        ("WFP/Vantor", "WFP satellite damage probability scores (0-1 scale)"),
        ("ADM2 Centroids", "Computed from COD-AB ADM2 polygon centroids (WGS84)"),
    ]
    for label, desc in sources:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(f"{label}: ").bold = True
        p.add_run(desc)

    # Save
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_PATH)
    print(f"Created: {OUT_PATH}")
    print(f"  {total_fields} fields across {len(SECTIONS)} sections")


if __name__ == "__main__":
    generate()
