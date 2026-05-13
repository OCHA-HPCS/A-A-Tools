"""Export IDA Methodology as styled Word document.

Produces a standalone .docx with OCHA branding, matching the report format,
containing only the analysis methodology (not module specs).
"""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Inches

OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
TIMESTAMP = _NOW.strftime("%d%m%Y-%Hh%MCEST")


def _set_rfonts(rpr, font_name):
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)


def _set_cell_shading(cell, color_hex):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color_hex)
    shading.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shading)


def _set_table_borders(table, size="4", color="B0B0B0"):
    tbl = table._tbl
    tbl_pr = tbl.tblPr if tbl.tblPr is not None else OxmlElement("w:tblPr")
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        elem = OxmlElement(f"w:{edge}")
        elem.set(qn("w:val"), "single")
        elem.set(qn("w:sz"), size)
        elem.set(qn("w:space"), "0")
        elem.set(qn("w:color"), color)
        borders.append(elem)
    tbl_pr.append(borders)


def _add_table(doc, headers, rows, col_widths=None, header_bg="D6EAF8"):
    """Add a styled table to the document."""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = 1  # center
    _set_table_borders(table)

    # Header row
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = str(h)
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(9)
        _set_cell_shading(cell, header_bg)

    # Data rows
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = table.rows[ri + 1].cells[ci]
            cell.text = str(val) if val is not None else ""
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)

    if col_widths:
        for i, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)

    doc.add_paragraph()  # spacing


def _setup_styles(doc):
    """Set up OCHA-branded document styles."""
    font_name = "Roboto"
    fallback = "Calibri"
    fn = font_name

    style = doc.styles["Normal"]
    style.font.name = fn
    style.font.size = Pt(10)
    style.font.color.rgb = BLACK

    for level in range(1, 5):
        name = f"Heading {level}"
        if name in doc.styles:
            h = doc.styles[name]
            h.font.name = fn
            h.font.color.rgb = OCHA_BLUE
            h.font.bold = True
            if level == 1:
                h.font.size = Pt(18)
            elif level == 2:
                h.font.size = Pt(14)
            elif level == 3:
                h.font.size = Pt(12)
            else:
                h.font.size = Pt(11)


def build_methodology_doc(output_path, collection_summary=None):
    """Build standalone methodology Word document.

    Args:
        output_path: Path for the output .docx.
        collection_summary: optional dict with date_min, date_max, total_records, etc.

    Returns: Path to saved DOCX.
    """
    doc = Document()

    # Page setup (A4)
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.5)
    section.bottom_margin = Cm(1.5)
    section.left_margin = Cm(2)
    section.right_margin = Cm(2)

    _setup_styles(doc)

    # ── Title ──
    title = doc.add_heading("IDA Solomon Islands — Analysis Methodology", level=1)

    # Subtitle
    doc.add_paragraph(
        "TC Maila (WX042603) — Initial Damage Assessment\n"
        "NDMO / IOM / OCHA Solomon Islands"
    )

    meta_p = doc.add_paragraph()
    meta_p.add_run(f"Generated: {_NOW:%d %B %Y %H:%M} CEST").italic = True

    if collection_summary:
        doc.add_paragraph(
            f"Data collection: {collection_summary.get('date_min', 'N/A')} to "
            f"{collection_summary.get('date_max', 'N/A')} | "
            f"Records: {collection_summary.get('total_records', 'N/A')} | "
            f"Population assessed: {collection_summary.get('total_population', 'N/A'):,}"
        )

    # ── 1. Overview ──
    doc.add_heading("1. Overview", level=2)
    doc.add_paragraph(
        "This document describes the methodology used for the Initial Damage "
        "Assessment (IDA) analysis of Tropical Cyclone Maila's impact on the "
        "Solomon Islands. The analysis processes KoboToolbox field data from "
        "community-level and household-level assessments, producing severity "
        "scores, aggregated statistics, and Excel/Word reporting products."
    )

    overview_items = [
        ("Event", "TC Maila (WX042603), Category 4, April 4–11, 2026"),
        ("Affected territories", "Solomon Islands (primary), PNG, AUS"),
        ("Data collection period", "April 16 – ongoing (daily Kobo submissions)"),
        ("Assessment form", "Initial Damage Assessment — WX042603 TC Maila"),
        ("Data source", "KoboToolbox (eu.kobotoolbox.org), NDMO Solomon Islands"),
    ]
    _add_table(doc, ["Parameter", "Value"], [[k, v] for k, v in overview_items],
               col_widths=[5, 12])

    # ── 2. Data Collection Design ──
    doc.add_heading("2. Data Collection Design", level=2)

    doc.add_heading("2.1 Dual Assessment Approach", level=3)
    doc.add_paragraph(
        "The IDA form supports two assessment types collected simultaneously:"
    )
    _add_table(doc,
               ["Type", "Unit", "Purpose", "Records per village"],
               [
                   ["Community Assessment", "Village",
                    "Rapid census-style overview of entire village impact",
                    "1 per village"],
                   ["Household Assessment", "Household",
                    "Detailed sectoral impact interview per household",
                    "Multiple (sample)"],
               ],
               col_widths=[4, 3, 6, 4])
    doc.add_paragraph(
        "Key distinction: A community assessment reports village-wide totals "
        "(population, all houses, all damage). A household assessment reports "
        "data for a single family unit."
    )

    doc.add_heading("2.2 Geographic Hierarchy", level=3)
    geo_items = [
        "Solomon Islands (ADM0: SLB)",
        "  → Province (ADM1): Choiseul, Western, Isabel",
        "  → → Constituency (ADM2): 12 assessed",
        "  → → → Ward (ADM3): 29 assessed",
        "  → → → → Village: 777+ assessed",
    ]
    for g in geo_items:
        doc.add_paragraph(g, style="List Bullet")

    doc.add_heading("2.3 Form Structure", level=3)
    doc.add_paragraph("Community-Level Sections (Q6–Q25):")
    comm_items = [
        "Q6–Q8: Population, households, dwelling houses (with age/gender breakdown)",
        "Q9: Human impact — injured, missing, deceased by gender",
        "Q10: Housing damage — four levels: minor, moderate, significant, destroyed",
        "Q11–Q13: Kitchen damage, evacuation centres",
        "Q14–Q20: Infrastructure — schools, health facilities, roads, churches, wharves, water, bridges",
        "Q21–Q25: Livelihoods — food gardens, livestock, cash crops, fisheries, services access matrix",
    ]
    for item in comm_items:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_paragraph("Household-Level Sections (Q9–Q49):")
    hh_items = [
        "Demographics, disability, pregnant/breastfeeding",
        "Food security & income",
        "Health, WASH, Education, Protection",
        "Relief received and providers",
    ]
    for item in hh_items:
        doc.add_paragraph(item, style="List Bullet")

    # ── 3. Data Processing Pipeline ──
    doc.add_heading("3. Data Processing Pipeline", level=2)

    doc.add_heading("3.1 Download & Ingestion", level=3)
    steps = [
        "API Export: Kobo CSV export (semicolon-delimited, all versions, labels)",
        "Column Remapping: 179 KoBo header substrings → standardized internal field names",
        "Filtering: Only affected=Yes records; discard test/dummy submissions before April 16, 2026",
        "HH Translation: Household records get population derived from age/sex breakdown; "
        "damage mapped from categorical text to numeric counts",
    ]
    for i, s in enumerate(steps, 1):
        doc.add_paragraph(f"{i}. {s}")

    doc.add_heading("3.2 Deduplication (Type-Aware)", level=3)
    doc.add_paragraph(
        "The dedup algorithm applies different strategies per assessment type:"
    )

    doc.add_heading("Community–Community (threshold: 0.60)", level=4)
    cc_items = [
        "Same ward + same village name = strong signal (0.50 score)",
        "GPS proximity (<100m), same date, numeric field match",
        "Purpose: catch re-submissions of the same village assessment",
    ]
    for item in cc_items:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("Household–Household (threshold: 0.85)", level=4)
    hh_dedup = [
        "GPS very close (<30m) + high numeric match (>80%) required",
        "Same date only contributes if GPS already close",
        "Village name is NOT a dedup signal (multiple HH per village is expected)",
        "Purpose: catch same-household submitted twice, not different households",
    ]
    for item in hh_dedup:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_paragraph(
        "Community–Household: Never flagged (different data granularity)."
    )

    doc.add_heading("3.3 Aggregation (Community-First, No Double-Counting)", level=3)
    doc.add_paragraph("For each ward+village combination:")
    agg_items = [
        "If community record exists: Use community figures for population, households, "
        "houses, and damage totals (these are village-wide figures that encompass all households)",
        "If HH-only village: Sum individual household populations and damage",
        "Casualties in overlapping villages: If community record reports zero casualties, "
        "add HH-reported casualties; otherwise use community figure (conservative approach)",
        "Duplicate exclusion: Records flagged is_duplicate=True are excluded before aggregation",
    ]
    for i, item in enumerate(agg_items, 1):
        doc.add_paragraph(f"{i}. {item}")

    # ── 4. Severity Scoring ──
    doc.add_heading("4. Severity Scoring", level=2)

    doc.add_heading("4.1 Framework", level=3)
    doc.add_paragraph(
        "Solomon Islands–adapted IDA-derived severity framework "
        "using 6 pillars with field-data indicators:"
    )
    pillar_rows = [
        ["Housing", "0.25", "% houses significantly damaged or destroyed"],
        ["Services Access", "0.20", "% communities with severe/moderate service access issues"],
        ["Food Security", "0.15", "Composite food garden damage + food service access"],
        ["Health", "0.15", "Composite health facility status + health service access"],
        ["Infrastructure", "0.15", "% infrastructure destroyed or inaccessible"],
        ["Mortality", "0.10", "Deaths + missing per 1,000 population"],
    ]
    _add_table(doc, ["Pillar", "Weight", "Indicator"], pillar_rows,
               col_widths=[4, 2, 11])

    doc.add_heading("4.2 Phase Assignment", level=3)
    doc.add_paragraph(
        "Each pillar is scored 1–5 using percentage thresholds:"
    )
    phase_rows = [
        ["Phase 1", "Minimal", "<5% damaged"],
        ["Phase 2", "Low impact", "5–25%"],
        ["Phase 3", "Moderate impact", "25–50%"],
        ["Phase 4", "High impact", "50–80%"],
        ["Phase 5", "Critical", ">80%"],
    ]
    _add_table(doc, ["Phase", "Label", "Threshold (Housing example)"], phase_rows,
               col_widths=[3, 4, 10])

    doc.add_paragraph(
        "Final ward severity = weighted average of pillar scores, mapped to phase 1–5."
    )

    doc.add_heading("4.3 Confidence Classification", level=3)
    conf_rows = [
        ["High", "≥5 records AND ≥500 population in ward"],
        ["Indicative", "≥2 records AND ≥100 population"],
        ["Low", "Below indicative thresholds"],
    ]
    _add_table(doc, ["Level", "Criteria"], conf_rows,
               col_widths=[4, 13])

    # ── 5. Quality Assurance ──
    doc.add_heading("5. Quality Assurance", level=2)

    doc.add_heading("5.1 Automated Quality Flags", level=3)
    doc.add_paragraph("Applied to every record before analysis:")
    flag_rows = [
        ["NO_DATE", "Assessment date is empty"],
        ["LOW_SAMPLE_SIZE", "Only 1 assessment for the entire ward"],
        ["HIGH_POP_RATIO", "Population/HH ratio >15"],
        ["DEAD_GT_POP", "Deaths exceed reported population"],
        ["HOUSES_GT_3xHH", "Total houses > 3× households"],
        ["GENDER_SUM_MISMATCH", "Female + male ≠ population (diff > 2)"],
        ["MISSING_CORE_TOTALS", "Population or households value missing"],
        ["GPS_MISSING", "No GPS coordinates recorded"],
        ["GPS_BOGUS", "GPS outside Solomon Islands bounding box"],
    ]
    _add_table(doc, ["Flag", "Condition"], flag_rows, col_widths=[5, 12])

    doc.add_heading("5.2 GPS Validation", level=3)
    doc.add_paragraph(
        "Solomon Islands bounding box: lat [-13.0, -4.0], lon [155.0, 170.0]. "
        "Records outside this box are flagged but not excluded (may be legitimate outer islands)."
    )

    # ── 6. Output Products ──
    doc.add_heading("6. Output Products", level=2)

    doc.add_heading("6.1 Excel Workbook", level=3)
    sheet_rows = [
        ["Dashboard", "KPIs, geographic summary, impact overview"],
        ["IDA All Data", "Full record table with autofilter"],
        ["Demographics", "Population pyramid by age/gender"],
        ["Shelter & NFI", "Housing damage, kitchen, evacuation"],
        ["WASH Analysis", "Water, sanitation, hygiene access"],
        ["Food Security", "Garden damage, livelihoods, food access"],
        ["Health & Nutrition", "Casualties, facility status"],
        ["Education", "School functionality, barriers"],
        ["Protection & Security", "Safety perceptions"],
        ["Infrastructure", "Roads, bridges, wharves, services matrix"],
        ["Relief & Assistance", "Aid tracking, provider analysis"],
        ["Severity Derivation", "Pillar scores, phase assignment, confidence"],
        ["Cross-Dimensional Summary", "Multi-sector ward aggregates"],
        ["Questionnaire Comparison", "Data collection ↔ analysis mapping"],
        ["Metadata & Methodology", "Data source, limitations"],
        ["Field Definitions", "Data dictionary"],
        ["Data Quality", "Flags, dedup, confidence breakdown"],
    ]
    _add_table(doc, ["Sheet", "Content"], sheet_rows, col_widths=[5, 12])

    doc.add_heading("6.2 GIS Export", level=3)
    doc.add_paragraph(
        "Standalone PowerBI-ready Excel file with coordinates, P-codes, and "
        "administrative boundaries for spatial visualization."
    )

    doc.add_heading("6.3 Per-Province Workbooks", level=3)
    doc.add_paragraph(
        "Separate Excel workbooks per province with identical sheet structure "
        "filtered to province-specific records, enabling provincial-level "
        "analysis and dissemination."
    )

    doc.add_heading("6.4 Word Report", level=3)
    doc.add_paragraph(
        "OCHA-branded analytical report with severity choropleths, storm track "
        "maps, sectoral analysis with charts, questionnaire comparison, and "
        "key findings narrative."
    )

    # ── 7. Limitations ──
    doc.add_heading("7. Limitations & Caveats", level=2)
    caveats = [
        "Non-probability sampling: Household assessments are convenience samples, not random.",
        "Community assessments rely on focal point estimates: Population and damage figures "
        "are reported by village leaders, not independently verified.",
        "Temporal bias: Some villages assessed early (pre-peak submissions), conditions may have changed.",
        "Geographic coverage gaps: Not all affected wards have data; some wards have only 1–4 records.",
        "GPS accuracy: Field GPS may be imprecise; some assessors may record approximate village "
        "centre rather than specific household location.",
        "HH-Community overlap: In villages with both assessment types, the community record's "
        "population figure is used (avoids double-counting) but may not perfectly reflect "
        "the sampled households' representativeness.",
        "Assessment coverage limited to Choiseul, Western, and Isabel provinces; "
        "other affected areas (Guadalcanal) have not been assessed.",
        "Population figures are from the assessed IDA forms, not census data.",
        "No satellite imagery triangulation is currently available for this event.",
    ]
    for c in caveats:
        doc.add_paragraph(c, style="List Bullet")

    # ── Save ──
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path
