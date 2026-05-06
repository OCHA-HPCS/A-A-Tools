"""Export affected population & severity analysis to a styled Word document.

TC Maila — Solomon Islands.
Produces an OCHA-branded document with:
  - SDR substitution note (upfront)
  - Severity framework and phase scale
  - Province-level coverage table (COD-AB pop, IDA vs gap highlighted)
  - Scenario descriptions and fractions
  - SDR vs IDA comparison
  - Annex A: Severity Phase Scale definitions
  - Annex B: Combined IDA + SDR severity data by province
  - Annex C: SDR Key Figures (PHT Sitrep 02)
"""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

from .core import BASE, SCENARIOS, SCENARIO_ORDER
from .coverage_gap import compute_coverage_gap, compute_combined_estimate
from .population_baseline import (
    ADM1_POPULATION, ADM1_PCODES, SDR_AFFECTED_PROVINCES, SDR_FIGURES,
    SDR_SEVERITY_ESTIMATES, SDR_IDA_COMPARISON, IDA_PROVINCE_SEVERITY,
    SEVERITY_SCALE, SEVERITY_PILLAR_WEIGHTS,
    get_province_pop, PROJECTION_YEAR,
)

# ── Paths ──

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
_TS = _NOW.strftime("%d%m%Y-%Hh%MCEST")

OUT_DIR = BASE / "output" / "maila-slb" / "aff-pop"
DOCX_OUT = OUT_DIR / f"Affected_Population_Severity_{_TS}.docx"

# ── OCHA branding ──

OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK_BLUE = RGBColor(0x2F, 0x54, 0x96)
LIGHT_BLUE_BG = "D6EAF8"
PHASE_COLORS = {
    5: "E65100", 4: "FF8A65", 3: "FFB74D", 2: "FFF9C4", 1: "C8E6C9",
}
IDA_GREEN = "D9EAD3"
GAP_YELLOW = "FFF2CC"

FONT_NAME = "Roboto"
FONT_FALLBACK = "Calibri"


def _set_rfonts(rpr, font_name):
    """Set w:rFonts on an rPr element."""
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]


def _set_doc_defaults(doc, font_name, size):
    """Set document-level default font."""
    styles_elem = doc.styles.element
    doc_defaults = styles_elem.find(qn("w:docDefaults"))
    if doc_defaults is None:
        doc_defaults = OxmlElement("w:docDefaults")
        styles_elem.insert(0, doc_defaults)
    rpr_default = doc_defaults.find(qn("w:rPrDefault"))
    if rpr_default is None:
        rpr_default = OxmlElement("w:rPrDefault")
        doc_defaults.insert(0, rpr_default)
    rpr = rpr_default.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpr_default.insert(0, rpr)
    _set_rfonts(rpr, font_name)
    for tag_name in ("w:sz", "w:szCs"):
        el = rpr.find(qn(tag_name))
        if el is None:
            el = OxmlElement(tag_name)
            rpr.append(el)
        el.set(qn("w:val"), str(int(size.pt * 2)))


def _configure_style(style, font_name, size, bold=False, italic=False,
                     color=None, space_before=None, space_after=None):
    style.font.name = font_name
    style.font.size = size
    style.font.bold = bold
    style.font.italic = italic
    if color is not None:
        style.font.color.rgb = color
    if space_before is not None:
        style.paragraph_format.space_before = space_before
    if space_after is not None:
        style.paragraph_format.space_after = space_after
    rpr = style.element.get_or_add_rPr()
    _set_rfonts(rpr, font_name)


def _setup_styles(doc):
    _set_doc_defaults(doc, FONT_NAME, Pt(11))
    _configure_style(doc.styles["Normal"], FONT_NAME, Pt(11), color=BLACK,
                     space_before=Pt(0), space_after=Pt(6))
    for level, size in ((1, Pt(18)), (2, Pt(16)), (3, Pt(14))):
        _configure_style(doc.styles[f"Heading {level}"], FONT_NAME, size,
                         bold=True, color=OCHA_BLUE,
                         space_before=Pt(12), space_after=Pt(6))
    _configure_style(doc.styles["List Bullet"], FONT_NAME, Pt(11), color=BLACK,
                     space_before=Pt(0), space_after=Pt(3))
    if "SA Caption" not in [s.name for s in doc.styles]:
        cap = doc.styles.add_style("SA Caption", WD_STYLE_TYPE.PARAGRAPH)
        cap.base_style = doc.styles["Normal"]
    else:
        cap = doc.styles["SA Caption"]
    _configure_style(cap, FONT_NAME, Pt(9), italic=True, color=GREY,
                     space_before=Pt(2), space_after=Pt(12))


def _set_cell_borders(cell, color="D9D9D9"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def _set_cell_shading(cell, color_hex):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color_hex)
    shading.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shading)


def _fmt_num(n):
    if isinstance(n, float):
        return f"{n:,.0f}"
    return f"{n:,}"


def _fmt_pct(v):
    if v is None:
        return "N/A"
    return f"{v * 100:.0f}%"


def _add_table_row(table, values, bold=False, shading=None):
    row = table.add_row()
    for i, val in enumerate(values):
        cell = row.cells[i]
        p = cell.paragraphs[0]
        run = p.add_run(str(val))
        run.font.name = FONT_NAME
        run.font.size = Pt(9)
        run.font.bold = bold
        _set_cell_borders(cell)
        if shading:
            _set_cell_shading(cell, shading)
    return row


def _style_header_row(table):
    for cell in table.rows[0].cells:
        _set_cell_shading(cell, "2F5496")
        _set_cell_borders(cell, "2F5496")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.color.rgb = WHITE
                run.font.bold = True
                run.font.size = Pt(9)
                run.font.name = FONT_NAME


def _heading(doc, text, level=2):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE
        run.font.name = FONT_NAME
    return h


def export_docx(results, out_path=None):
    """Export methodology document with scenario comparison.

    Args:
        results: dict from compute_all_scenarios
        out_path: optional output path

    Returns:
        Path to written file
    """
    out = Path(out_path) if out_path else DOCX_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    _setup_styles(doc)

    # Compute gap data
    gap = compute_coverage_gap()
    combined = compute_combined_estimate(results)

    first_key = SCENARIO_ORDER[0]
    total_pop = results[first_key]["total_pop"]
    n_wards = len(results[first_key]["wards"])

    # ── Title ──
    p = doc.add_heading(
        "Affected Population & Severity Analysis \u2014 TC Maila (Solomon Islands)", level=1)
    for run in p.runs:
        run.font.color.rgb = OCHA_BLUE
        run.font.name = FONT_NAME

    p = doc.add_paragraph()
    run = p.add_run(f"Generated: {_NOW.strftime('%d %B %Y %H:%M CEST')}")
    run.font.size = Pt(9)
    run.font.color.rgb = GREY
    run.font.italic = True
    run.font.name = FONT_NAME

    # ══════════════════════════════════════════════════════════════════
    # IMPORTANT NOTE — SDR SUBSTITUTION
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "Important Note \u2014 Data Coverage and SDR Substitution", level=2)

    p = doc.add_paragraph()
    run = p.add_run(
        "This analysis combines IDA (Initial Damage Assessment) field data with "
        "SDR (Secondary Data Review) estimates. IDA field assessment data is "
        "currently available for 3 out of 5 affected provinces (Choiseul, Western, "
        "and Rennell-Bell). For provinces where IDA data is not yet available "
        "(Isabel, Guadalcanal, and Central), SDR-derived estimates from the OCHA "
        "PHT Situation Report No. 02 (24 April 2026) are used as interim "
        "substitutes."
    )
    run.font.name = FONT_NAME

    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run(
        "Once IDA field assessment data becomes available for the currently "
        "missing areas (Isabel, Guadalcanal, Central), the SDR-based estimates "
        "will be replaced with IDA-derived severity classifications, and a "
        "complete affected population figure based entirely on field assessment "
        "data can be produced."
    )
    run.font.bold = True
    run.font.name = FONT_NAME

    # Legend
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run("Table colour legend:")
    run.font.bold = True
    run.font.name = FONT_NAME
    run.font.size = Pt(9)
    doc.add_paragraph(
        "    \u25a0 Green shading = IDA field assessment data available",
        style="List Bullet")
    doc.add_paragraph(
        "    \u25a0 Yellow shading = SDR-derived estimate (pending IDA)",
        style="List Bullet")

    # ══════════════════════════════════════════════════════════════════
    # 1. Context
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "1. Context", level=2)

    doc.add_paragraph(
        f"Tropical Cyclone Maila (Category 4, peak winds 231 km/h) struck Solomon "
        f"Islands between 4\u201311 April 2026, causing significant damage to "
        f"infrastructure, housing, agriculture, and livelihoods. A State of "
        f"Disaster was declared for Western and Choiseul Provinces."
    )
    doc.add_paragraph(
        f"According to the most recent OCHA PHT Situation Report (No. 02, "
        f"24 April 2026), over 150,000 people have been affected, with 161 "
        f"communities impacted in Western Province alone. An estimated 31,000 "
        f"people require urgent shelter assistance, with 260 evacuation centres "
        f"established across affected provinces."
    )
    doc.add_paragraph(
        f"The IDA field assessment (KoboToolbox) collected 1,323 valid "
        f"community-level records across 562 villages in {n_wards} wards of "
        f"3 provinces, covering an assessed population of {_fmt_num(total_pop)}. "
        f"This represents a subset of the total affected area."
    )

    # ══════════════════════════════════════════════════════════════════
    # 2. Coverage Overview \u2014 Province table with COD-AB population
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "2. Coverage Overview \u2014 Affected Provinces", level=2)

    doc.add_paragraph(
        f"The table below shows all affected provinces with their COD-AB "
        f"population baseline (2019 Census, projected to {PROJECTION_YEAR}), "
        f"IDA coverage status, and data source. Green rows indicate provinces "
        f"with IDA field data; yellow rows indicate provinces where SDR estimates "
        f"are used pending IDA deployment."
    )

    summary = gap["coverage_summary"]

    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Province", "ADM1 PCode", f"Pop {PROJECTION_YEAR}",
        "IDA Wards", "IDA Pop Assessed", "Data Source", "Status"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    for prov in SDR_AFFECTED_PROVINCES:
        cov = gap["ida_coverage"][prov]
        has_ida = cov["has_ida"]
        shading = IDA_GREEN if has_ida else GAP_YELLOW
        status = "IDA Available" if has_ida else "SDR (pending IDA)"
        _add_table_row(table, [
            prov,
            cov["adm1_pcode"],
            _fmt_num(cov["pop_2026"]),
            str(cov["wards_classified"]) if has_ida else "\u2014",
            _fmt_num(cov["pop_assessed"]) if has_ida else "\u2014",
            cov["data_source"],
            status,
        ], shading=shading)

    # Total row
    _add_table_row(table, [
        "TOTAL", "", _fmt_num(summary["total_affected_pop_2026"]),
        "", _fmt_num(summary["ida_pop_assessed"]),
        f"IDA coverage: {summary['ida_coverage_pct']:.1f}%", "",
    ], bold=True)

    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════
    # 3. Methodology
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "3. Methodology", level=2)

    doc.add_paragraph(
        "Each scenario assigns an \"impact fraction\" to each IDA severity phase, "
        "representing the estimated share of the population in that phase that is "
        "considered humanitarian-affected. The affected population for each "
        "ward is: population \u00d7 impact fraction for its phase."
    )
    doc.add_paragraph(
        "A minimum threshold based on directly observed housing damage is "
        "applied across all scenarios:"
    )
    doc.add_paragraph(
        "Directly affected (housing damage): the affected count for any "
        "ward is never less than the number of people whose houses were "
        "damaged at moderate, significant, or destroyed level \u00d7 average "
        "household size. Minor damage is excluded from the floor as it does "
        "not typically render housing uninhabitable.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "Ward-level severity phases (1\u20134) are derived from six IDA pillars: "
        "Housing, Services Access, Food Security, Health, Infrastructure, and "
        "Mortality. Each pillar is scored 1\u20135 per ward; a weighted average "
        "produces the overall severity score mapped to phases."
    )

    # ══════════════════════════════════════════════════════════════════
    # 4. Scenario Definitions
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "4. Scenario Definitions", level=2)

    table = doc.add_table(rows=1, cols=6)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Scenario", "P4", "P3", "P2", "P1", "Description"]):
        hdr[i].text = txt
    _style_header_row(table)

    for sname in SCENARIO_ORDER:
        sc = SCENARIOS[sname]
        fracs = sc["fractions"]
        _add_table_row(table, [
            sname,
            _fmt_pct(fracs.get(4, 0)),
            _fmt_pct(fracs.get(3, 0)),
            _fmt_pct(fracs.get(2, 0)),
            _fmt_pct(fracs.get(1, 0)),
            sc["description"][:120] + ("..." if len(sc["description"]) > 120 else ""),
        ])

    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════
    # 5. IDA Results Summary (3 provinces)
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "5. IDA Results \u2014 Assessed Provinces", level=2)

    doc.add_paragraph(
        f"The following results are based on IDA field assessment data for "
        f"{n_wards} wards across Choiseul, Western, and Rennell-Bell provinces "
        f"(total assessed population: {_fmt_num(total_pop)})."
    )

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Scenario", "IDA Affected",
                              "% of Assessed Pop", "Role"]):
        hdr[i].text = txt
    _style_header_row(table)

    roles = {
        "Severity \u2013 Lower Bound": "Lower bound",
        "Severity \u2013 Central": "Central estimate",
        "Severity \u2013 Upper Bound": "Recommended",
        "Severity + Damage": "Damage-adjusted",
        "Worst Case": "Planning envelope",
    }

    for sname in SCENARIO_ORDER:
        res = results[sname]
        _add_table_row(table, [
            sname,
            _fmt_num(res["affected_total"]),
            _fmt_pct(res["affected_total"] / res["total_pop"]),
            roles.get(sname, ""),
        ])

    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════
    # 6. SDR vs IDA Comparison
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "6. SDR vs IDA \u2014 Affected Population Comparison", level=2)

    doc.add_paragraph(
        "The table below compares affected population estimates from SDR sources "
        "with the IDA-derived recommended scenario (Severity \u2013 Upper Bound). "
        "SDR estimates are based on secondary reporting and government situation "
        "reports; IDA estimates are derived from field-level severity classification."
    )

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Source", "Date", "Total Affected", "Shelter Need"]):
        hdr[i].text = txt
    _style_header_row(table)

    # SDR sources
    for title, data in SDR_FIGURES.items():
        _add_table_row(table, [
            title,
            data["date"],
            _fmt_num(data["total_affected"]),
            _fmt_num(data.get("shelter_need", 0)) if data.get("shelter_need") else "\u2014",
        ])

    # IDA recommended
    upper = results["Severity \u2013 Upper Bound"]["affected_total"]
    _add_table_row(table, [
        "IDA Recommended (Upper Bound)",
        _NOW.strftime("%Y-%m-%d"),
        _fmt_num(upper),
        "N/A (IDA covers 3 of 5 provinces)",
    ], shading=IDA_GREEN)

    # Combined estimate
    combined_rec = combined.get("Severity \u2013 Upper Bound", {})
    _add_table_row(table, [
        "COMBINED (IDA + SDR gap fill)",
        _NOW.strftime("%Y-%m-%d"),
        _fmt_num(combined_rec.get("combined_total", 0)),
        "\u2014",
    ], bold=True)

    doc.add_paragraph()

    # Analysis paragraph
    doc.add_paragraph("Key observations:")
    doc.add_paragraph(
        f"SDR estimates range from 73,000 (NEOC conservative, 15 Apr) to "
        f"150,000 (OCHA PHT Sitrep 02, 24 Apr). The most recent OCHA estimate "
        f"is 150,000 affected across Western and Choiseul provinces.",
        style="List Bullet"
    )
    doc.add_paragraph(
        f"IDA field assessment (recommended scenario) estimates {_fmt_num(upper)} "
        f"affected in 3 provinces \u2014 but IDA only covers "
        f"{summary['ida_coverage_pct']:.1f}% of the total affected population "
        f"baseline.",
        style="List Bullet"
    )
    doc.add_paragraph(
        f"The combined IDA + SDR estimate "
        f"({_fmt_num(combined_rec.get('combined_total', 0))}) uses IDA severity "
        f"for assessed provinces and distributes the remaining SDR-reported "
        f"affected population proportionally across gap provinces.",
        style="List Bullet"
    )
    doc.add_paragraph(
        f"Once IDA data is available for Isabel, Guadalcanal, and Central, "
        f"the combined figure will be replaced with a fully field-based estimate.",
        style="List Bullet"
    )

    # ══════════════════════════════════════════════════════════════════
    # 7. Combined Estimates (IDA + SDR)
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "7. Combined Estimates \u2014 IDA + SDR Gap Fill", level=2)

    doc.add_paragraph(
        "For a complete affected population figure across all 5 affected "
        "provinces, IDA results are combined with SDR-derived estimates for "
        "gap provinces. The SDR gap fill distributes the difference between "
        "the OCHA total estimate (150,000) and the IDA figure proportionally "
        "by province population."
    )

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Scenario", "IDA Affected", "SDR Gap Fill", "Combined Total", "Notes"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    for sname in SCENARIO_ORDER:
        c = combined.get(sname, {})
        _add_table_row(table, [
            sname,
            _fmt_num(c.get("ida_affected", 0)),
            _fmt_num(c.get("sdr_gap_affected", 0)),
            _fmt_num(c.get("combined_total", 0)),
            "IDA + proportional SDR",
        ])

    doc.add_paragraph()

    # Province breakdown for recommended
    _heading(doc, "7.1 Province Breakdown \u2014 Recommended Scenario", level=3)

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Province", "Source", f"Pop {PROJECTION_YEAR}",
                              "Affected", "Method"]):
        hdr[i].text = txt
    _style_header_row(table)

    rec = combined.get("Severity \u2013 Upper Bound", {})
    total_combined = 0
    for prov, pd in rec.get("province_breakdown", {}).items():
        shading = IDA_GREEN if pd["source"] == "IDA" else GAP_YELLOW
        _add_table_row(table, [
            prov, pd["source"], _fmt_num(pd["pop_2026"]),
            _fmt_num(pd["affected"]), pd["method"],
        ], shading=shading)
        total_combined += pd["affected"]

    _add_table_row(table, ["TOTAL", "", "", _fmt_num(total_combined), ""],
                   bold=True)

    # ══════════════════════════════════════════════════════════════════
    # 8. IDA Ward-Level Detail
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "8. IDA Ward-Level Severity Detail", level=2)

    da_key = "Severity \u2013 Upper Bound"
    da_res = results[da_key]
    table = doc.add_table(rows=1, cols=8)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Ward", "Province", "Phase", "Pop Assessed",
        "COD-AB Pop (est.)", "Fraction", "Affected", "Confidence"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    from .population_baseline import get_ward_pop_estimate
    for m in da_res["wards"]:
        ward_name = m["ward_name"]
        cod_pop = get_ward_pop_estimate(ward_name)
        floor_marker = " \u25b2" if m.get("floor_applied") else ""
        row = _add_table_row(table, [
            ward_name, m["province"],
            str(m["phase"]), _fmt_num(m["population"]),
            _fmt_num(cod_pop) if cod_pop else "\u2014",
            _fmt_pct(m["fraction_applied"]),
            _fmt_num(m["affected"]) + floor_marker,
            m.get("confidence", ""),
        ], shading=IDA_GREEN)
        if m["phase"] in PHASE_COLORS:
            for cell in row.cells:
                _set_cell_shading(cell, PHASE_COLORS[m["phase"]])

    p = doc.add_paragraph()
    run = p.add_run(
        "\u25b2 = housing damage threshold applied. "
        "COD-AB Pop = estimated from 2019 Census projection (equal distribution "
        "within province)."
    )
    run.font.size = Pt(8)
    run.font.italic = True
    run.font.color.rgb = GREY
    run.font.name = FONT_NAME

    # ══════════════════════════════════════════════════════════════════
    # 9. Data Gaps & Limitations
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "9. Data Gaps & Limitations", level=2)

    gaps = [
        ("IDA geographic coverage limited to 3 of 5 affected provinces",
         "IDA field assessment covers Choiseul, Western, and Rennell-Bell. "
         "Isabel, Guadalcanal, and Central provinces are affected (per SDR) "
         "but lack IDA field data. SDR estimates are used as interim substitutes."),
        ("No ward-level census population data",
         "The COD-AB administrative boundaries do not include population figures. "
         "Province-level population from the 2019 Census is distributed equally "
         "across wards as an approximation."),
        ("No satellite imagery data",
         "Copernicus EMS and WFP/Vantor AI satellite damage analysis have not "
         "been activated for TC Maila."),
        ("No displacement field in IDA form",
         "The Solomon Islands IDA form does not include a displacement field. "
         "Only a housing damage floor can be applied."),
        ("Variable assessment confidence",
         "Some wards have very few IDA records. Ward-level severity scores in "
         "these areas carry lower confidence."),
    ]

    for title, detail in gaps:
        doc.add_paragraph(f"{title}:", style="List Bullet")
        doc.add_paragraph(f"  {detail}")

    # ══════════════════════════════════════════════════════════════════
    # 10. Recommendation
    # ══════════════════════════════════════════════════════════════════
    _heading(doc, "10. Recommendation", level=2)

    upper = results["Severity \u2013 Upper Bound"]["affected_total"]
    combined_total = combined_rec.get("combined_total", 0)

    doc.add_paragraph(
        f"The recommended reporting figure for the IDA-assessed area is the "
        f"Severity \u2013 Upper Bound (~{_fmt_num(upper)}), representing "
        f"{_fmt_pct(upper / total_pop)} of the assessed population across "
        f"{n_wards} wards in 3 provinces."
    )
    doc.add_paragraph(
        f"For the full affected area (5 provinces), the combined IDA + SDR "
        f"estimate is ~{_fmt_num(combined_total)}. This aligns with the most "
        f"recent OCHA PHT estimate of 150,000 affected (Sitrep 02, 24 April 2026)."
    )
    doc.add_paragraph(
        f"These figures should be updated as: "
        f"(a) IDA field assessment is deployed to Isabel, Guadalcanal, and "
        f"Central provinces; (b) satellite imagery data becomes available; "
        f"and (c) detailed ward-level population data is confirmed."
    )

    # ══════════════════════════════════════════════════════════════════
    # ANNEX A: Severity Phase Scale & Framework
    # ══════════════════════════════════════════════════════════════════
    doc.add_page_break()
    _heading(doc, "Annex A \u2014 Severity Phase Scale & Framework", level=1)

    doc.add_paragraph(
        "This annex defines the JIAF-aligned 5-phase severity scale used in "
        "this analysis. The same framework is used for both IDA field-derived "
        "and SDR-derived severity classifications. When IDA field assessment "
        "data becomes available for provinces currently covered by SDR estimates, "
        "the SDR-derived severity will be substituted with IDA field-derived "
        "phases using this framework."
    )

    # Phase definitions table
    _heading(doc, "A.1 Phase Definitions", level=2)

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Phase", "Label", "Definition", "Key Thresholds"]):
        hdr[i].text = txt
    _style_header_row(table)

    for phase in (5, 4, 3, 2, 1):
        sc = SEVERITY_SCALE[phase]
        thresholds = "; ".join(
            f"{k}: {v}" for k, v in sc["thresholds"].items()
        )
        row = _add_table_row(table, [
            f"Phase {phase}",
            sc["label"],
            sc["definition"][:200] + ("..." if len(sc["definition"]) > 200 else ""),
            thresholds[:150] + ("..." if len(thresholds) > 150 else ""),
        ])
        if phase in PHASE_COLORS:
            for cell in row.cells:
                _set_cell_shading(cell, PHASE_COLORS[phase])

    doc.add_paragraph()

    # Pillar weights
    _heading(doc, "A.2 Pillar Weights & Composite Formula", level=2)

    doc.add_paragraph(
        "The composite severity phase is derived as a weighted average of "
        "six pillar scores, each scored 1\u20135 per geographic unit:"
    )

    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Pillar", "Weight", "Scoring Basis"]):
        hdr[i].text = txt
    _style_header_row(table)

    pillar_descriptions = {
        "housing": ("Housing Damage", "% houses destroyed + major-damaged / total"),
        "displacement": ("Displacement", "Displaced pop / assessed pop"),
        "wash": ("WASH", "% records where water is NOT safe to drink"),
        "food_security": ("Food Security", "Worst food-supply duration across records"),
        "health": ("Health", "Avg of (% no health access, % medicines unavailable)"),
        "mortality": ("Mortality", "Dead + missing per 1,000 assessed pop"),
    }

    for pillar, weight in SEVERITY_PILLAR_WEIGHTS.items():
        desc = pillar_descriptions.get(pillar, (pillar.title(), ""))
        _add_table_row(table, [
            desc[0], f"{weight*100:.0f}%", desc[1],
        ])

    doc.add_paragraph()
    doc.add_paragraph(
        "Composite formula: Phase = round(\u03a3 pillar_score \u00d7 weight), "
        "clamped to [1, 5]."
    )
    doc.add_paragraph(
        "Source priority: (1) IDA field verification (highest), "
        "(2) Satellite imagery (Copernicus EMS / WFP-Vantor AI), "
        "(3) SDR secondary data (lowest)."
    )

    # Province-level severity summary
    _heading(doc, "A.3 Province-Level Severity Summary", level=2)

    doc.add_paragraph(
        "Combined severity classification for all affected provinces. "
        "IDA-derived (green) represents field-verified phases; SDR-derived "
        "(yellow) are interim estimates pending IDA deployment."
    )

    table = doc.add_table(rows=1, cols=8)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Province", "Phase", "Label", "Source",
        "Confidence", "Housing", "Displacement", "WASH"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    # IDA provinces
    for prov in ("Western", "Choiseul", "Rennell-Bell"):
        d = IDA_PROVINCE_SEVERITY[prov]
        ps = d["pillar_scores"]
        row = _add_table_row(table, [
            prov,
            str(d["overall_phase"]),
            d["severity_label"],
            "IDA Field",
            d["confidence"],
            str(ps.get("housing", "")),
            str(ps.get("displacement", "")),
            str(ps.get("wash", "")),
        ], shading=IDA_GREEN)
        if d["overall_phase"] in PHASE_COLORS:
            for cell in row.cells:
                _set_cell_shading(cell, PHASE_COLORS[d["overall_phase"]])

    # SDR provinces
    for prov in ("Isabel", "Guadalcanal", "Central"):
        d = SDR_SEVERITY_ESTIMATES[prov]
        ps = d["pillar_scores"]
        row = _add_table_row(table, [
            prov,
            str(d["overall_phase"]),
            d["severity_label"],
            "SDR (interim)",
            d["confidence"],
            str(ps.get("housing", "")),
            str(ps.get("displacement", "")),
            str(ps.get("wash", "")),
        ], shading=GAP_YELLOW)

    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run(
        "NOTE: SDR-derived severity (yellow rows) will be substituted with "
        "IDA field-derived phases once field assessment is deployed to those "
        "provinces. The severity framework and pillar thresholds remain "
        "identical for both data sources."
    )
    run.font.bold = True
    run.font.size = Pt(9)
    run.font.name = FONT_NAME

    # ══════════════════════════════════════════════════════════════════
    # ANNEX B: Combined IDA + SDR Severity Data
    # ══════════════════════════════════════════════════════════════════
    doc.add_page_break()
    _heading(doc, "Annex B \u2014 Combined IDA + SDR Severity Data", level=1)

    doc.add_paragraph(
        "This annex presents the complete severity classification for all "
        "affected provinces, combining IDA field-derived severity (green rows) "
        "with SDR-derived estimates for gap provinces (yellow rows). "
        "SDR-derived phases are analyst estimates based on sector damage "
        "indicators from the OCHA PHT Situation Report No. 02 (24 April 2026)."
    )

    # IDA severity detail
    _heading(doc, "B.1 IDA-Derived Severity (Field Assessment)", level=2)

    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Province", "Ward", "Phase", "Pop Assessed",
        "Confidence", "Pillar Scores", "Source"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    for m in sorted(da_res["wards"], key=lambda x: (x["province"], x["ward_name"])):
        indicators = []
        if m.get("pillar_housing"):
            indicators.append(f"Hous={m['pillar_housing']}")
        if m.get("pillar_services"):
            indicators.append(f"Svcs={m['pillar_services']}")
        if m.get("pillar_food"):
            indicators.append(f"Food={m['pillar_food']}")
        if m.get("pillar_health"):
            indicators.append(f"Hlth={m['pillar_health']}")
        if m.get("pillar_infrastructure"):
            indicators.append(f"Infra={m['pillar_infrastructure']}")
        ind_str = ", ".join(indicators) if indicators else "\u2014"

        _add_table_row(table, [
            m["province"], m["ward_name"],
            f"Phase {m['phase']}", _fmt_num(m["population"]),
            m.get("confidence", ""),
            ind_str, "IDA Field",
        ], shading=IDA_GREEN)

    doc.add_paragraph()

    # SDR severity detail
    _heading(doc, "B.2 SDR-Derived Severity (Gap Provinces)", level=2)

    doc.add_paragraph(
        "For provinces without IDA data, severity is estimated from SDR "
        "indicators. These are interim estimates and will be replaced once "
        "IDA field assessment is completed in these areas."
    )
    doc.add_paragraph(
        "Primary SDR source: OCHA PHT Situation Report No. 02, 24 April 2026."
    )

    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Province", "Est. Phase", f"Pop {PROJECTION_YEAR}", "Est. Affected",
        "Confidence", "Key SDR Indicators", "Source"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    for prov, sdr in SDR_SEVERITY_ESTIMATES.items():
        prov_pop = get_province_pop(prov, 2026)
        est_affected = round(prov_pop * sdr["estimated_affected_pct"])
        indicators = sdr.get("sector_indicators", {})
        ind_parts = []
        for sector, detail in indicators.items():
            if "No specific" not in detail and "Not among" not in detail:
                ind_parts.append(f"{sector}: {detail[:50]}")
        ind_str = "; ".join(ind_parts[:2]) if ind_parts else "Limited data"

        _add_table_row(table, [
            prov,
            f"Phase {sdr['overall_phase']}",
            _fmt_num(prov_pop),
            _fmt_num(est_affected),
            sdr["confidence"],
            ind_str,
            "SDR (PHT Sitrep 02)",
        ], shading=GAP_YELLOW)

    doc.add_paragraph()

    # SDR justification
    _heading(doc, "B.3 SDR Severity Justification", level=2)

    for prov, sdr in SDR_SEVERITY_ESTIMATES.items():
        _heading(doc, f"{prov} Province \u2014 {sdr['severity_label']}", level=3)
        doc.add_paragraph(sdr["justification"])
        doc.add_paragraph(f"Confidence: {sdr['confidence']}")
        doc.add_paragraph("Sector indicators:")
        for sector, detail in sdr.get("sector_indicators", {}).items():
            doc.add_paragraph(f"{sector.title()}: {detail}", style="List Bullet")

    # ══════════════════════════════════════════════════════════════════
    # ANNEX C: SDR Key Figures (PHT Sitrep 02)
    # ══════════════════════════════════════════════════════════════════
    doc.add_page_break()
    _heading(doc, "Annex C \u2014 SDR Key Figures (PHT Sitrep 02, 24 Apr 2026)", level=1)

    doc.add_paragraph(
        "Key humanitarian indicators from the most recent OCHA Pacific "
        "Humanitarian Team Situation Report (No. 02, as of 24 April 2026):"
    )

    pht = SDR_FIGURES.get("OCHA PHT Sitrep 02 (24 Apr)", {})
    indicators = [
        ("Estimated affected population", f"{_fmt_num(pht.get('total_affected', 0))}"),
        ("Provinces under State of Disaster", pht.get("provinces_state_of_disaster", "")),
        ("Evacuation centres established", f"{pht.get('evacuation_centers', 0)}"),
        ("People requiring shelter", f"{_fmt_num(pht.get('shelter_need', 0))}"),
        ("Communities impacted (Western)", f"{pht.get('communities_impacted_western', 0)}"),
        ("Health facilities damaged", f"{pht.get('health_facilities_damaged', 0)}"),
        ("Schools damaged", f"{pht.get('schools_damaged', 0)}"),
        ("Schools severely damaged", f"{pht.get('schools_severely_damaged', 0)}"),
        ("Students affected", f"{_fmt_num(pht.get('learners_affected', 0))}"),
        ("Learners out of school", f"{_fmt_num(pht.get('learners_out_of_school', 0))}"),
        ("Pregnant women affected", f"{_fmt_num(pht.get('pregnant_women_affected', 0))}"),
        ("Household toilets damaged", f"{_fmt_num(pht.get('hh_toilets_damaged', 0))}"),
        ("Displaced persons recorded (IOM)", f"{pht.get('displaced_iom_recorded', 0)}"),
    ]

    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    hdr[0].text = "Indicator"
    hdr[1].text = "Value"
    _style_header_row(table)

    for ind, val in indicators:
        _add_table_row(table, [ind, val])

    doc.add_paragraph()

    # Sector highlights
    _heading(doc, "C.1 Sector Highlights", level=2)

    sectors = [
        ("Shelter/Displacement",
         "260 evacuation centres across Western Province. ~31,000 people need "
         "immediate shelter support. IOM recorded 844 displaced persons in 7 "
         "communities including 69 with medical needs, 53 elderly, 17 with "
         "disabilities, 10 pregnant women."),
        ("Health",
         "21 health facilities damaged or non-functional. Sasamunga Hospital "
         "~95% damaged. Provincial Hospital and 9 clinics damaged in Western. "
         "3,640 pregnant women affected; 180 requiring emergency C-sections. "
         "Tumbi destroyed; Ughele, Vonunu, Nila, Kongupoana, Baniata with "
         "roof/solar/cold chain damage."),
        ("WASH",
         "WASH systems heavily damaged: groundwater contamination, saltwater "
         "intrusion, sanitation failures. ~1,500 HH toilets damaged across "
         "Vella Lavella, Kolombangara, Simbo, Ranongga. Rising diarrhoea, "
         "malaria, ILI, conjunctivitis cases."),
        ("Education",
         "79 schools across Western, Choiseul, Guadalcanal affected: 35 minor, "
         "31 moderate, 13 major damage. ~15,800 students disrupted; 13,330 "
         "learners (49% girls) out of school."),
        ("Protection",
         "~31,900 need temporary shelter (38% of affected). Increased GBV risk. "
         "~15,000 adolescent girls in Western/Choiseul vulnerable."),
    ]

    for sector, detail in sectors:
        doc.add_paragraph(f"{sector}:", style="List Bullet")
        doc.add_paragraph(f"  {detail}")

    # ── Data Sources ──
    _heading(doc, "Data Sources", level=2)
    sources = [
        "IDA Field Assessment (KoboToolbox) \u2014 1,323 community records, 20 wards, 3 provinces",
        "IDA Severity Derivation (maila_severity.csv) \u2014 Ward-level phase classification",
        "COD-AB Administrative Boundaries (HDX) \u2014 Province/Constituency/Ward P-codes",
        "2019 Population and Housing Census (SINSO) \u2014 Province-level population",
        "OCHA PHT Situation Report No. 02, 24 April 2026 \u2014 Primary SDR source",
        "OCHA PHT Situation Report No. 01, 17 April 2026",
        "UNFPA Response Plan, 16 April 2026",
        "NEOC Situation Report 05, 15 April 2026",
        "IFRC DREF Operation MDRSB007, 22 April 2026",
        "TC Maila event: Cat 4, peak 231 km/h, 4\u201311 April 2026",
        "GLIDE: TC-2026-000051-SLB",
    ]
    for s in sources:
        doc.add_paragraph(s, style="List Bullet")

    # ── Footer ──
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run(
        "This document was auto-generated from IDA severity data and SDR "
        "sources. SDR-derived estimates are interim and will be replaced "
        "with IDA field data when available. Figures should be validated "
        "before external use."
    )
    run.font.size = Pt(8)
    run.font.color.rgb = GREY
    run.font.italic = True
    run.font.name = FONT_NAME

    doc.save(str(out))
    print(f"  Word: {out}")
    return out
