"""Export affected population methodology and results to a styled Word document.

Produces an OCHA-branded document with:
  - Methodology overview
  - Scenario descriptions and fractions
  - Summary comparison table
  - Per-scenario detail tables
  - Recommendation / bottom-line section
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

# ── Paths ──

_CEST = timezone(timedelta(hours=2))
_NOW = datetime.now(_CEST)
_TS = _NOW.strftime("%d%m%Y-%Hh%MCEST")

OUT_DIR = BASE / "output" / "sinlaku-fsm" / "aff-pop"
DOCX_OUT = OUT_DIR / f"Affected_Population_Methodology_{_TS}.docx"

# ── OCHA branding ──

OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK_BLUE = RGBColor(0x2F, 0x54, 0x96)
LIGHT_BLUE_BG = "D6EAF8"
PHASE_COLORS = {
    4: "FF8A65", 3: "FFB74D", 2: "FFF9C4", 1: "C8E6C9",
}

FONT_NAME = "Roboto"
FONT_FALLBACK = "Calibri"


def _set_rfonts(rpr, font_name):
    """Set w:rFonts on an rPr element, covering all four font slots."""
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
    """Set document-level default font in styles.xml docDefaults."""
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
    """Configure a Word style to match IDA report formatting."""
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
    """Configure all document styles to match IDA report OCHA branding."""
    _set_doc_defaults(doc, FONT_NAME, Pt(11))
    _configure_style(doc.styles["Normal"], FONT_NAME, Pt(11), color=BLACK,
                     space_before=Pt(0), space_after=Pt(6))
    for level, size in ((1, Pt(18)), (2, Pt(16)), (3, Pt(14))):
        _configure_style(doc.styles[f"Heading {level}"], FONT_NAME, size,
                         bold=True, color=OCHA_BLUE,
                         space_before=Pt(12), space_after=Pt(6))
    _configure_style(doc.styles["List Bullet"], FONT_NAME, Pt(11), color=BLACK,
                     space_before=Pt(0), space_after=Pt(3))
    # Caption style
    if "SA Caption" not in [s.name for s in doc.styles]:
        cap = doc.styles.add_style("SA Caption", WD_STYLE_TYPE.PARAGRAPH)
        cap.base_style = doc.styles["Normal"]
    else:
        cap = doc.styles["SA Caption"]
    _configure_style(cap, FONT_NAME, Pt(9), italic=True, color=GREY,
                     space_before=Pt(2), space_after=Pt(12))


def _set_cell_borders(cell, color="D9D9D9"):
    """Add thin borders to a table cell."""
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
    """Set cell background shading."""
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color_hex)
    shading.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shading)


def _fmt_num(n):
    """Format number with thousands separator."""
    if isinstance(n, float):
        return f"{n:,.0f}"
    return f"{n:,}"


def _fmt_pct(v):
    """Format a 0-1 fraction as percentage string."""
    if v is None:
        return "N/A"
    return f"{v * 100:.0f}%"


def _add_table_row(table, values, bold=False, shading=None):
    """Append a row to a docx table with formatted values."""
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
    """Style the first row as a dark header with OCHA-blue background."""
    for cell in table.rows[0].cells:
        _set_cell_shading(cell, "2F5496")
        _set_cell_borders(cell, "2F5496")
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.color.rgb = WHITE
                run.font.bold = True
                run.font.size = Pt(9)
                run.font.name = FONT_NAME


def export_docx(results, out_path=None):
    """Export methodology document with scenario comparison.

    Args:
        results: dict from compute_all_scenarios
        out_path: optional output path; defaults to DOCX_OUT

    Returns:
        Path to written file
    """
    out = Path(out_path) if out_path else DOCX_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # ── Apply IDA-report OCHA styles ──
    _setup_styles(doc)

    # ── Title ──
    p = doc.add_heading("Affected Population Estimation — Scenario Analysis", level=1)
    for run in p.runs:
        run.font.color.rgb = OCHA_BLUE
        run.font.name = FONT_NAME

    p = doc.add_paragraph()
    run = p.add_run(f"Generated: {_NOW.strftime('%d %B %Y %H:%M CEST')}")
    run.font.size = Pt(9)
    run.font.color.rgb = GREY
    run.font.italic = True
    run.font.name = FONT_NAME

    first_key = SCENARIO_ORDER[0]
    total_pop = results[first_key]["total_pop"]

    # ── 1. Context ──
    h = doc.add_heading("1. Context", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    doc.add_paragraph(
        f"This document presents the methodology and results of scenario-based "
        f"affected population estimation for Typhoon Sinlaku (Chuuk State, FSM). "
        f"Estimates are derived from IDA severity classifications covering all "
        f"40 municipalities with a total estimated population of {_fmt_num(total_pop)} "
        f"(2024 projection from COD-PS FSM). "
        f"The 2023 FSM Census (stats.gov.fm) total of 33,885 is included for comparison."
    )
    doc.add_paragraph(
        f"The official affected figure of 34,000 (CDEOC / IFRC Field Report #2, "
        f"19 April 2026) was produced 2 days after landfall when outer-island "
        f"communication was still disrupted. With complete IDA coverage now available, "
        f"this analysis tests whether that figure holds under multiple methodological "
        f"scenarios and proposes a data-driven range."
    )

    # ── 2. Methodology ──
    h = doc.add_heading("2. Methodology", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    doc.add_paragraph(
        "Each scenario assigns an \"impact fraction\" to each IDA severity phase, "
        "representing the estimated share of the population in that phase that is "
        "considered humanitarian-affected. The affected population for each "
        "municipality is: population × impact fraction for its phase."
    )
    doc.add_paragraph(
        "Two minimum thresholds based on directly observed impacts are "
        "applied across all scenarios:"
    )
    doc.add_paragraph(
        "Directly affected (housing damage): the affected count for any "
        "municipality is never less than the number of people whose houses "
        "were damaged or destroyed (minor + major + destroyed) according to "
        "direct IDA field-assessment data.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "Directly affected (displacement): the affected count is never less "
        "than the number of people reported as displaced in the IDA. This "
        "captures cases where people were displaced but housing damage counts "
        "were not recorded (e.g. evacuation due to flooding or storm surge).",
        style="List Bullet"
    )
    doc.add_paragraph(
        "The effective minimum for each municipality is the higher of these "
        "two directly observed figures. This ensures that directly affected "
        "populations are always counted, even in low-severity-phase "
        "municipalities where the severity fraction alone would produce a "
        "lower figure."
    )
    doc.add_paragraph(
        "The Severity + Damage scenario additionally adjusts fractions using "
        "IDA-reported housing damage pillar scores and, where available, "
        "satellite imagery damage rates from Copernicus EMS (EMSR872) and "
        "WFP/Vantor AI zero-shot analysis. This triangulation grounds the "
        "estimate in observed physical damage rather than assumed percentages."
    )
    doc.add_paragraph(
        "The Worst Case scenario represents the maximum planning envelope, "
        "counting all Phase 3 and 4 populations at 100% with high inclusion "
        "rates for Phase 2 (75%) and Phase 1 (25%)."
    )

    # ── 3. Scenario Definitions ──
    h = doc.add_heading("3. Scenario Definitions", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    # Fractions table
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

    doc.add_paragraph()  # spacing

    # Per-scenario detail paragraphs
    for idx, sname in enumerate(SCENARIO_ORDER):
        sc = SCENARIOS[sname]
        h3 = doc.add_heading(f"3.{idx+1} {sname}", level=3)
        for run in h3.runs:
            run.font.color.rgb = OCHA_BLUE
        doc.add_paragraph(sc["description"])

    # ── 4. Results Summary ──
    h = doc.add_heading("4. Results Summary", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Scenario", "Estimated Affected", "% of Total",
                              "vs Official (34K)", "Role"]):
        hdr[i].text = txt
    _style_header_row(table)

    official = 34000
    recs = {
        "Severity – Lower Bound": "Lower bound",
        "Severity – Central": "Central estimate",
        "Severity – Upper Bound": "Recommended estimate",
        "Severity + Damage": "Damage-triangulated reference",
        "Worst Case": "Maximum planning envelope",
    }

    for sname in SCENARIO_ORDER:
        res = results[sname]
        diff = res["affected_total"] - official
        sign = "+" if diff >= 0 else ""
        _add_table_row(table, [
            sname,
            _fmt_num(res["affected_total"]),
            _fmt_pct(res["affected_total"] / res["total_pop"]),
            f"{sign}{_fmt_num(diff)} ({sign}{diff/official*100:.0f}%)",
            recs.get(sname, ""),
        ])

    # Official row
    _add_table_row(
        table,
        ["Official (CDEOC/IFRC)", "34,000",
         _fmt_pct(34000 / total_pop), "baseline", "Retain as reference"],
        bold=True, shading="E8E8E8",
    )

    doc.add_paragraph()

    # ── 5. Population by Phase ──
    h = doc.add_heading("5. Population by Severity Phase", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate(["Phase", "Municipalities", "Population", "% of Total"]):
        hdr[i].text = txt
    _style_header_row(table)

    phase_totals = results[first_key]["phase_totals"]
    for ph in sorted(phase_totals.keys(), reverse=True):
        pt = phase_totals[ph]
        row = _add_table_row(table, [
            f"Phase {ph}", str(pt["count"]),
            _fmt_num(pt["pop"]), _fmt_pct(pt["pop"] / total_pop),
        ])
        if ph in PHASE_COLORS:
            for cell in row.cells:
                _set_cell_shading(cell, PHASE_COLORS[ph])

    _add_table_row(table, ["Total", "40", _fmt_num(total_pop), "100%"], bold=True)

    # ── 6. Severity + Damage Methodology Detail ──
    h = doc.add_heading("6. Severity + Damage Scenario — Technical Detail", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    doc.add_paragraph(
        "The Severity + Damage scenario uses a two-step approach:"
    )
    doc.add_paragraph(
        "Step 1: All Phase 2, 3, and 4 municipalities are included "
        "(full population is the starting baseline for those phases).",
        style="List Bullet"
    )
    doc.add_paragraph(
        "Step 2: Each municipality's affected fraction is adjusted by a "
        "damage factor derived from: (a) the IDA Housing pillar score "
        "(mapped to 15%–100%), and (b) satellite damage rates from "
        "Copernicus EMS and/or WFP/Vantor AI where available. When "
        "satellite data exists, the final fraction is the average of "
        "the IDA-derived and satellite-derived rates.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "IDA Housing pillar mapping: Score 5 → 100%, Score 4 → 85%, "
        "Score 3 → 60%, Score 2 → 35%, Score 1 → 15%."
    )

    # Damage-aligned municipality table (top 15)
    h3 = doc.add_heading("6.1 Municipality-Level Detail (Top 15 by Affected)", level=3)
    for run in h3.runs:
        run.font.color.rgb = OCHA_BLUE

    da_key = "Severity + Damage"
    da_res = results[da_key]
    table = doc.add_table(rows=1, cols=10)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, txt in enumerate([
        "Municipality", "Phase", "Population", "Fraction",
        "Affected", "Displaced", "Hsg Dmg Pop", "Houses Dmg",
        "Copernicus Rate", "WFP Rate"
    ]):
        hdr[i].text = txt
    _style_header_row(table)

    for m in da_res["municipalities"][:15]:
        cop = _fmt_pct(m["cop_damage_rate"]) if m.get("cop_damage_rate") is not None else "—"
        wfp = _fmt_pct(m["wfp_damage_rate"]) if m.get("wfp_damage_rate") is not None else "—"
        floor_marker = ""
        if m.get("floor_applied"):
            floor_marker = " ▲" if m.get("floor_type") == "housing" else " ▼"
        row = _add_table_row(table, [
            m["adm2_name"], str(m["phase"]), _fmt_num(m["population"]),
            _fmt_pct(m["fraction_applied"]),
            _fmt_num(m["affected"]) + floor_marker,
            _fmt_num(m.get("displaced_pop", 0)),
            _fmt_num(m.get("housing_damage_pop", 0)),
            _fmt_num(m.get("h_damaged", 0)),
            cop, wfp,
        ])
        if m["phase"] in PHASE_COLORS:
            for cell in row.cells:
                _set_cell_shading(cell, PHASE_COLORS[m["phase"]])

    p = doc.add_paragraph()
    run = p.add_run(
        "▲ = directly affected threshold applied (housing damage); "
        "▼ = directly affected threshold applied (displacement)."
    )
    run.font.size = Pt(8)
    run.font.italic = True
    run.font.color.rgb = GREY
    run.font.name = FONT_NAME

    # ── 6.2 Directly Affected Minimum Thresholds ──
    h3 = doc.add_heading("6.2 Minimum Thresholds — Directly Affected Populations", level=3)
    for run in h3.runs:
        run.font.color.rgb = OCHA_BLUE

    doc.add_paragraph(
        "Across all scenarios, two minimum thresholds based on directly "
        "observed impacts are applied:"
    )
    doc.add_paragraph(
        "Directly affected (housing damage): affected ≥ (houses with minor + "
        "major + destroyed damage) × average household size (IDA-reported "
        "population ÷ households).",
        style="List Bullet"
    )
    doc.add_paragraph(
        "Directly affected (displacement): affected ≥ number of people "
        "reported as displaced in the IDA. This captures displacement due to "
        "flooding, storm surge, or other hazards even where housing structural "
        "damage was not recorded.",
        style="List Bullet"
    )
    doc.add_paragraph(
        "The effective minimum for each municipality is the higher of the "
        "housing damage and displacement figures, capped at the "
        "municipality’s total population."
    )

    # Count how many munis had each floor type applied per scenario
    floor_summary = []
    for sname in SCENARIO_ORDER:
        res = results[sname]
        n_housing = sum(1 for m in res["municipalities"]
                        if m.get("floor_applied") and m.get("floor_type") == "housing")
        n_displaced = sum(1 for m in res["municipalities"]
                          if m.get("floor_applied") and m.get("floor_type") == "displaced")
        n_total = n_housing + n_displaced
        if n_total:
            parts = []
            if n_housing:
                parts.append(f"{n_housing} housing")
            if n_displaced:
                parts.append(f"{n_displaced} displaced")
            floor_summary.append(f"{sname}: {n_total} municipalities ({', '.join(parts)})")
    if floor_summary:
        doc.add_paragraph(
            "Municipalities where a minimum threshold raised the affected count:"
        )
        for line in floor_summary:
            doc.add_paragraph(line, style="List Bullet")

    # ── 7. Recommendation ──
    h = doc.add_heading("7. Recommendation", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    lower = results["Severity – Lower Bound"]["affected_total"]
    central = results["Severity – Central"]["affected_total"]
    upper = results["Severity – Upper Bound"]["affected_total"]
    damage = results["Severity + Damage"]["affected_total"]
    worst = results["Worst Case"]["affected_total"]

    doc.add_paragraph(
        "Based on this analysis, we recommend reporting the affected population "
        "as a range:"
    )

    bounds = [
        (f"Severity – Lower Bound: ~{_fmt_num(lower)}", None),
        (f"Severity – Central: ~{_fmt_num(central)}", None),
        (f"Severity – Upper Bound (recommended): ~{_fmt_num(upper)}", RGBColor(0xC0, 0x00, 0x00)),
        (f"Severity + Damage (triangulated): ~{_fmt_num(damage)}", None),
        (f"Worst Case (planning envelope): ~{_fmt_num(worst)}", None),
    ]
    for text, color in bounds:
        p = doc.add_paragraph()
        run = p.add_run(f"  {text}")
        run.font.bold = True
        run.font.name = FONT_NAME
        if color:
            run.font.color.rgb = color

    doc.add_paragraph()
    doc.add_paragraph(
        f"The official 34,000 figure falls at the conservative end of the "
        f"IDA-derived range, consistent with its early production date before "
        f"outer-island data was available. The Severity + Damage scenario provides "
        f"an independent cross-check grounded in satellite imagery and field-reported "
        f"housing damage. The Worst Case scenario (~{_fmt_num(worst)}, "
        f"{worst/total_pop*100:.0f}% of total population) provides the maximum "
        f"planning envelope for contingency purposes."
    )

    # ── 8. Data Sources ──
    h = doc.add_heading("8. Data Sources", level=2)
    for run in h.runs:
        run.font.color.rgb = OCHA_BLUE

    sources = [
        "IDA Field Assessment — KoBo survey, 40/40 Chuuk municipalities",
        "CDEOC / IFRC Field Report #2 (19 April 2026) — Official 34,000 figure",
        "Copernicus EMS EMSR872 — Satellite-detected building damage",
        "WFP/Vantor AI — Zero-shot 30cm satellite damage classification",
        "COD-PS FSM (HDX) — Population estimates (2024 projection); 2023 Census (stats.gov.fm) for comparison",
        "IDA Severity Policy (ida_severity_policy.json) — Pillar weights and thresholds",
    ]
    for s in sources:
        doc.add_paragraph(s, style="List Bullet")

    # ── Footer note ──
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run(
        "This document was auto-generated from IDA severity data "
        "(chuuk_severity.csv). Figures should be validated before external use."
    )
    run.font.size = Pt(8)
    run.font.color.rgb = GREY
    run.font.italic = True
    run.font.name = FONT_NAME

    doc.save(str(out))
    print(f"  Word: {out}")
    return out
