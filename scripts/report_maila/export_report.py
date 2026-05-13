"""DOCX export — render Maila analytical report as styled Word document.

Uses OCHA branding (Roboto, OCHA blue headings, minimalist tables).
Adapted for Solomon Islands context: ward/constituency/province hierarchy,
6 SLB-adapted pillars, cover page, TOC, page numbers, embedded maps.
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

from .core import (
    FONT_PRIMARY, FONT_FALLBACK, SEVERITY_COLORS, SEVERITY_LABELS,
    SEVERITY_SHORT, SEVERITY_SCALE, ALL_PHASES,
    PILLAR_NAMES, TIMESTAMP, DATE_LABEL, fmt_num,
)

# ── Colour constants ──

OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BLUE_BG = "D6EAF8"
PHASE_BG = {
    5: "C80000", 4: "F4811F", 3: "FFF67A", 2: "A4C639", 1: "C6E0B4",
}
PHASE_FG = {
    5: RGBColor(0xFF, 0xFF, 0xFF),
    4: RGBColor(0xFF, 0xFF, 0xFF),
    3: RGBColor(0, 0, 0),
    2: RGBColor(0, 0, 0),
    1: RGBColor(0, 0, 0),
}


# ── XML helpers ──

def _set_rfonts(rpr, font_name):
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]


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


def _configure_style(style, font_name, size, bold=False, italic=False,
                     color=None, space_before=None, space_after=None,
                     alignment=None):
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
    if alignment is not None:
        style.paragraph_format.alignment = alignment
    rpr = style.element.get_or_add_rPr()
    _set_rfonts(rpr, font_name)


def _set_doc_defaults(doc, font_name, size):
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
    sz = rpr.find(qn("w:sz"))
    if sz is None:
        sz = OxmlElement("w:sz")
        rpr.append(sz)
    sz.set(qn("w:val"), str(int(size.pt * 2)))
    sz_cs = rpr.find(qn("w:szCs"))
    if sz_cs is None:
        sz_cs = OxmlElement("w:szCs")
        rpr.append(sz_cs)
    sz_cs.set(qn("w:val"), str(int(size.pt * 2)))


# ── Style setup ──

def _setup_styles(doc):
    _set_doc_defaults(doc, FONT_PRIMARY, Pt(10))

    _configure_style(doc.styles["Normal"], FONT_PRIMARY, Pt(10),
                     color=BLACK, space_before=Pt(0), space_after=Pt(4))

    _configure_style(doc.styles["Heading 1"],
                     FONT_PRIMARY, Pt(22), bold=True, color=OCHA_BLUE,
                     space_before=Pt(24), space_after=Pt(8))

    _configure_style(doc.styles["Heading 2"],
                     FONT_PRIMARY, Pt(16), bold=True, color=OCHA_BLUE,
                     space_before=Pt(18), space_after=Pt(6))

    _configure_style(doc.styles["Heading 3"],
                     FONT_PRIMARY, Pt(13), bold=True, color=OCHA_BLUE,
                     space_before=Pt(12), space_after=Pt(4))

    if "Heading 4" in [s.name for s in doc.styles]:
        h4 = doc.styles["Heading 4"]
    else:
        h4 = doc.styles.add_style("Heading 4", WD_STYLE_TYPE.PARAGRAPH)
        h4.base_style = doc.styles["Normal"]
    _configure_style(h4, FONT_PRIMARY, Pt(11), bold=True, color=OCHA_BLUE,
                     space_before=Pt(10), space_after=Pt(4))

    _configure_style(doc.styles["List Bullet"], FONT_PRIMARY, Pt(10),
                     color=BLACK, space_before=Pt(1), space_after=Pt(2))

    for name in ("SA Caption", "SA Source Note"):
        if name not in [s.name for s in doc.styles]:
            s = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = doc.styles["Normal"]
        else:
            s = doc.styles[name]
        _configure_style(s, FONT_PRIMARY, Pt(8), italic=True, color=GREY,
                         space_before=Pt(2), space_after=Pt(6),
                         alignment=WD_ALIGN_PARAGRAPH.CENTER)

    if "SA Subtitle" not in [s.name for s in doc.styles]:
        sub = doc.styles.add_style("SA Subtitle", WD_STYLE_TYPE.PARAGRAPH)
        sub.base_style = doc.styles["Normal"]
    else:
        sub = doc.styles["SA Subtitle"]
    _configure_style(sub, FONT_PRIMARY, Pt(10), italic=False, color=GREY,
                     space_before=Pt(0), space_after=Pt(2))

    # TOC Heading style
    if "TOC Heading" not in [s.name for s in doc.styles]:
        toc_h = doc.styles.add_style("TOC Heading", WD_STYLE_TYPE.PARAGRAPH)
        toc_h.base_style = doc.styles["Normal"]
    else:
        toc_h = doc.styles["TOC Heading"]
    _configure_style(toc_h, FONT_PRIMARY, Pt(16), bold=True, color=OCHA_BLUE,
                     space_before=Pt(12), space_after=Pt(8))


# ── Cover page ──

def _add_cover_page(doc, event_name, territory, metadata):
    """Add a professional cover page with OCHA branding."""
    for _ in range(6):
        doc.add_paragraph()

    # Title
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_p.add_run("Analytical Report")
    run.font.size = Pt(32)
    run.font.bold = True
    run.font.color.rgb = OCHA_BLUE
    run.font.name = FONT_PRIMARY
    _set_rfonts(run._element.get_or_add_rPr(), FONT_PRIMARY)

    # Event name
    ev_p = doc.add_paragraph()
    ev_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = ev_p.add_run(event_name)
    run.font.size = Pt(26)
    run.font.bold = True
    run.font.color.rgb = BLACK
    run.font.name = FONT_PRIMARY
    _set_rfonts(run._element.get_or_add_rPr(), FONT_PRIMARY)

    # Subtitle
    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = sub_p.add_run("Initial Damage Assessment (IDA) Analysis")
    run.font.size = Pt(16)
    run.font.color.rgb = GREY
    run.font.name = FONT_PRIMARY
    _set_rfonts(run._element.get_or_add_rPr(), FONT_PRIMARY)

    doc.add_paragraph()
    _add_horizontal_rule(doc)
    doc.add_paragraph()

    # Metadata block
    meta_lines = [
        ("Territory:", territory),
        ("Data Collection Period:", metadata.get("collection_range", "N/A")),
        ("Analysis Date:", DATE_LABEL),
        ("Analysis by:", "OCHA HPCS/A&A Cell"),
        ("Analysis Type:", "Automated Analysis"),
        ("Primary Source:", "IDA Field Assessment (IOM/NDMO)"),
        ("Triangulation:", "AI Situation Analysis (SDR - A&A Cell)"),
        ("IDA Records:", metadata.get("total_records", "N/A")),
        ("Population Assessed:", metadata.get("total_population", "N/A")),
        ("Provinces Covered:", metadata.get("provinces", "N/A")),
    ]
    for label, value in meta_lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_l = p.add_run(f"{label} ")
        run_l.font.size = Pt(11)
        run_l.font.bold = True
        run_l.font.color.rgb = BLACK
        run_l.font.name = FONT_PRIMARY
        _set_rfonts(run_l._element.get_or_add_rPr(), FONT_PRIMARY)
        run_v = p.add_run(str(value))
        run_v.font.size = Pt(11)
        run_v.font.color.rgb = GREY
        run_v.font.name = FONT_PRIMARY
        _set_rfonts(run_v._element.get_or_add_rPr(), FONT_PRIMARY)

    doc.add_page_break()


# ── Table of Contents ──

_TOC_ENTRIES = [
    (2, "1. Data Collection Overview"),
    (2, "2. Event Context"),
    (2, "3. Severity Overview"),
    (3, "3.1 Affected Population Estimate"),
    (3, "3.2 Severity by Admin Level"),
    (2, "4. Geographic Analysis"),
    (3, "4.1 Analysis by Province"),
    (3, "4.2 Analysis by Constituency"),
    (3, "4.3 Ward Detail"),
    (2, "5. Sectoral Analysis"),
    (3, "5.1 Housing Damage"),
    (3, "5.2 Services Access"),
    (3, "5.3 Food Security"),
    (3, "5.4 Health & Casualties"),
    (3, "5.5 Infrastructure"),
    (3, "5.6 Mortality"),
    (3, "5.7 Cross-Pillar Severity Heatmap"),
    (2, "6. Maps"),
    (2, "7. Methodology"),
]


def _add_toc(doc):
    """Insert a Table of Contents with pre-populated entries and Word field."""
    p = doc.add_paragraph(style="TOC Heading")
    p.add_run("Table of Contents")

    for level, title in _TOC_ENTRIES:
        toc_p = doc.add_paragraph()
        indent = Cm(0) if level == 2 else Cm(0.8)
        toc_p.paragraph_format.left_indent = indent
        toc_p.paragraph_format.space_before = Pt(2)
        toc_p.paragraph_format.space_after = Pt(2)

        run = toc_p.add_run(title)
        if level == 2:
            run.font.size = Pt(11)
            run.font.bold = True
            run.font.color.rgb = OCHA_BLUE
        else:
            run.font.size = Pt(10)
            run.font.bold = False
            run.font.color.rgb = BLACK
        run.font.name = FONT_PRIMARY
        _set_rfonts(run._element.get_or_add_rPr(), FONT_PRIMARY)

    # Word TOC field code for auto-page-numbers
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(0)
    run = p2.add_run()
    fld_char_begin = OxmlElement("w:fldChar")
    fld_char_begin.set(qn("w:fldCharType"), "begin")
    fld_char_begin.set(qn("w:dirty"), "true")
    run._element.append(fld_char_begin)

    run2 = p2.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    run2._element.append(instr)

    run3 = p2.add_run()
    fld_char_separate = OxmlElement("w:fldChar")
    fld_char_separate.set(qn("w:fldCharType"), "separate")
    run3._element.append(fld_char_separate)

    run5 = p2.add_run()
    fld_char_end = OxmlElement("w:fldChar")
    fld_char_end.set(qn("w:fldCharType"), "end")
    run5._element.append(fld_char_end)

    # Auto-update fields on open
    settings = doc.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")

    doc.add_page_break()


# ── Page numbers in footer ──

def _add_page_numbers(doc):
    """Add 'Page X of Y' to the footer of all sections."""
    for section in doc.sections:
        footer = section.footer
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)

        run1 = p.add_run("Page ")
        run1.font.size = Pt(8)
        run1.font.color.rgb = GREY
        run1.font.name = FONT_PRIMARY

        run2 = p.add_run()
        fld_begin = OxmlElement("w:fldChar")
        fld_begin.set(qn("w:fldCharType"), "begin")
        run2._element.append(fld_begin)

        run3 = p.add_run()
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = " PAGE "
        run3._element.append(instr)

        run4 = p.add_run()
        fld_sep = OxmlElement("w:fldChar")
        fld_sep.set(qn("w:fldCharType"), "separate")
        run4._element.append(fld_sep)

        run5 = p.add_run("1")
        run5.font.size = Pt(8)
        run5.font.color.rgb = GREY

        run6 = p.add_run()
        fld_end = OxmlElement("w:fldChar")
        fld_end.set(qn("w:fldCharType"), "end")
        run6._element.append(fld_end)

        run7 = p.add_run(" of ")
        run7.font.size = Pt(8)
        run7.font.color.rgb = GREY
        run7.font.name = FONT_PRIMARY

        run8 = p.add_run()
        fld_begin2 = OxmlElement("w:fldChar")
        fld_begin2.set(qn("w:fldCharType"), "begin")
        run8._element.append(fld_begin2)

        run9 = p.add_run()
        instr2 = OxmlElement("w:instrText")
        instr2.set(qn("xml:space"), "preserve")
        instr2.text = " NUMPAGES "
        run9._element.append(instr2)

        run10 = p.add_run()
        fld_sep2 = OxmlElement("w:fldChar")
        fld_sep2.set(qn("w:fldCharType"), "separate")
        run10._element.append(fld_sep2)

        run11 = p.add_run("1")
        run11.font.size = Pt(8)
        run11.font.color.rgb = GREY

        run12 = p.add_run()
        fld_end2 = OxmlElement("w:fldChar")
        fld_end2.set(qn("w:fldCharType"), "end")
        run12._element.append(fld_end2)


# ── Table builder ──

def _add_table(doc, headers, rows, col_widths=None, phase_col=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    for ci, h in enumerate(headers):
        cell = table.rows[0].cells[ci]
        cell.text = h
        _set_cell_shading(cell, "2F5496")
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            for run in p.runs:
                run.font.bold = True
                run.font.size = Pt(9)
                run.font.color.rgb = WHITE
                run.font.name = FONT_PRIMARY

    for ri, row_data in enumerate(rows):
        for ci, val in enumerate(row_data):
            cell = table.rows[ri + 1].cells[ci]
            cell.text = str(val) if val is not None else "–"
            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.size = Pt(9)
                    run.font.name = FONT_PRIMARY

            if phase_col is not None and ci == phase_col:
                phase = val if isinstance(val, int) else 0
                if phase in PHASE_BG:
                    _set_cell_shading(cell, PHASE_BG[phase])
                    for p in cell.paragraphs:
                        for run in p.runs:
                            run.font.color.rgb = PHASE_FG.get(phase, BLACK)
                            run.font.bold = True

    _set_table_borders(table)

    if col_widths:
        for ci, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[ci].width = w

    return table


# ── Image insert ──

def _add_image(doc, image_path, caption="", width=Inches(6.0)):
    if image_path and Path(image_path).exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(str(image_path), width=width)
        if caption:
            cap = doc.add_paragraph(style="SA Caption")
            cap.add_run(caption)
    else:
        p = doc.add_paragraph(style="SA Source Note")
        p.add_run(f"[Chart not generated: {image_path}]")


# ── Narrative helpers ──

def _add_narrative(doc, bullets):
    bold_re = re.compile(r'\*\*([^*]+)\*\*')
    for text in bullets:
        p = doc.add_paragraph(style="List Bullet")
        last_end = 0
        for m in bold_re.finditer(text):
            if m.start() > last_end:
                p.add_run(text[last_end:m.start()])
            run = p.add_run(m.group(1))
            run.bold = True
            last_end = m.end()
        if last_end < len(text):
            p.add_run(text[last_end:])


def _add_horizontal_rule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    pPr = p._element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "009EDB")
    pBdr.append(bottom)
    pPr.append(pBdr)


# ── Table aggregation helper ──

def _agg_by(table, key_field, sum_fields, avg_fields=None, max_fields=None,
            count_field=None, phase_field="severity_phase",
            pop_field="pop_assessed"):
    from collections import defaultdict
    groups = defaultdict(list)
    for r in table:
        groups[r.get(key_field, "Unknown")].append(r)

    result = []
    for name, rows in sorted(groups.items()):
        agg = {key_field: name, count_field or "n_wards": len(rows)}

        for f in (sum_fields or []):
            agg[f] = sum(r.get(f, 0) for r in rows)

        for f in (avg_fields or []):
            vals = [r.get(f, 0) for r in rows if r.get(f, 0) > 0]
            agg[f] = round(sum(vals) / len(vals)) if vals else 0

        for f in (max_fields or []):
            vals = [r.get(f, 0) for r in rows]
            agg[f] = max(vals) if vals else 0

        phases = [r.get(phase_field, 0) for r in rows]
        max_phase = max(phases) if phases else 0
        weighted_sum = 0
        total_pop = 0
        for r in rows:
            ph = r.get(phase_field, 0)
            pop = r.get(pop_field, 0)
            if pop > 0:
                weighted_sum += ph * pop
                total_pop += pop
        if total_pop > 0:
            raw = weighted_sum / total_pop
        elif phases:
            raw = sum(phases) / len(phases)
        else:
            raw = 0
        agg["severity_phase"] = min(round(raw), max_phase) if max_phase else 0
        agg["severity_phase"] = max(agg["severity_phase"], 1) if phases else 0
        agg["severity_label"] = SEVERITY_SHORT.get(agg["severity_phase"], "")
        agg["max_phase"] = max_phase

        result.append(agg)

    return sorted(result, key=lambda x: -x["severity_phase"])


# ── Main document builder ──

def build_report(event_config, severity_rows, analyses, charts, sdr_context,
                 output_path, collection_summary=None, map_paths=None):
    """Build the complete Maila analytical report DOCX.

    Args:
        event_config: dict from events.json.
        severity_rows: list of severity row dicts (ward-level).
        analyses: dict of analysis results.
        charts: dict mapping chart_name -> Path to PNG.
        sdr_context: dict of SDR text snippets.
        output_path: Path for output DOCX.
        collection_summary: dict from build_collection_summary().
        map_paths: dict mapping map_name -> Path to PNG.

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

    event_name = event_config.get("name", "Disaster Event")
    territory = event_config.get("primary_territory", "")

    # Cover page metadata
    cover_meta = {
        "collection_range": (
            f"{collection_summary.get('date_min', '')} to "
            f"{collection_summary.get('date_max', '')}"
        ) if collection_summary else "N/A",
        "total_records": fmt_num(collection_summary.get("total_records", 0))
            if collection_summary else "N/A",
        "total_population": fmt_num(collection_summary.get("total_population", 0))
            if collection_summary else "N/A",
        "provinces": ", ".join(sorted(
            collection_summary.get("provinces", {}).keys()))
            if collection_summary else "N/A",
    }

    # ── Cover Page ──
    _add_cover_page(doc, event_name, f"Solomon Islands ({territory})",
                    cover_meta)

    # ── Table of Contents ──
    _add_toc(doc)

    # ── 1. Data Collection Overview ──
    doc.add_heading("1. Data Collection Overview", level=2)
    _write_data_collection(doc, collection_summary or {}, charts)

    # ── 2. Event Context ──
    doc.add_heading("2. Event Context", level=2)
    _write_event_context(doc, event_config, sdr_context)

    # ── 3. Severity Overview ──
    doc.add_heading("3. Severity Overview", level=2)
    _write_severity_overview(doc, severity_rows, charts)

    # ── 4. Geographic Analysis ──
    doc.add_heading("4. Geographic Analysis", level=2)
    _write_geographic_analysis(doc, analyses, charts)

    # ── 5. Sectoral Analysis ──
    doc.add_heading("5. Sectoral Analysis", level=2)
    _write_sectoral_analysis(doc, analyses, charts)

    # ── 6. Maps ──
    doc.add_heading("6. Maps", level=2)
    _write_maps_section(doc, map_paths or {})

    # ── 7. Questionnaire Comparison ──
    doc.add_heading("7. Questionnaire vs Analysis Comparison", level=2)
    _write_questionnaire_comparison(doc)

    # ── 8. Methodology ──
    doc.add_heading("8. Methodology", level=2)
    _write_methodology(doc)

    # ── Page numbers ──
    _add_page_numbers(doc)

    # ── Save ──
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


# ── Section writers ──

def _write_data_collection(doc, cs, charts=None):
    """Write data collection overview section."""
    if not cs:
        doc.add_paragraph("Data collection summary not available.")
        return

    total = cs.get("total_records", 0)
    date_min = cs.get("date_min", "")
    date_max = cs.get("date_max", "")
    n_wards = cs.get("total_wards", 0)
    n_prov = cs.get("total_provinces", 0)
    n_const = cs.get("total_constituencies", 0)

    p = doc.add_paragraph()
    run = p.add_run(f"{total} IDA field assessment records ")
    run.bold = True
    p.add_run(
        f"were collected between {date_min} and {date_max}, "
        f"covering {n_wards} wards across {n_const} constituencies "
        f"in {n_prov} provinces. "
        f"Total population assessed: {fmt_num(cs.get('total_population', 0))}; "
        f"households: {fmt_num(cs.get('total_households', 0))}; "
        f"houses surveyed: {fmt_num(cs.get('total_houses', 0))}."
    )

    # Timeline chart
    if charts and charts.get("records_timeline"):
        _add_image(doc, charts["records_timeline"],
                   "Figure: Data Collection Timeline (daily and cumulative)")

    # Records by ward chart
    if charts and charts.get("records_by_ward"):
        _add_image(doc, charts["records_by_ward"],
                   "Figure: Assessment Records by Ward")

    # Records by Province
    doc.add_heading("Records by Province", level=4)
    prov = cs.get("provinces", {})
    pdr = cs.get("province_date_ranges", {})
    headers = ["Province", "Records", "Date Range", "Days"]
    rows = []
    for pname, count in sorted(prov.items()):
        dr = pdr.get(pname, {})
        d_start = dr.get("start", "")
        d_end = dr.get("end", "")
        if d_start and d_end:
            from datetime import datetime as _dt
            try:
                days = (_dt.strptime(d_end, "%Y-%m-%d") -
                        _dt.strptime(d_start, "%Y-%m-%d")).days + 1
            except ValueError:
                days = "–"
            date_range = f"{d_start} to {d_end}"
        else:
            date_range = "–"
            days = "–"
        rows.append([pname, count, date_range, days])
    rows.append(["Total", total, f"{date_min} to {date_max}",
                 "–"])
    _add_table(doc, headers, rows)

    # Records by Constituency
    doc.add_heading("Records by Constituency", level=4)
    const = cs.get("constituencies", {})
    headers = ["Constituency", "Records"]
    rows = [[c, n] for c, n in sorted(const.items())]
    rows.append(["Total", total])
    _add_table(doc, headers, rows)

    # Records by Ward
    doc.add_heading("Records by Ward (Admin 3)", level=4)
    wd = cs.get("ward_details", [])
    headers = ["Ward", "Province", "Constituency", "Records",
               "Population", "Households", "Villages"]
    rows = []
    for w in sorted(wd, key=lambda x: x["ward"]):
        rows.append([
            w["ward"], w["province"], w["constituency"],
            w["records"], fmt_num(w["population"]),
            fmt_num(w["households"]), w["villages"],
        ])
    rows.append(["Total", "", "", total,
                 fmt_num(cs.get("total_population", 0)),
                 fmt_num(cs.get("total_households", 0)), ""])
    _add_table(doc, headers, rows)
    doc.add_paragraph()


def _write_event_context(doc, event_config, sdr_context):
    """Write event context section."""
    glide = event_config.get("glide", "")
    peak = event_config.get("peak_wind_kmh", "")
    cat = event_config.get("peak_category", "")
    start = event_config.get("date_start", "")
    end = event_config.get("date_end", "")

    headers = ["Parameter", "Value"]
    rows = [
        ["Event", f"{event_config.get('name', '')} ({glide})"],
        ["Peak Intensity", f"{peak} km/h ({cat})"],
        ["Active Period", f"{start} to {end}"],
        ["Affected Territories", ", ".join(event_config.get("affected_territories", []))],
        ["Primary Territory", "Solomon Islands"],
        ["Affected Provinces", "Choiseul, Western"],
    ]
    _add_table(doc, headers, rows)
    doc.add_paragraph()


def _write_severity_overview(doc, severity_rows, charts):
    """Write severity distribution overview."""
    if not severity_rows:
        doc.add_paragraph("No severity data available.")
        return

    from collections import Counter
    phase_counts = Counter(r["severity_phase"] for r in severity_rows)
    total_wards = len(severity_rows)
    total_pop = sum(r["population_assessed"] for r in severity_rows)

    p = doc.add_paragraph()
    run = p.add_run(f"Assessment covers {total_wards} wards ")
    run.bold = True
    p.add_run(f"with an assessed population of {fmt_num(total_pop)}.")

    # Wards by phase
    doc.add_heading("Wards by Severity Phase", level=4)
    headers = ["Phase", "Classification", "Wards", "% of Total"]
    rows = []
    for phase in ALL_PHASES:
        count = phase_counts.get(phase, 0)
        rows.append([
            phase,
            SEVERITY_LABELS.get(phase, f"Phase {phase}"),
            count,
            f"{count / total_wards * 100:.0f}%" if total_wards else "0%",
        ])
    _add_table(doc, headers, rows, phase_col=0)

    if charts.get("severity_distribution"):
        _add_image(doc, charts["severity_distribution"],
                   "Figure: Severity Phase Distribution")

    # Population by phase
    doc.add_heading("Population by Severity Phase", level=4)
    headers_pop = ["Phase", "Classification", "Population", "% of Total"]
    rows_pop = []
    for phase in ALL_PHASES:
        pop = sum(r["population_assessed"] for r in severity_rows
                  if r["severity_phase"] == phase)
        rows_pop.append([
            phase,
            SEVERITY_LABELS.get(phase, f"Phase {phase}"),
            fmt_num(pop),
            f"{pop / total_pop * 100:.0f}%" if total_pop else "0%",
        ])
    _add_table(doc, headers_pop, rows_pop, phase_col=0)

    # Population by ward chart
    if charts.get("population_by_ward"):
        _add_image(doc, charts["population_by_ward"],
                   "Figure: Population Assessed by Ward (coloured by severity)")

    # ── Admin-level severity aggregation ──
    _write_admin_severity_tables(doc, severity_rows)


def _write_admin_severity_tables(doc, severity_rows):
    """Write severity aggregation at Admin 0, 1, 2, 3 levels."""
    from collections import defaultdict

    total_pop = sum(r["population_assessed"] for r in severity_rows)

    # --- Admin 0: Country-level ---
    doc.add_heading("Severity by Admin Level 0 (Country)", level=4)
    max_phase = max(r["severity_phase"] for r in severity_rows) if severity_rows else 0
    weighted = sum(r["severity_phase"] * r["population_assessed"] for r in severity_rows)
    country_phase = min(round(weighted / total_pop), max_phase) if total_pop else 0
    country_phase = max(country_phase, 1) if severity_rows else 0

    headers = ["Country", "Wards", "Population", "Severity Phase"]
    rows = [[
        "Solomon Islands",
        len(severity_rows),
        fmt_num(total_pop),
        f"Phase {country_phase}",
    ]]
    _add_table(doc, headers, rows, phase_col=3)

    # --- Admin 1: Province-level ---
    doc.add_heading("Severity by Admin Level 1 (Province)", level=4)
    prov_groups = defaultdict(list)
    for r in severity_rows:
        prov_groups[r.get("province", "Unknown")].append(r)

    headers = ["Province", "Wards", "Population", "Severity Phase",
               "Phase Distribution"]
    rows = []
    for pname, prows in sorted(prov_groups.items(),
                                key=lambda x: -_weighted_phase(x[1])):
        phase = _weighted_phase(prows)
        dist = _phase_dist_str(prows)
        rows.append([
            pname, len(prows),
            fmt_num(sum(r["population_assessed"] for r in prows)),
            phase, dist,
        ])
    _add_table(doc, headers, rows, phase_col=3)

    # --- Admin 2: Constituency-level ---
    doc.add_heading("Severity by Admin Level 2 (Constituency)", level=4)
    const_groups = defaultdict(list)
    for r in severity_rows:
        const_groups[r.get("constituency", "Unknown")].append(r)

    headers = ["Constituency", "Province", "Wards", "Population",
               "Severity Phase", "Phase Distribution"]
    rows = []
    for cname, crows in sorted(const_groups.items(),
                                key=lambda x: -_weighted_phase(x[1])):
        prov_name = crows[0].get("province", "") if crows else ""
        phase = _weighted_phase(crows)
        dist = _phase_dist_str(crows)
        rows.append([
            cname, prov_name, len(crows),
            fmt_num(sum(r["population_assessed"] for r in crows)),
            phase, dist,
        ])
    _add_table(doc, headers, rows, phase_col=4)

    # --- Admin 3: Ward-level ---
    doc.add_heading("Severity by Admin Level 3 (Ward)", level=4)
    headers = ["Ward", "Constituency", "Province", "Population",
               "Severity Phase", "Confidence"]
    rows = []
    for r in sorted(severity_rows, key=lambda x: -x["severity_phase"]):
        rows.append([
            r["ward"], r.get("constituency", ""), r.get("province", ""),
            fmt_num(r["population_assessed"]),
            r["severity_phase"],
            r.get("confidence", ""),
        ])
    _add_table(doc, headers, rows, phase_col=4)


def _weighted_phase(rows):
    """Compute population-weighted integer severity phase for a group."""
    weighted = sum(r["severity_phase"] * r["population_assessed"] for r in rows)
    total_pop = sum(r["population_assessed"] for r in rows)
    max_phase = max(r["severity_phase"] for r in rows) if rows else 0
    if total_pop > 0:
        phase = min(round(weighted / total_pop), max_phase)
    elif rows:
        phase = round(sum(r["severity_phase"] for r in rows) / len(rows))
    else:
        phase = 0
    return max(phase, 1) if rows else 0


def _phase_dist_str(rows):
    """Build phase distribution string like 'Ph3: 5, Ph2: 1'."""
    from collections import Counter
    counts = Counter(r["severity_phase"] for r in rows)
    return ", ".join(f"Ph{p}: {c}" for p, c in sorted(counts.items(), reverse=True))


def _write_geographic_analysis(doc, analyses, charts):
    """Write province and constituency analysis sections."""

    # 3.1 By Province
    prov = analyses.get("by_province", {})
    if prov.get("table"):
        doc.add_heading("4.1 Analysis by Province", level=3)
        _add_narrative(doc, prov.get("narrative", []))

        headers = ["Province", "Wards", "Population", "Severity Phase",
                   "Worst Pillar", "Phase Distribution"]
        rows = []
        for r in prov["table"]:
            rows.append([
                r["province"], r["wards"], fmt_num(r["population"]),
                f"Phase {r['regional_phase']} – {r['severity_label']}",
                r["worst_pillar"],
                r["phase_distribution"],
            ])
        _add_table(doc, headers, rows)

        if charts.get("severity_by_province"):
            _add_image(doc, charts["severity_by_province"],
                       "Figure: Severity Phase by Province")
        if charts.get("pillar_comparison_province"):
            _add_image(doc, charts["pillar_comparison_province"],
                       "Figure: Pillar Scores Comparison by Province")

    # 3.2 By Constituency
    const = analyses.get("by_constituency", {})
    if const.get("table"):
        doc.add_heading("4.2 Analysis by Constituency", level=3)
        _add_narrative(doc, const.get("narrative", []))

        headers = ["Constituency", "Wards", "Population", "Severity Phase",
                   "Worst Pillar", "Phase Distribution"]
        rows = []
        for r in const["table"]:
            rows.append([
                r["constituency"], r["wards"], fmt_num(r["population"]),
                f"Phase {r['regional_phase']} – {r['severity_label']}",
                r["worst_pillar"],
                r["phase_distribution"],
            ])
        _add_table(doc, headers, rows)

        if charts.get("severity_by_constituency"):
            _add_image(doc, charts["severity_by_constituency"],
                       "Figure: Severity Phase by Constituency")

    # 3.3 Ward Detail Table
    ward_table = analyses.get("ward_table", [])
    if ward_table:
        doc.add_heading("4.3 Ward Detail", level=3)
        headers = ["Ward", "Province", "Constituency", "Phase",
                   "Pop.", "Dead", "Injured", "Missing",
                   "Houses Damaged", "Confidence"]
        rows = []
        for r in ward_table[:20]:  # limit to 20 rows for readability
            rows.append([
                r["ward"], r["province"], r["constituency"],
                r["severity_phase"], fmt_num(r["population_assessed"]),
                r["ida_dead"], r["ida_injured"], r["ida_missing"],
                r["ida_h_total"], r.get("confidence", ""),
            ])
        _add_table(doc, headers, rows, phase_col=3)


def _write_sectoral_analysis(doc, analyses, charts):
    """Write sectoral analysis sections."""

    # 4.1 Housing
    housing = analyses.get("housing", {})
    if housing.get("table"):
        doc.add_heading("5.1 Housing Damage", level=3)
        _add_narrative(doc, housing.get("narrative", []))

        ht = housing["table"]

        # By province
        prov_rows = _agg_by(ht, "province",
                            sum_fields=["houses", "h_minor", "h_moderate",
                                        "h_significant", "h_destroyed", "h_total_damaged"],
                            avg_fields=["pillar_score"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Houses",
                       "Minor", "Moderate", "Significant", "Destroyed", "% Damaged"]
            rows = []
            for r in prov_rows:
                total = r.get("houses", 0)
                dmg = r.get("h_total_damaged", 0)
                pct_d = f"{dmg / total * 100:.0f}%" if total else "–"
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                    total, r["h_minor"], r["h_moderate"],
                    r["h_significant"], r["h_destroyed"], pct_d,
                ])
            _add_table(doc, headers, rows)

        # By constituency
        const_rows = _agg_by(ht, "constituency",
                             sum_fields=["houses", "h_minor", "h_moderate",
                                         "h_significant", "h_destroyed", "h_total_damaged"],
                             avg_fields=["pillar_score"])
        if const_rows:
            doc.add_heading("Housing by Constituency", level=4)
            headers = ["Constituency", "Wards", "Phase",
                       "Minor", "Moderate", "Significant", "Destroyed", "% Damaged"]
            rows = []
            for r in const_rows:
                total = r.get("houses", 0)
                dmg = r.get("h_total_damaged", 0)
                pct_d = f"{dmg / total * 100:.0f}%" if total else "–"
                rows.append([
                    r["constituency"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    r["h_minor"], r["h_moderate"],
                    r["h_significant"], r["h_destroyed"], pct_d,
                ])
            _add_table(doc, headers, rows)

        if charts.get("housing_stacked"):
            _add_image(doc, charts["housing_stacked"],
                       "Figure: Housing Damage by Province")
        if charts.get("housing_pie"):
            _add_image(doc, charts["housing_pie"],
                       "Figure: Overall Housing Damage Distribution")

    # 4.2 Services Access
    svc = analyses.get("services_access", {})
    if svc.get("table"):
        doc.add_heading("5.2 Services Access", level=3)
        _add_narrative(doc, svc.get("narrative", []))

        st = svc["table"]
        prov_rows = _agg_by(st, "province",
                            sum_fields=["services_impaired", "services_checked"],
                            avg_fields=["pillar_score"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Svcs Checked",
                       "Svcs Impaired", "% Impaired"]
            rows = []
            for r in prov_rows:
                pct_i = f"{r['services_impaired'] / r['services_checked'] * 100:.0f}%" if r["services_checked"] else "–"
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    r["services_checked"], r["services_impaired"], pct_i,
                ])
            _add_table(doc, headers, rows)

    # 4.3 Food Security
    food = analyses.get("food_security", {})
    if food.get("table"):
        doc.add_heading("5.3 Food Security", level=3)
        _add_narrative(doc, food.get("narrative", []))

        ft = food["table"]
        prov_rows = _agg_by(ft, "province",
                            sum_fields=["food_svc_impaired", "n_records"],
                            avg_fields=["pillar_score"],
                            max_fields=["worst_score"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Worst Garden Damage",
                       "Avg Food Score"]
            dmg_labels = {5: "Completely", 4: "Significant", 2: "Minor", 1: "No Damage"}
            rows = []
            for r in prov_rows:
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    dmg_labels.get(r.get("worst_score", 1), "–"),
                    r.get("pillar_score", 0),
                ])
            _add_table(doc, headers, rows)

        if charts.get("food_garden_damage"):
            _add_image(doc, charts["food_garden_damage"],
                       "Figure: Food Garden Damage Distribution")

    # 4.4 Health & Casualties
    health = analyses.get("health", {})
    if health.get("table"):
        doc.add_heading("5.4 Health & Casualties", level=3)
        _add_narrative(doc, health.get("narrative", []))

        ht = health["table"]
        prov_rows = _agg_by(ht, "province",
                            sum_fields=["pop_assessed", "dead", "injured", "missing",
                                        "health_not_func", "health_svc_impaired"],
                            avg_fields=["pillar_score"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Pop",
                       "Dead", "Injured", "Missing", "Health Not Func."]
            rows = []
            for r in prov_rows:
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    fmt_num(r.get("pop_assessed", 0)),
                    r["dead"], r["injured"], r["missing"],
                    r.get("health_not_func", 0),
                ])
            _add_table(doc, headers, rows)

        if charts.get("health_casualties"):
            _add_image(doc, charts["health_casualties"],
                       "Figure: Casualties by Province")

    # 4.5 Infrastructure
    infra = analyses.get("infrastructure", {})
    if infra.get("table"):
        doc.add_heading("5.5 Infrastructure", level=3)
        _add_narrative(doc, infra.get("narrative", []))

        it = infra["table"]
        prov_rows = _agg_by(it, "province",
                            sum_fields=["infra_total_checks", "infra_destroyed"],
                            avg_fields=["pillar_score"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Items Checked",
                       "Destroyed/Inaccessible", "% Damaged"]
            rows = []
            for r in prov_rows:
                pct_d = f"{r['infra_destroyed'] / r['infra_total_checks'] * 100:.0f}%" if r["infra_total_checks"] else "–"
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    r["infra_total_checks"], r["infra_destroyed"], pct_d,
                ])
            _add_table(doc, headers, rows)

        if charts.get("infrastructure"):
            _add_image(doc, charts["infrastructure"],
                       "Figure: Infrastructure Condition by Ward")

    # 4.6 Mortality
    mort = analyses.get("mortality", {})
    if mort.get("table"):
        doc.add_heading("5.6 Mortality", level=3)
        _add_narrative(doc, mort.get("narrative", []))

        mt = mort["table"]
        prov_rows = _agg_by(mt, "province",
                            sum_fields=["dead", "missing", "pop_assessed"],
                            avg_fields=["pillar_score", "rate_per_1000"])
        if prov_rows:
            headers = ["Province", "Wards", "Phase", "Pop Assessed",
                       "Dead", "Missing", "Rate/1,000"]
            rows = []
            for r in prov_rows:
                pop = r.get("pop_assessed", 0)
                dead = r.get("dead", 0)
                missing = r.get("missing", 0)
                rate = (dead + missing) / pop * 1000 if pop else 0
                rows.append([
                    r["province"], r["n_wards"],
                    f"Phase {r['severity_phase']}",
                    fmt_num(pop), dead, missing, f"{rate:.1f}",
                ])
            _add_table(doc, headers, rows)

    # 4.7 Pillar Heatmap
    if charts.get("pillar_heatmap"):
        doc.add_heading("5.7 Cross-Pillar Severity Heatmap", level=3)
        p = doc.add_paragraph()
        p.add_run(
            "The heatmap below shows pillar-level severity scores across all "
            "assessed wards. Darker colours indicate higher severity."
        )
        _add_image(doc, charts["pillar_heatmap"],
                   "Figure: Pillar Severity Scores by Ward")


def _write_maps_section(doc, map_paths):
    """Write maps section with embedded map images."""
    if not map_paths:
        doc.add_paragraph("Maps not generated for this run.")
        return

    map_captions = {
        "severity_overview": "Intersectoral Severity Phase -- Solomon Islands (Province Level)",
        "severity_ward": "Intersectoral Severity Phase -- Ward Level (Choiseul & Western)",
        "ida_points": "IDA Assessment Point Locations (GPS Coordinates)",
        "housing_damage": "Housing Damage Distribution by Ward",
        "population_assessed": "Population Assessed by Ward",
        "choiseul_detail": "Choiseul Province -- Ward-Level Severity Detail",
        "western_detail": "Western Province -- Ward-Level Severity Detail",
    }

    for map_key, path in map_paths.items():
        if path and Path(path).exists():
            caption = map_captions.get(map_key, f"Map: {map_key}")
            doc.add_heading(caption, level=3)
            _add_image(doc, path, f"Figure: {caption}", width=Inches(6.5))


def _write_questionnaire_comparison(doc):
    """Write questionnaire-to-analysis comparison section."""
    from ida_maila.sheet_questionnaire import (
        QUESTIONNAIRE_SECTIONS, DERIVED_INDICATORS,
    )

    doc.add_paragraph(
        "This section maps each question from the IDA data collection "
        "questionnaire to the analysis sheets that use it, identifying "
        "coverage gaps and derived indicators."
    )

    # Summary table
    total_q = sum(len(qs) for qs in QUESTIONNAIRE_SECTIONS.values())
    analysed_q = sum(
        1 for qs in QUESTIONNAIRE_SECTIONS.values()
        for _, _, sheets in qs if sheets and sheets != "Filter"
    )

    doc.add_heading("Summary", level=3)
    summary_headers = ["Metric", "Value"]
    summary_rows = [
        ["Total questionnaire variables", str(total_q)],
        ["Variables used in analysis", str(analysed_q)],
        ["Analysis utilization rate", f"{analysed_q/total_q:.0%}"],
        ["Derived indicators (computed)", str(len(DERIVED_INDICATORS))],
    ]
    _add_table(doc, summary_headers, summary_rows)

    # Section-by-section mapping
    doc.add_heading("Questionnaire Sections → Analysis Sheets", level=3)

    section_headers = ["Question", "Analysis Sheet(s)"]
    for section, questions in QUESTIONNAIRE_SECTIONS.items():
        doc.add_heading(section, level=4)
        rows = [[desc, sheets] for _, desc, sheets in questions]
        _add_table(doc, section_headers, rows)

    # Derived indicators
    doc.add_heading("Derived Indicators", level=3)
    doc.add_paragraph(
        "These indicators are computed from multiple questionnaire variables "
        "and are not directly collected in the field."
    )
    der_headers = ["Indicator", "Method", "Output Sheet(s)"]
    der_rows = [[name, method, sheets] for name, method, sheets in DERIVED_INDICATORS]
    _add_table(doc, der_headers, der_rows)


def _write_methodology(doc):
    """Write methodology section."""

    methods = [
        ("IDA Field Assessment",
         "Initial Damage Assessment data collected via KoBo Toolbox by field "
         "enumerators across Choiseul and Western provinces, Solomon Islands. "
         "Covers community-level assessments including housing damage, "
         "human impact, service access, food security, health facility "
         "status, infrastructure condition, and livelihoods. "
         "P-code matched to COD-AB ward boundaries."),
        ("Severity Derivation",
         "Six pillars (Housing, Services Access, Food Security, Health, "
         "Infrastructure, Mortality) are each scored 1–5 using "
         "SLB-adapted thresholds. Housing uses 4-tier damage classification "
         "(minor/moderate/significant/destroyed). Services access uses "
         "traffic-light indicators (Severe/Moderate/Low/No Problem). "
         "A weighted composite produces the overall severity phase. "
         "Confidence is tagged as high (≥5 records, ≥500 pop), "
         "indicative (≥2 records, ≥100 pop), or low."),
        ("SDR Secondary Data",
         "Situation reports, NDMO assessments, and partner updates from "
         "ReliefWeb, OCHA, NEOC, and IFRC used for event context."),
    ]

    for title, desc in methods:
        doc.add_heading(title, level=3)
        doc.add_paragraph(desc)

    # Severity Classification Scale
    doc.add_heading("Severity Classification Scale", level=3)
    scale_headers = ["Score", "Classification", "Description"]
    scale_rows = [[s, label, desc] for s, label, desc in SEVERITY_SCALE]
    _add_table(doc, scale_headers, scale_rows, phase_col=0)

    # SLB-specific thresholds
    doc.add_heading("Quantitative Thresholds (SLB-adapted)", level=4)
    quant_headers = ["Pillar", "Score 1", "Score 2", "Score 3", "Score 4", "Score 5"]
    quant_rows = [
        ["Housing", "< 5% sig+destroyed", "5–25%", "25–50%", "50–80%", "> 80%"],
        ["Services Access", "< 10% impaired", "10–40%", "40–70%", "70–90%", "> 90%"],
        ["Food Security", "No damage", "Minor damage", "Moderate composite",
         "Significant damage", "Complete destruction"],
        ["Health", "Facilities functional", "Minor issues",
         "Moderate composite", "Major disruption", "No health access"],
        ["Infrastructure", "< 5% damaged", "5–30%", "30–60%", "60–80%", "> 80%"],
        ["Mortality", "0 per 1,000", "0–1/1,000", "1–3/1,000", "3–10/1,000", "> 10/1,000"],
    ]
    _add_table(doc, quant_headers, quant_rows)

    # Caveats
    doc.add_heading("Caveats and Limitations", level=3)
    caveats = [
        "IDA data relies on self-reporting and may be subject to recall bias.",
        "Single-community wards have low confidence ratings.",
        "Assessment coverage is limited to Choiseul and Western provinces; "
        "other affected areas (Isabel, Guadalcanal) have not been assessed.",
        "Population figures are from the assessed IDA forms, not census data.",
        "Food garden damage severity is based on community-level reporting.",
        "No satellite imagery triangulation is currently available for this event.",
    ]
    for c in caveats:
        doc.add_paragraph(c, style="List Bullet")


# ── PDF export ──

def export_pdf(docx_path, pdf_path=None):
    """Convert DOCX to PDF using LibreOffice (if available) or docx2pdf."""
    import subprocess
    import shutil

    docx_path = Path(docx_path)
    if pdf_path is None:
        pdf_path = docx_path.with_suffix(".pdf")
    else:
        pdf_path = Path(pdf_path)

    # Try docx2pdf first
    try:
        import docx2pdf
        docx2pdf.convert(str(docx_path), str(pdf_path))
        return pdf_path
    except (ImportError, Exception):
        pass

    # Try LibreOffice
    lo = shutil.which("libreoffice") or shutil.which("soffice")
    if lo:
        subprocess.run([
            lo, "--headless", "--convert-to", "pdf",
            "--outdir", str(pdf_path.parent), str(docx_path)
        ], check=True, capture_output=True)
        expected = pdf_path.parent / f"{docx_path.stem}.pdf"
        if expected.exists() and expected != pdf_path:
            expected.rename(pdf_path)
        return pdf_path if pdf_path.exists() else None

    return None
