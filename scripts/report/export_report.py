"""DOCX/PDF export — render analytical report as styled Word document.

Uses the same OCHA branding as export_docx.py (Roboto, OCHA blue headings,
minimalist tables, SA Caption style) but generates content programmatically
from analysis results rather than parsing markdown.

Features:
- Cover page with OCHA branding
- Table of contents (auto-updating)
- Page numbers in footer
- Page breaks before each H2 chapter
- Table row headers repeat across page breaks
- Question-by-question analysis with multi-dimension aggregation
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
    PILLAR_NAMES, TIMESTAMP, DATE_LABEL, fmt_num, download_ts_label,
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


# ── XML helpers (shared with export_docx.py pattern) ──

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

    # H1: Report title only (large, OCHA blue, top border feel)
    _configure_style(doc.styles["Heading 1"],
                     FONT_PRIMARY, Pt(22), bold=True, color=OCHA_BLUE,
                     space_before=Pt(24), space_after=Pt(8))

    # H2: Major numbered sections (1. Event Context, 2. Severity, etc.)
    _configure_style(doc.styles["Heading 2"],
                     FONT_PRIMARY, Pt(16), bold=True, color=OCHA_BLUE,
                     space_before=Pt(18), space_after=Pt(6))

    # H3: Sub-sections (3.1 Analysis by Region, 4.1 Housing, etc.)
    _configure_style(doc.styles["Heading 3"],
                     FONT_PRIMARY, Pt(13), bold=True, color=OCHA_BLUE,
                     space_before=Pt(12), space_after=Pt(4))

    # H4: Minor sub-headings (Key Situation Reports, Severity Distribution)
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

    # Subtitle style for metadata block
    if "SA Subtitle" not in [s.name for s in doc.styles]:
        sub = doc.styles.add_style("SA Subtitle", WD_STYLE_TYPE.PARAGRAPH)
        sub.base_style = doc.styles["Normal"]
    else:
        sub = doc.styles["SA Subtitle"]
    _configure_style(sub, FONT_PRIMARY, Pt(10), italic=False, color=GREY,
                     space_before=Pt(0), space_after=Pt(2))

    # TOC Heading style (for the "Table of Contents" title)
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
    # Large spacer
    for _ in range(6):
        doc.add_paragraph()

    # Title
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_p.add_run(f"Analytical Report")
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

    # Subtitle line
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

    # Metadata block on cover page
    meta_lines = [
        ("Territory:", territory),
        ("Data Collection Period:", metadata.get("collection_range", "N/A")),
        ("Analysis Date:", DATE_LABEL),
        ("Data Downloaded:", download_ts_label()),
        ("Analysis by:", "OCHA HPCS/A&A Cell"),
        ("Analysis Type:", "Automated Analysis"),
        ("Primary Source:", "IDA Field Assessment (IOM/Govt.)"),
        ("Triangulation:", "Copernicus EMS, WFP/Vantor AI, "
                           "AI Situation Analysis (SDR – A&A Cell)"),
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
        run_v = p.add_run(value)
        run_v.font.size = Pt(11)
        run_v.font.color.rgb = GREY
        run_v.font.name = FONT_PRIMARY
        _set_rfonts(run_v._element.get_or_add_rPr(), FONT_PRIMARY)

    # Page break after cover
    doc.add_page_break()


# ── Table of Contents ──

# Static TOC entries matching the report structure.
# Level 2 = chapter, Level 3 = sub-section.
_TOC_ENTRIES = [
    (2, "1. Event Context"),
    (2, "2. Severity Overview"),
    (3, "2.1 Affected Population Estimate"),
    (2, "3. Geographic Analysis"),
    (3, "3.1 Analysis by Region"),
    (3, "3.2 Analysis by Sub-group"),
    (3, "3.3 Main vs Outer Islands"),
    (2, "4. Sectoral Analysis"),
    (3, "4.1 Housing Damage"),
    (3, "4.2 Displacement"),
    (3, "4.3 WASH"),
    (3, "4.4 Food Security"),
    (3, "4.5 Health & Casualties"),
    (3, "4.6 Cross-Pillar Severity Heatmap"),
    (2, "5. Data Triangulation"),
    (2, "6. Question-by-Question Analysis"),
    (2, "7. Methodology"),
]


def _add_toc(doc):
    """Insert a static Table of Contents with pre-populated entries.

    Also inserts the Word TOC field code so page numbers auto-populate
    when the user updates fields in Word.
    """
    p = doc.add_paragraph(style="TOC Heading")
    p.add_run("Table of Contents")

    # Static TOC entries (always visible, even without Word field update)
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

    # Also add the Word TOC field code (hidden) so page numbers populate
    # when user right-clicks > Update Field in Word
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

    # Tell Word to update fields (including TOC) when the document opens
    settings = doc.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")

    # Page break after TOC
    doc.add_page_break()


# ── Page numbers in footer ──

def _add_page_numbers(doc):
    """Add page numbers to the footer of all sections."""
    for section in doc.sections:
        footer = section.footer
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)

        # "Page X of Y" field
        run1 = p.add_run("Page ")
        run1.font.size = Pt(8)
        run1.font.color.rgb = GREY
        run1.font.name = FONT_PRIMARY

        # PAGE field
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

        # NUMPAGES field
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


# ── Page break before heading ──

def _add_page_break_before(paragraph):
    """Set page-break-before on a paragraph (for chapter starts)."""
    pPr = paragraph._element.get_or_add_pPr()
    pb = OxmlElement("w:pageBreakBefore")
    pPr.append(pb)


# ── Table keep-together and repeat header ──

def _set_table_repeat_header(table):
    """Mark the first row of a table as a repeat header row."""
    if not table.rows:
        return
    tr = table.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    trPr.append(tbl_header)


def _set_row_keep_with_next(row):
    """Prevent a table row from being split across pages."""
    for cell in row.cells:
        for p in cell.paragraphs:
            pPr = p._element.get_or_add_pPr()
            keep = OxmlElement("w:keepNext")
            pPr.append(keep)


# ── Table builder ──

def _add_table(doc, headers, rows, col_widths=None, phase_col=None):
    """Add a styled table to the document.

    Args:
        headers: list of header strings.
        rows: list of lists (one per row).
        col_widths: optional list of Inches widths.
        phase_col: index of severity phase column for colour coding.
    """
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    # Header row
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

    # Data rows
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

            # Phase colour coding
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

    # Repeat header row across page breaks
    _set_table_repeat_header(table)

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
    """Add a list of narrative bullets, rendering **bold** inline markdown."""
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


def _add_section_break(doc):
    doc.add_paragraph()


def _add_horizontal_rule(doc):
    """Add a thin horizontal rule paragraph."""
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


def _strip_markdown(text):
    """Strip common markdown syntax for clean Word rendering."""
    # Remove markdown headers
    text = re.sub(r'^#{1,4}\s+', '', text, flags=re.MULTILINE)
    # Remove bold/italic markers
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    # Remove markdown links [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Remove horizontal rules
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    # Remove markdown bullet markers at start of line
    text = re.sub(r'^\s*[-*]\s+', '', text, flags=re.MULTILINE)
    # Collapse multiple blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# ── Table aggregation helpers ──

def _agg_by(table, key_field, sum_fields, avg_fields=None, max_fields=None,
            count_field=None, phase_field="severity_phase",
            pop_field="pop_assessed"):
    """Aggregate a municipality-level table to a grouped level.

    Phase aggregation uses population-weighted rounding (when pop data
    available) capped at the max observed phase — consistent with
    the geographic analysis regional_phase logic.
    """
    from collections import defaultdict
    from .core import SEVERITY_SHORT
    groups = defaultdict(list)
    for r in table:
        groups[r.get(key_field, "Unknown")].append(r)

    result = []
    for name, rows in sorted(groups.items()):
        agg = {key_field: name, count_field or "n_munis": len(rows)}

        for f in (sum_fields or []):
            agg[f] = sum(r.get(f, 0) for r in rows)

        for f in (avg_fields or []):
            vals = [r.get(f, 0) for r in rows if r.get(f, 0) > 0]
            agg[f] = round(sum(vals) / len(vals), 1) if vals else 0

        for f in (max_fields or []):
            vals = [r.get(f, 0) for r in rows]
            agg[f] = max(vals) if vals else 0

        # Population-weighted integer phase (consistent with geographic analysis)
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
                 output_path, metadata=None):
    """Build the complete analytical report DOCX.

    Args:
        event_config: dict from events.json.
        severity_rows: list of severity row dicts.
        analyses: dict of analysis results (geographic + sectoral + questionnaire).
        charts: dict mapping chart_name -> Path to PNG.
        sdr_context: dict of SDR text snippets.
        output_path: Path for output DOCX.
        metadata: optional dict with collection_range, etc.

    Returns: Path to saved DOCX.
    """
    metadata = metadata or {}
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

    # ── Cover Page ──
    _add_cover_page(doc, event_name, territory, metadata)

    # ── Table of Contents ──
    _add_toc(doc)

    # ── 1. Event Context (from SDR) ──
    h = doc.add_heading("1. Event Context", level=2)
    _add_page_break_before(h)
    _write_sdr_context(doc, event_config, sdr_context)

    # ── 2. Severity Overview ──
    h = doc.add_heading("2. Severity Overview", level=2)
    _add_page_break_before(h)
    _write_severity_overview(doc, severity_rows, charts)

    # 2.1 Affected Population
    _write_affected_pop(doc, analyses)

    # ── 3. Geographic Analysis ──
    h = doc.add_heading("3. Geographic Analysis", level=2)
    _add_page_break_before(h)
    _write_geographic_analysis(doc, analyses, charts)

    # ── 4. Sectoral Analysis ──
    h = doc.add_heading("4. Sectoral Analysis", level=2)
    _add_page_break_before(h)
    _write_sectoral_analysis(doc, analyses, charts)

    # ── 5. Data Triangulation ──
    h = doc.add_heading("5. Data Triangulation", level=2)
    _add_page_break_before(h)
    _write_triangulation(doc, analyses, charts)

    # ── 6. Question-by-Question Analysis ──
    h = doc.add_heading("6. Question-by-Question Analysis", level=2)
    _add_page_break_before(h)
    p = doc.add_paragraph()
    p.add_run(
        "This section provides a detailed breakdown of each IDA questionnaire "
        "section, with analysis at the municipality, region, sub-group, and "
        "inner/outer island level."
    )
    _write_questionnaire_analysis(doc, analyses, charts)

    # ── 7. Methodology ──
    h = doc.add_heading("7. Methodology", level=2)
    _add_page_break_before(h)
    _write_methodology(doc)

    # ── Page numbers ──
    _add_page_numbers(doc)

    # ── Save ──
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


# ── Section writers ──

def _write_sdr_context(doc, event_config, sdr_context):
    """Write event context section using SDR data."""
    glide = event_config.get("glide", "")
    peak = event_config.get("peak_wind_kmh", "")
    cat = event_config.get("peak_category", "")
    start = event_config.get("date_start", "")
    end = event_config.get("date_end", "")
    landfall = event_config.get("date_landfall", "")

    # Event summary table
    headers = ["Parameter", "Value"]
    rows = [
        ["Event", f"{event_config.get('name', '')} ({glide})"],
        ["Peak Intensity", f"{peak} km/h ({cat})"],
        ["Active Period", f"{start} to {end}"],
        ["Landfall", landfall],
    ]
    sub_analyses = event_config.get("sub_analyses", {})
    for key, sa in sub_analyses.items():
        rows.append([sa.get('name', key),
                     f"Pop. affected: ~{fmt_num(sa.get('population_affected', 0))}; "
                     f"Fatalities: {sa.get('fatalities', 0)}; "
                     f"Displaced: {sa.get('displaced', 0)}"])
    _add_table(doc, headers, rows)
    doc.add_paragraph()  # spacer


def _write_severity_overview(doc, severity_rows, charts):
    """Write severity distribution overview — always shows all 5 phases."""
    if not severity_rows:
        doc.add_paragraph("No severity data available.")
        return

    from collections import Counter
    phase_counts = Counter(r["severity_phase"] for r in severity_rows)
    total_munis = len(severity_rows)
    total_pop = sum(r["population_2024_est"] for r in severity_rows)

    p = doc.add_paragraph()
    p.add_run(f"Assessment covers {total_munis} municipalities ").bold = True
    p.add_run(f"with an estimated population of {fmt_num(total_pop)}.")

    # Municipalities by phase — always show all 5 phases
    doc.add_heading("Municipalities by Severity Phase", level=4)
    headers = ["Phase", "Classification", "Municipalities", "% of Total"]
    rows = []
    for phase in ALL_PHASES:
        count = phase_counts.get(phase, 0)
        rows.append([
            phase,
            SEVERITY_LABELS.get(phase, f"Phase {phase}"),
            count,
            f"{count / total_munis * 100:.0f}%" if total_munis else "0%",
        ])
    _add_table(doc, headers, rows, phase_col=0)

    # Severity distribution chart
    if charts.get("severity_distribution"):
        _add_image(doc, charts["severity_distribution"],
                   "Figure: Severity Phase Distribution")

    # Population by phase — always show all 5 phases
    doc.add_heading("Population by Severity Phase", level=4)
    headers_pop = ["Phase", "Classification", "Population", "% of Total"]
    rows_pop = []
    for phase in ALL_PHASES:
        pop = sum(r["population_2024_est"] for r in severity_rows
                  if r["severity_phase"] == phase)
        rows_pop.append([
            phase,
            SEVERITY_LABELS.get(phase, f"Phase {phase}"),
            fmt_num(pop),
            f"{pop / total_pop * 100:.0f}%" if total_pop else "0%",
        ])
    _add_table(doc, headers_pop, rows_pop, phase_col=0)


def _write_affected_pop(doc, analyses):
    """Write Affected Population Estimate sub-section (2.1)."""
    aff = analyses.get("affected_pop", {})
    results = aff.get("results", [])
    total = aff.get("total", 0)
    if not results:
        return

    doc.add_heading("2.1 Affected Population Estimate", level=3)

    p = doc.add_paragraph()
    p.add_run("Central Scenario: ").bold = True
    p.add_run(
        f"The estimated affected population is {fmt_num(total)}, "
        "based on the Severity – Central model (Phase 4 = 100%, "
        "Phase 3 = 80%, Phase 2 = 40%, Phase 1 = 10% of municipal "
        "population). This is a pure severity-proportional estimate "
        "without IDA floor adjustments."
    )

    # Summary by phase
    from collections import defaultdict
    phase_sums = defaultdict(lambda: {"pop": 0, "affected": 0, "count": 0})
    for r in results:
        ps = phase_sums[r["phase"]]
        ps["pop"] += r["population"]
        ps["affected"] += r["affected"]
        ps["count"] += 1

    headers = ["Phase", "Municipalities", "Population", "Affected", "% Affected"]
    rows = []
    for phase in (4, 3, 2, 1):
        ps = phase_sums.get(phase, {"pop": 0, "affected": 0, "count": 0})
        pct = f"{ps['affected'] / ps['pop'] * 100:.0f}%" if ps["pop"] else "0%"
        rows.append([
            f"Phase {phase}", ps["count"],
            fmt_num(ps["pop"]), fmt_num(ps["affected"]), pct,
        ])
    rows.append(["Total", len(results),
                 fmt_num(sum(r["population"] for r in results)),
                 fmt_num(total), ""])
    _add_table(doc, headers, rows)

    # Top-10 affected municipalities
    doc.add_paragraph()
    doc.add_heading("Top 10 Affected Municipalities", level=4)
    top10 = sorted(results, key=lambda x: -x["affected"])[:10]
    headers2 = ["Municipality", "Region", "Phase", "Population",
                "Affected"]
    rows2 = [[r["name"], r["region"], r["phase"],
              fmt_num(r["population"]), fmt_num(r["affected"])] for r in top10]
    _add_table(doc, headers2, rows2, phase_col=2)


def _write_geographic_analysis(doc, analyses, charts):
    """Write region, sub-group, and main/outer analysis sections."""

    # Build affected-pop lookup by geographic dimensions
    aff_results = analyses.get("affected_pop", {}).get("results", [])
    _aff_by_region = {}
    _aff_by_subgroup = {}
    _aff_by_island = {}
    for r in aff_results:
        reg = r.get("region", "")
        sg = r.get("sub_group", "")
        mo = r.get("main_outer", "")
        _aff_by_region[reg] = _aff_by_region.get(reg, 0) + r["affected"]
        _aff_by_subgroup[sg] = _aff_by_subgroup.get(sg, 0) + r["affected"]
        _aff_by_island[mo] = _aff_by_island.get(mo, 0) + r["affected"]

    # 3.1 By Region
    region = analyses.get("by_region", {})
    if region.get("table"):
        doc.add_heading("3.1 Analysis by Region", level=3)
        _add_narrative(doc, region.get("narrative", []))

        headers = ["Region", "Munis", "Population", "Affected Pop",
                   "Severity Phase", "Worst Pillar", "Phase Distribution"]
        rows = []
        for r in region["table"]:
            rows.append([
                r["region"], r["municipalities"], fmt_num(r["population"]),
                fmt_num(_aff_by_region.get(r["region"], 0)),
                f"Phase {r['regional_phase']} – {r['severity_label']}",
                r["worst_pillar"],
                r["phase_distribution"],
            ])
        _add_table(doc, headers, rows)

        if charts.get("severity_by_region"):
            _add_image(doc, charts["severity_by_region"],
                       "Figure: Severity Phase by Region")
        if charts.get("pillar_comparison_region"):
            _add_image(doc, charts["pillar_comparison_region"],
                       "Figure: Pillar Scores Comparison by Region")

    # 3.2 By Sub-group
    subgroup = analyses.get("by_subgroup", {})
    if subgroup.get("table"):
        doc.add_heading("3.2 Analysis by Sub-group", level=3)
        _add_narrative(doc, subgroup.get("narrative", []))

        headers = ["Sub-group", "Munis", "Population", "Affected Pop",
                   "Severity Phase", "Worst Pillar", "Phase Distribution"]
        rows = []
        for r in subgroup["table"]:
            rows.append([
                r["sub_group"], r["municipalities"], fmt_num(r["population"]),
                fmt_num(_aff_by_subgroup.get(r["sub_group"], 0)),
                f"Phase {r['regional_phase']} – {r['severity_label']}",
                r["worst_pillar"],
                r["phase_distribution"],
            ])
        _add_table(doc, headers, rows)

        if charts.get("severity_by_sub_group"):
            _add_image(doc, charts["severity_by_sub_group"],
                       "Figure: Severity Phase by Sub-group")

    # 3.3 Main vs Outer Islands
    island = analyses.get("by_island_type", {})
    if island.get("table"):
        doc.add_heading("3.3 Main vs Outer Islands", level=3)
        _add_narrative(doc, island.get("narrative", []))

        headers = ["Type", "Munis", "Population", "Affected Pop",
                   "Severity Phase", "Worst Pillar", "Phase Distribution"]
        rows = []
        for r in island["table"]:
            rows.append([
                r["island_type"], r["municipalities"], fmt_num(r["population"]),
                fmt_num(_aff_by_island.get(r["island_type"], 0)),
                f"Phase {r['regional_phase']} – {r['severity_label']}",
                r["worst_pillar"],
                r["phase_distribution"],
            ])
        _add_table(doc, headers, rows)

        if charts.get("severity_by_island_type"):
            _add_image(doc, charts["severity_by_island_type"],
                       "Figure: Main vs Outer Island Severity")
        if charts.get("pillar_comparison_island_type"):
            _add_image(doc, charts["pillar_comparison_island_type"],
                       "Figure: Pillar Comparison — Main vs Outer")


def _write_sectoral_analysis(doc, analyses, charts):
    """Write sectoral analysis sections — aggregated to region & sub-group."""

    # Build affected-pop lookup by region for sectoral context
    aff_results = analyses.get("affected_pop", {}).get("results", [])
    _aff_by_region = {}
    for r in aff_results:
        reg = r.get("region", "")
        _aff_by_region[reg] = _aff_by_region.get(reg, 0) + r["affected"]

    # 4.1 Housing
    housing = analyses.get("housing", {})
    if housing.get("table"):
        doc.add_heading("4.1 Housing Damage", level=3)
        _add_narrative(doc, housing.get("narrative", []))

        # Region-level housing summary
        ht = housing["table"]
        def _housing_rows(agg_rows, label_field, aff_lookup=None):
            if aff_lookup:
                _headers = [label_field, "Munis", "Severity Phase", "Affected Pop",
                            "OK", "Minor", "Major", "Destroyed", "Total", "% Damaged"]
            else:
                _headers = [label_field, "Munis", "Severity Phase", "OK", "Minor",
                            "Major", "Destroyed", "Total", "% Damaged"]
            _rows = []
            for r in agg_rows:
                total = r["h_total"]
                damaged = r["h_minor"] + r["h_major"] + r["h_destroyed"]
                pct_d = f"{damaged / total * 100:.0f}%" if total else "–"
                base = [
                    r[label_field], r["n_munis"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                ]
                if aff_lookup:
                    base.append(fmt_num(aff_lookup.get(r[label_field], 0)))
                base += [r["h_ok"], r["h_minor"], r["h_major"], r["h_destroyed"],
                         total, pct_d]
                _rows.append(base)
            return _headers, _rows

        reg_rows = _agg_by(ht, "region",
                           sum_fields=["h_ok", "h_minor", "h_major", "h_destroyed", "h_total"],
                           avg_fields=["pillar_score"])
        h, r = _housing_rows(reg_rows, "region", aff_lookup=_aff_by_region)
        if r:
            _add_table(doc, h, r)

        # Sub-group detail
        sub_rows = _agg_by(ht, "sub_group",
                           sum_fields=["h_ok", "h_minor", "h_major", "h_destroyed", "h_total"],
                           avg_fields=["pillar_score"])
        if sub_rows:
            doc.add_heading("Housing by Sub-group", level=4)
            h, r = _housing_rows(sub_rows, "sub_group")
            _add_table(doc, h, r)

        # Island type detail
        isl_rows = _agg_by(ht, "main_outer",
                           sum_fields=["h_ok", "h_minor", "h_major", "h_destroyed", "h_total"],
                           avg_fields=["pillar_score"])
        if isl_rows:
            doc.add_heading("Housing by Island Type", level=4)
            h, r = _housing_rows(isl_rows, "main_outer")
            _add_table(doc, h, r)

        if charts.get("housing_stacked"):
            _add_image(doc, charts["housing_stacked"],
                       "Figure: Housing Damage by Region")
        if charts.get("housing_pie"):
            _add_image(doc, charts["housing_pie"],
                       "Figure: Overall Housing Damage Distribution")

    # 4.2 Displacement
    disp = analyses.get("displacement", {})
    if disp.get("table"):
        doc.add_heading("4.2 Displacement", level=3)
        _add_narrative(doc, disp.get("narrative", []))

        dt = disp["table"]

        def _disp_rows(agg_rows, label_field, aff_lookup=None):
            if aff_lookup:
                _headers = [label_field, "Munis", "Severity Phase", "Affected Pop",
                            "Pop Assessed", "Displaced", "% Displaced"]
            else:
                _headers = [label_field, "Munis", "Severity Phase", "Pop Assessed",
                            "Displaced", "% Displaced"]
            _rows = []
            for r in agg_rows:
                pct_d = f"{r['disp_pop'] / r['pop_assessed'] * 100:.0f}%" if r["pop_assessed"] else "–"
                base = [
                    r[label_field], r["n_munis"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                ]
                if aff_lookup:
                    base.append(fmt_num(aff_lookup.get(r[label_field], 0)))
                base += [fmt_num(r["pop_assessed"]), fmt_num(r["disp_pop"]), pct_d]
                _rows.append(base)
            return _headers, _rows

        reg_rows = _agg_by(dt, "region",
                           sum_fields=["pop_assessed", "disp_pop", "disp_hh"])
        h, r = _disp_rows(reg_rows, "region", aff_lookup=_aff_by_region)
        if r:
            _add_table(doc, h, r)

        sub_rows = _agg_by(dt, "sub_group",
                           sum_fields=["pop_assessed", "disp_pop", "disp_hh"])
        if sub_rows:
            doc.add_heading("Displacement by Sub-group", level=4)
            h, r = _disp_rows(sub_rows, "sub_group")
            _add_table(doc, h, r)

        isl_rows = _agg_by(dt, "main_outer",
                           sum_fields=["pop_assessed", "disp_pop", "disp_hh"])
        if isl_rows:
            doc.add_heading("Displacement by Island Type", level=4)
            h, r = _disp_rows(isl_rows, "main_outer")
            _add_table(doc, h, r)

        if charts.get("displacement"):
            _add_image(doc, charts["displacement"],
                       "Figure: Displacement by Region")

    # 4.3 WASH
    wash = analyses.get("wash", {})
    if wash.get("table"):
        doc.add_heading("4.3 WASH", level=3)
        _add_narrative(doc, wash.get("narrative", []))

        wt = wash["table"]

        def _wash_rows(agg_rows, label_field):
            _headers = [label_field, "Munis", "Severity Phase", "Avg WASH Score",
                        "Records", "No Safe Water"]
            _rows = []
            for r in agg_rows:
                _rows.append([
                    r[label_field], r["n_munis"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                    r["pillar_score"], r["records"], r["water_safe_no"],
                ])
            return _headers, _rows

        reg_rows = _agg_by(wt, "region",
                           sum_fields=["records", "water_safe_no"],
                           avg_fields=["pillar_score"])
        h, r = _wash_rows(reg_rows, "region")
        if r:
            _add_table(doc, h, r)

        sub_rows = _agg_by(wt, "sub_group",
                           sum_fields=["records", "water_safe_no"],
                           avg_fields=["pillar_score"])
        if sub_rows:
            doc.add_heading("WASH by Sub-group", level=4)
            h, r = _wash_rows(sub_rows, "sub_group")
            _add_table(doc, h, r)

        isl_rows = _agg_by(wt, "main_outer",
                           sum_fields=["records", "water_safe_no"],
                           avg_fields=["pillar_score"])
        if isl_rows:
            doc.add_heading("WASH by Island Type", level=4)
            h, r = _wash_rows(isl_rows, "main_outer")
            _add_table(doc, h, r)

        # WASH charts
        if charts.get("wash_water_safety"):
            _add_image(doc, charts["wash_water_safety"],
                       "Figure: Water Safety Assessment")
        if charts.get("wash_sources"):
            _add_image(doc, charts["wash_sources"],
                       "Figure: Water Source Types by Region")
        if charts.get("wash_damage"):
            _add_image(doc, charts["wash_damage"],
                       "Figure: Water Infrastructure Damage")

    # 4.4 Food Security
    food = analyses.get("food_security", {})
    if food.get("table"):
        doc.add_heading("4.4 Food Security", level=3)
        _add_narrative(doc, food.get("narrative", []))

        ft = food["table"]
        dur_labels = {5: "<1 week", 4: "1 week", 3: "2 weeks", 2: "3 weeks", 1: "4+ weeks", 0: "–"}

        def _food_rows(agg_rows, label_field):
            _headers = [label_field, "Munis", "Severity Phase", "Avg Food Score",
                        "Worst Duration"]
            _rows = []
            for r in agg_rows:
                _rows.append([
                    r[label_field], r["n_munis"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                    r["pillar_score"],
                    dur_labels.get(r.get("food_duration_score", 0), "–"),
                ])
            return _headers, _rows

        reg_rows = _agg_by(ft, "region",
                           sum_fields=[],
                           avg_fields=["pillar_score"],
                           max_fields=["food_duration_score"])
        h, r = _food_rows(reg_rows, "region")
        if r:
            _add_table(doc, h, r)

        sub_rows = _agg_by(ft, "sub_group",
                           sum_fields=[],
                           avg_fields=["pillar_score"],
                           max_fields=["food_duration_score"])
        if sub_rows:
            doc.add_heading("Food Security by Sub-group", level=4)
            h, r = _food_rows(sub_rows, "sub_group")
            _add_table(doc, h, r)

        isl_rows = _agg_by(ft, "main_outer",
                           sum_fields=[],
                           avg_fields=["pillar_score"],
                           max_fields=["food_duration_score"])
        if isl_rows:
            doc.add_heading("Food Security by Island Type", level=4)
            h, r = _food_rows(isl_rows, "main_outer")
            _add_table(doc, h, r)

        if charts.get("food_duration"):
            _add_image(doc, charts["food_duration"],
                       "Figure: Food Supply Duration Distribution")

    # 4.5 Health
    health = analyses.get("health", {})
    if health.get("table"):
        doc.add_heading("4.5 Health & Casualties", level=3)
        _add_narrative(doc, health.get("narrative", []))

        ht = health["table"]

        def _health_rows(agg_rows, label_field, include_pop=True, aff_lookup=None):
            if include_pop:
                _headers = [label_field, "Munis", "Severity Phase", "Pop",
                            "Affected Pop", "Dead", "Injured", "Missing",
                            "Sick", "Avg Health"]
            else:
                _headers = [label_field, "Munis", "Severity Phase",
                            "Dead", "Injured", "Missing", "Sick"]
            _rows = []
            for r in agg_rows:
                base = [
                    r[label_field], r["n_munis"],
                    f"Phase {r['severity_phase']} – {r['severity_label']}",
                ]
                if include_pop:
                    aff = fmt_num(aff_lookup.get(r[label_field], 0)) if aff_lookup else "–"
                    base += [fmt_num(r.get("pop_assessed", 0)), aff,
                             r["dead"], r["injured"],
                             r["missing"], r["sick"], r["pillar_score"]]
                else:
                    base += [r["dead"], r["injured"], r["missing"], r["sick"]]
                _rows.append(base)
            return _headers, _rows

        reg_rows = _agg_by(ht, "region",
                           sum_fields=["pop_assessed", "dead", "injured", "missing", "sick"],
                           avg_fields=["pillar_score"])
        h, r = _health_rows(reg_rows, "region", include_pop=True,
                            aff_lookup=_aff_by_region)
        if r:
            _add_table(doc, h, r)

        # Sub-group health detail
        sub_rows = _agg_by(ht, "sub_group",
                           sum_fields=["dead", "injured", "missing", "sick"],
                           avg_fields=["pillar_score"])
        casualties_exist = any(r["dead"] + r["injured"] + r["missing"] for r in sub_rows)
        if casualties_exist:
            doc.add_heading("Casualties by Sub-group", level=4)
            filtered = [r for r in sub_rows if r["dead"] + r["injured"] + r["missing"] > 0]
            h, r = _health_rows(filtered, "sub_group", include_pop=False)
            if r:
                _add_table(doc, h, r)

        # Island type health detail
        isl_rows = _agg_by(ht, "main_outer",
                           sum_fields=["pop_assessed", "dead", "injured", "missing", "sick"],
                           avg_fields=["pillar_score"])
        if isl_rows:
            doc.add_heading("Health by Island Type", level=4)
            h, r = _health_rows(isl_rows, "main_outer", include_pop=True)
            _add_table(doc, h, r)

        if charts.get("health_casualties"):
            _add_image(doc, charts["health_casualties"],
                       "Figure: Casualties by Region")

    # 4.6 Pillar Heatmap
    if charts.get("pillar_heatmap"):
        doc.add_heading("4.6 Cross-Pillar Severity Heatmap", level=3)
        p = doc.add_paragraph()
        p.add_run(
            "The heatmap below shows pillar-level severity scores across all "
            "assessed municipalities. Darker colours indicate higher severity."
        )
        _add_image(doc, charts["pillar_heatmap"],
                   "Figure: Pillar Severity Scores by Municipality")

        if charts.get("pillar_heatmap_region"):
            _add_image(doc, charts["pillar_heatmap_region"],
                       "Figure: Pillar Severity Scores by Region")
        if charts.get("pillar_heatmap_sub_group"):
            _add_image(doc, charts["pillar_heatmap_sub_group"],
                       "Figure: Pillar Severity Scores by Sub-group")


def _write_triangulation(doc, analyses, charts):
    """Write data triangulation section."""
    tri = analyses.get("triangulation", [])
    if not tri:
        doc.add_paragraph(
            "Satellite triangulation data is available for municipalities "
            "where Copernicus EMS or WFP/Vantor imagery has been processed."
        )
        return

    p = doc.add_paragraph()
    p.add_run(
        "This section compares self-reported IDA damage with satellite-detected "
        "damage from Copernicus EMS and WFP/Vantor AI analysis to validate "
        "findings and identify potential under- or over-reporting."
    )

    # Build affected-pop lookup by municipality name
    aff_results = analyses.get("affected_pop", {}).get("results", [])
    _aff_by_muni = {r["name"]: r["affected"] for r in aff_results}

    headers = ["Municipality", "Phase", "Affected Pop", "IDA %",
               "Copernicus %", "WFP %", "Convergence"]
    rows = []
    for r in tri:
        rows.append([
            r["municipality"], r["severity_phase"],
            fmt_num(_aff_by_muni.get(r["municipality"], 0)),
            f"{r['ida_pct']:.0f}%", f"{r['cop_pct']:.0f}%",
            f"{r['wfp_pct']:.0f}%", r["convergence"],
        ])
    _add_table(doc, headers, rows, phase_col=1)

    if charts.get("triangulation"):
        _add_image(doc, charts["triangulation"],
                   "Figure: IDA vs Satellite Damage Comparison")


# ── Question-by-question analysis writer ──

def _write_questionnaire_section(doc, q_data, section_number, chart_path=None):
    """Write a single questionnaire section with all 4 geographic levels.

    Args:
        q_data: dict from analyze_qN_xxx() with keys:
            title, description, levels, headers, row_fn, narrative
        section_number: string like "6.1"
        chart_path: optional Path to a chart image for this section
    """
    title = q_data.get("title", "")
    description = q_data.get("description", "")
    levels = q_data.get("levels", {})
    headers_map = q_data.get("headers", {})
    row_fn = q_data.get("row_fn")
    narrative = q_data.get("narrative", [])

    doc.add_heading(f"{section_number} {title}", level=3)

    if description:
        p = doc.add_paragraph()
        p.add_run(description)

    if narrative:
        _add_narrative(doc, narrative)

    # Insert chart before tables if available
    if chart_path:
        _add_image(doc, chart_path, f"Figure: {title}")

    # Write tables for each geographic level
    level_labels = [
        ("municipality", "By Municipality"),
        ("region", "By Region"),
        ("sub_group", "By Sub-group"),
        ("island_type", "By Inner/Outer Island"),
    ]

    for level_key, level_title in level_labels:
        rows_data = levels.get(level_key, [])
        if not rows_data:
            continue

        doc.add_heading(level_title, level=4)
        hdrs = headers_map.get(level_key, [])
        if not hdrs or not row_fn:
            continue

        table_rows = []
        for r in rows_data:
            try:
                table_rows.append(row_fn(r))
            except (KeyError, TypeError):
                continue

        if table_rows:
            _add_table(doc, hdrs, table_rows)
            doc.add_paragraph()  # spacer


def _write_questionnaire_analysis(doc, analyses, charts=None):
    """Write all question-by-question analysis sections."""
    charts = charts or {}

    q_sections = [
        ("6.1", "q1_access"),
        ("6.2", "q2_comms"),
        ("6.3", "q3_demographics"),
        ("6.4", "q4_wash"),
        ("6.5", "q5_infrastructure"),
        ("6.6", "q6_shelter"),
        ("6.7", "q7_agriculture"),
        ("6.8", "q8_education"),
        ("6.9", "q9_health"),
        ("6.10", "q10_environment"),
        ("6.11", "q11_security"),
        ("6.12", "q12_coping"),
    ]

    # Map analysis keys to chart keys
    chart_map = {
        "q1_access": "q_access",
        "q2_comms": "q_comms",
        "q3_demographics": "q_demographics",
        "q4_wash": "q_wash_detail",
        "q5_infrastructure": "q_infrastructure",
        "q6_shelter": "q_shelter",
        "q7_agriculture": "q_agriculture",
        "q8_education": "q_education",
        "q9_health": "q_health",
        "q11_security": "q_security",
        "q12_coping": "q_coping",
    }

    for section_num, key in q_sections:
        q_data = analyses.get(key)
        if q_data:
            chart_key = chart_map.get(key)
            chart_path = charts.get(chart_key) if chart_key else None
            _write_questionnaire_section(doc, q_data, section_num, chart_path)

    # Write any extras (water safety summary, food duration, etc.)
    q4 = analyses.get("q4_wash", {})
    extras = q4.get("extras", {})
    if extras.get("water_safety"):
        doc.add_heading("Water Safety Summary", level=4)
        ws = extras["water_safety"]
        hdrs = ["Response", "Count"]
        rows = [[k, v] for k, v in sorted(ws.items())]
        if rows:
            _add_table(doc, hdrs, rows)

    if extras.get("water_treatment"):
        doc.add_heading("Water Treatment Practices", level=4)
        wt = extras["water_treatment"]
        hdrs = ["Practice", "Count"]
        rows = [[k, v] for k, v in sorted(wt.items(), key=lambda x: -x[1])]
        if rows:
            _add_table(doc, hdrs, rows)

    q7 = analyses.get("q7_agriculture", {})
    fd = q7.get("extras", {}).get("food_duration", {})
    if fd:
        doc.add_heading("Food Supply Duration Distribution", level=4)
        hdrs = ["Duration", "Count"]
        rows = [[k, v] for k, v in sorted(fd.items(), key=lambda x: -x[1])]
        if rows:
            _add_table(doc, hdrs, rows)


def _write_methodology(doc):
    """Write methodology section."""

    methods = [
        ("IDA Field Assessment",
         "Initial Damage Assessment data collected via KoBo Toolbox by field "
         "enumerators. Covers households assessed, housing damage, displacement, "
         "WASH, food security, health access, and mortality. P-code matched to "
         "COD-AB municipality boundaries."),
        ("Severity Derivation",
         "Six pillars (Housing, Displacement, WASH, Food Security, Health, "
         "Mortality) are each scored 1–5 using configurable thresholds. "
         "A weighted composite produces the overall severity phase. "
         "Confidence is tagged as high (≥2 records, ≥100 pop) or indicative."),
        ("Satellite Imagery — Copernicus EMS",
         "Emergency Mapping Service rapid damage assessment. Structures "
         "classified as Destroyed, Damaged, or Possibly Damaged. "
         "Spatially joined to ADM2 boundaries."),
        ("Satellite Imagery — WFP/Vantor AI",
         "30 cm resolution AI-based zero-shot damage detection. "
         "Damage scores above 0.70 classified as high-confidence damage."),
        ("SDR Secondary Data",
         "Situation reports, press releases, and partner updates from "
         "ReliefWeb, OCHA, and government sources used for event context."),
    ]

    for title, desc in methods:
        doc.add_heading(title, level=3)
        doc.add_paragraph(desc)

    # Severity Classification Scale
    doc.add_heading("Severity Classification Scale", level=3)
    p = doc.add_paragraph()
    p.add_run(
        "The five-level severity scale below is used to classify impact "
        "at both the pillar (sectoral) and overall municipality level."
    )

    # Qualitative scale table
    doc.add_heading("Qualitative Scale", level=4)
    scale_headers = ["Score", "Classification", "Description"]
    scale_rows = [[s, label, desc] for s, label, desc in SEVERITY_SCALE]
    _add_table(doc, scale_headers, scale_rows, phase_col=0)

    # Quantitative thresholds table (pillar-level)
    doc.add_heading("Quantitative Thresholds (Pillar-level)", level=4)
    quant_headers = ["Pillar", "Score 1", "Score 2", "Score 3", "Score 4", "Score 5"]
    quant_rows = [
        ["Housing", "< 10% damaged", "10–30%", "30–50%", "50–70%", "> 70% damaged"],
        ["Displacement", "< 5% displaced", "5–15%", "15–30%", "30–50%", "> 50% displaced"],
        ["WASH", "Safe water available", "Minor disruption",
         "Intermittent supply", "No piped water", "No safe water source"],
        ["Food Security", "4+ weeks supply", "3 weeks", "2 weeks", "1 week", "< 1 week"],
        ["Health", "Services accessible", "Minor disruption",
         "Reduced access", "No access + casualties", "Multiple deaths + no access"],
        ["Mortality", "0 deaths", "< 1/1,000", "1–2/1,000", "2–5/1,000", "> 5/1,000"],
    ]
    _add_table(doc, quant_headers, quant_rows)

    # Caveats
    doc.add_heading("Caveats and Limitations", level=3)
    caveats = [
        "IDA data relies on self-reporting and may be subject to recall bias.",
        "Single-record municipalities have indicative confidence only.",
        "Satellite imagery coverage may not extend to all outer islands.",
        "Population estimates use 2010 Census × 1.009 growth factor (2024 est.).",
        "Food supply duration data represents a snapshot at time of assessment.",
    ]
    for c in caveats:
        doc.add_paragraph(c, style="List Bullet")


# ── PDF export ──

def export_pdf(docx_path, pdf_path=None):
    """Convert DOCX to PDF using LibreOffice (if available) or docx2pdf.

    Falls back gracefully if no converter is found.
    Returns Path to PDF or None.
    """
    import subprocess
    import shutil

    docx_path = Path(docx_path)
    if pdf_path is None:
        pdf_path = docx_path.with_suffix(".pdf")
    else:
        pdf_path = Path(pdf_path)

    # Try docx2pdf first (Windows-native via COM)
    try:
        from docx2pdf import convert
        convert(str(docx_path), str(pdf_path))
        return pdf_path
    except ImportError:
        pass

    # Try LibreOffice
    lo = shutil.which("libreoffice") or shutil.which("soffice")
    if lo:
        result = subprocess.run(
            [lo, "--headless", "--convert-to", "pdf",
             "--outdir", str(pdf_path.parent), str(docx_path)],
            capture_output=True, timeout=120,
        )
        if result.returncode == 0:
            expected = pdf_path.parent / docx_path.with_suffix(".pdf").name
            if expected.exists():
                if expected != pdf_path:
                    expected.rename(pdf_path)
                return pdf_path

    print(f"  [WARN] PDF conversion not available. Install docx2pdf or LibreOffice.")
    return None
