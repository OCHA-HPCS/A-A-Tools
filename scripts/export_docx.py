"""Convert a Situation Analysis markdown report to a styled Word document.

Usage:
    python scripts/export_docx.py

Outputs:
    output/sinlaku-fsm/reports/Humanitarian-SA-Chuuk-State-24042026-13h30CET-VF.docx

Style spec (OCHA branding):
    - Font: Roboto (falls back to Calibri if not installed)
    - Heading 1: Bold, OCHA blue (#009EDB), 18 pt
    - Heading 2: Bold, OCHA blue, 16 pt
    - Heading 3: Bold, OCHA blue, 14 pt
    - Body text: 9 pt, black
    - Captions: 9 pt, grey, italic, centered
    - Source notes: 9 pt, grey, italic
    - [N] citations: OCHA blue, hyperlinked to Sources section
    - [text](url): OCHA blue, underlined, external hyperlink
    - Tables: minimalist (thin borders, light-blue header shading)
    - Severity maps and track map inserted with captions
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

# ── Paths ──

BASE = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE / "output" / "sinlaku-fsm" / "reports" / "Situation Analysis"
MAPS_DIR = BASE / "output" / "sinlaku-fsm" / "maps"
PHOTOS_DIR = BASE / "output" / "sinlaku-fsm" / "photos-sdr"
TITLE_IMAGE = PHOTOS_DIR / "typhoonsinlaku_vir_20260413.jpg"

MD_FILE = REPORT_DIR / "Humanitarian-SA-Chuuk-State-05052026-VF.md"
DOCX_FILE = REPORT_DIR / "Humanitarian-SA-Chuuk-State-05052026-VF.docx"

# ── Color constants ──

OCHA_BLUE = RGBColor(0x00, 0x9E, 0xDB)
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x80, 0x80, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BLUE_BG = "D6EAF8"  # for table headers

FONT_NAME = "Roboto"
FONT_FALLBACK = "Calibri"

# ── Images to insert (after specific headings) ──

CHARTS_DIR = BASE / "output" / "sinlaku-fsm" / "report_charts"

IMAGE_INSERTS = {
    "Crisis Overview": {
        "path": MAPS_DIR / "chuuk" / "track" / "sinlaku_track_chuuk.png",
        "caption": "Figure 1: Typhoon Sinlaku -- Chuuk State municipality severity with storm track overlay (GDACS/JTWC best-track data).",
        "width": Inches(6.2),
    },
    "Severity Distribution": {
        "path": CHARTS_DIR / "severity_distribution.png",
        "caption": "Figure 2: Severity phase distribution across 42 municipalities (5 May 2026 baseline).",
        "width": Inches(5.5),
    },
    "Severity by Region": {
        "path": CHARTS_DIR / "severity_by_region.png",
        "caption": "Figure 3: Average severity phase by region (5 May 2026 baseline).",
        "width": Inches(5.5),
    },
    "IDA-Derived Severity Summary by Municipality": {
        "path": CHARTS_DIR / "pillar_heatmap.png",
        "caption": "Figure 4: Pillar score heatmap by municipality -- IDA-derived severity baseline (5 May 2026).",
        "width": Inches(6.2),
    },
    "Severity Analysis": {
        "path": MAPS_DIR / "chuuk" / "severity" / "chuuk_severity_overview.png",
        "caption": "Figure 5: Chuuk State -- Municipality severity overview map (5 May 2026 baseline).",
        "width": Inches(6.2),
    },
    "Field Validation of Severity Assignments -- Northwest Islands": {
        "path": PHOTOS_DIR / "undac-nw-fananu-1.jpg",
        "caption": "Photo: Fananu Island -- devastated vegetation and debris following Typhoon Sinlaku (UNDAC field assessment, 28 April 2026).",
        "width": Inches(5.5),
    },
    "Humanitarian Response": {
        "path": PHOTOS_DIR / "iom-1.jpg",
        "caption": "Photo: IOM relief distribution activities in Chuuk State following Typhoon Sinlaku.",
        "width": Inches(5.5),
    },
    "Coordination Architecture": {
        "path": PHOTOS_DIR / "President-UNDAC.jpg",
        "caption": "Photo: Government-led health partners coordination meeting co-convened by FSM Department of Health and Social Affairs and WHO, with OCHA/UNDAC participation.",
        "width": Inches(5.5),
    },
    "Access and Operational Constraints": {
        "path": PHOTOS_DIR / "Chief-Mailo.jpg",
        "caption": "Photo: Capsized vessel *Chief Mailo* in Weno Port with containment booms -- navigational and environmental hazard (UNDAC/OCHA).",
        "width": Inches(5.5),
    },
}

# Additional photos: heading -> list of {path, caption, width}
# These are inserted AFTER the IMAGE_INSERTS entry for the same heading.
GALLERY_INSERTS = {
    "Field Validation of Severity Assignments -- Northwest Islands": [
        {
            "path": PHOTOS_DIR / "undac-nw-fananu-2.jpg",
            "caption": "Photo: Fananu Island -- uprooted coconut palms and destroyed structure (UNDAC, 28 April 2026).",
            "width": Inches(5.5),
        },
        {
            "path": PHOTOS_DIR / "undac-nw-nomwin-1.jpg",
            "caption": "Photo: Nomwin Island -- downed trees, debris and displaced water tank (UNDAC, 29 April 2026).",
            "width": Inches(5.5),
        },
    ],
}


# ── Style helpers ──


def _set_rfonts(rpr, font_name):
    """Set w:rFonts on an rPr element, covering all four font slots
    and removing theme font overrides so our explicit font always wins."""
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)
    # Remove theme overrides — these cause Word to ignore explicit fonts
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]


def set_doc_defaults(doc, font_name, size):
    """Set the document-level default font and size in styles.xml docDefaults.

    This is <w:docDefaults><w:rPrDefault><w:rPr> — every run inherits
    from here unless overridden by a style or direct formatting.
    """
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


def configure_style(style, font_name, size, bold=False, italic=False,
                     color=None, space_before=None, space_after=None,
                     alignment=None):
    """Configure a Word style's font and paragraph properties,
    ensuring the font is set in both the API and the underlying XML."""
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

    # Force rFonts in XML to override any theme font
    rpr = style.element.get_or_add_rPr()
    _set_rfonts(rpr, font_name)


def setup_styles(doc):
    """Create and configure all document styles."""

    # ── Document defaults (inherited by everything) ──
    set_doc_defaults(doc, FONT_NAME, Pt(11))

    # ── Normal (body text) ──
    configure_style(
        doc.styles["Normal"],
        FONT_NAME, Pt(11), color=BLACK,
        space_before=Pt(0), space_after=Pt(6),
    )

    # ── Headings 1–3 ──
    for level, size in ((1, Pt(18)), (2, Pt(16)), (3, Pt(14))):
        configure_style(
            doc.styles[f"Heading {level}"],
            FONT_NAME, size, bold=True, color=OCHA_BLUE,
            space_before=Pt(12), space_after=Pt(6),
        )

    # ── List Bullet ──
    configure_style(
        doc.styles["List Bullet"],
        FONT_NAME, Pt(11), color=BLACK,
        space_before=Pt(0), space_after=Pt(3),
    )

    # ── Custom: SA Caption (grey italic centered) ──
    if "SA Caption" not in [s.name for s in doc.styles]:
        cap_style = doc.styles.add_style("SA Caption", WD_STYLE_TYPE.PARAGRAPH)
        cap_style.base_style = doc.styles["Normal"]
    else:
        cap_style = doc.styles["SA Caption"]
    configure_style(
        cap_style,
        FONT_NAME, Pt(9), italic=True, color=GREY,
        space_before=Pt(2), space_after=Pt(12),
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
    )

    # ── Custom: SA Source Note (grey italic) ──
    if "SA Source Note" not in [s.name for s in doc.styles]:
        sn_style = doc.styles.add_style("SA Source Note", WD_STYLE_TYPE.PARAGRAPH)
        sn_style.base_style = doc.styles["Normal"]
    else:
        sn_style = doc.styles["SA Source Note"]
    configure_style(
        sn_style,
        FONT_NAME, Pt(9), italic=True, color=GREY,
        space_before=Pt(0), space_after=Pt(4),
    )

    # ── Custom: SA Source Entry (numbered sources) ──
    if "SA Source Entry" not in [s.name for s in doc.styles]:
        se_style = doc.styles.add_style("SA Source Entry", WD_STYLE_TYPE.PARAGRAPH)
        se_style.base_style = doc.styles["Normal"]
    else:
        se_style = doc.styles["SA Source Entry"]
    configure_style(
        se_style,
        FONT_NAME, Pt(9), color=BLACK,
        space_before=Pt(0), space_after=Pt(4),
    )

    # ── Custom: SA Table Header (character style) ──
    if "SA Table Header" not in [s.name for s in doc.styles]:
        th_style = doc.styles.add_style("SA Table Header", WD_STYLE_TYPE.CHARACTER)
    else:
        th_style = doc.styles["SA Table Header"]
    th_style.font.name = FONT_NAME
    th_style.font.size = Pt(9)
    th_style.font.bold = True
    th_style.font.color.rgb = BLACK
    _set_rfonts(th_style.element.get_or_add_rPr(), FONT_NAME)

    # ── Custom: SA Table Body (character style) ──
    if "SA Table Body" not in [s.name for s in doc.styles]:
        tb_style = doc.styles.add_style("SA Table Body", WD_STYLE_TYPE.CHARACTER)
    else:
        tb_style = doc.styles["SA Table Body"]
    tb_style.font.name = FONT_NAME
    tb_style.font.size = Pt(9)
    tb_style.font.color.rgb = BLACK
    _set_rfonts(tb_style.element.get_or_add_rPr(), FONT_NAME)


# ── Inline formatting helpers ──


def add_bookmark(paragraph, bookmark_name):
    """Add a bookmark to a paragraph for internal hyperlinking."""
    tag = paragraph._element
    bookmark_start = OxmlElement("w:bookmarkStart")
    bookmark_start.set(qn("w:id"), str(hash(bookmark_name) % 100000))
    bookmark_start.set(qn("w:name"), bookmark_name)
    bookmark_end = OxmlElement("w:bookmarkEnd")
    bookmark_end.set(qn("w:id"), str(hash(bookmark_name) % 100000))
    tag.append(bookmark_start)
    tag.append(bookmark_end)


def _make_hyperlink_run_xml(text, font_name, size, color, underline=False):
    """Create a <w:r> element with explicit formatting for use inside a
    <w:hyperlink>.  Hyperlink runs must carry their own rPr because they
    sit outside the normal style inheritance chain."""
    run_elem = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")

    rfonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font_name)
    rpr.append(rfonts)

    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size.pt * 2)))
    rpr.append(sz)
    sz_cs = OxmlElement("w:szCs")
    sz_cs.set(qn("w:val"), str(int(size.pt * 2)))
    rpr.append(sz_cs)

    c_elem = OxmlElement("w:color")
    c_elem.set(qn("w:val"), str(color))
    rpr.append(c_elem)

    if underline:
        u_elem = OxmlElement("w:u")
        u_elem.set(qn("w:val"), "single")
        rpr.append(u_elem)

    run_elem.append(rpr)
    t_elem = OxmlElement("w:t")
    t_elem.set(qn("xml:space"), "preserve")
    t_elem.text = text
    run_elem.append(t_elem)
    return run_elem


def add_hyperlink(paragraph, text, bookmark_name, color=OCHA_BLUE, size=Pt(9)):
    """Add an internal hyperlink run pointing to a bookmark."""
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), bookmark_name)
    hyperlink.append(_make_hyperlink_run_xml(text, FONT_NAME, size, color))
    paragraph._element.append(hyperlink)


def add_external_hyperlink(paragraph, text, url, color=OCHA_BLUE, size=Pt(9)):
    """Add an external hyperlink (to a URL) as a clickable, underlined run."""
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    hyperlink.append(
        _make_hyperlink_run_xml(text, FONT_NAME, size, color, underline=True)
    )
    paragraph._element.append(hyperlink)


def add_rich_text(paragraph, text, base_size=Pt(11), bold=False,
                  base_color=BLACK, char_style=None):
    """Add text to a paragraph, rendering:
    - [N] citations as OCHA-blue internal links
    - [text](url) as external hyperlinks
    - **bold** inline markdown
    Regular text inherits from the paragraph's style; only explicit
    overrides (bold/char_style) are applied to runs.
    """
    # Use finditer to find tokens; emit plain text between them
    token_re = re.compile(
        r'\[(\d+)\]'                              # [N] citation
        r'|\[([^\]]+)\]\((https?://[^\)]+)\)'     # [text](url)
        r'|\*\*([^*]+)\*\*'                       # **bold**
    )

    last_end = 0
    for m in token_re.finditer(text):
        # Plain text before this match
        if m.start() > last_end:
            plain = text[last_end:m.start()]
            run = paragraph.add_run(plain)
            if char_style:
                run.style = char_style
            if bold:
                run.bold = True

        if m.group(1) is not None:
            # [N] citation
            num = m.group(1)
            add_hyperlink(paragraph, f"[{num}]", f"source_{num}",
                          OCHA_BLUE, base_size)
        elif m.group(2) is not None:
            # [text](url)
            add_external_hyperlink(paragraph, m.group(2), m.group(3),
                                   OCHA_BLUE, base_size)
        elif m.group(4) is not None:
            # **bold**
            run = paragraph.add_run(m.group(4))
            if char_style:
                run.style = char_style
            run.bold = True

        last_end = m.end()

    # Trailing plain text
    if last_end < len(text):
        plain = text[last_end:]
        run = paragraph.add_run(plain)
        if char_style:
            run.style = char_style
        if bold:
            run.bold = True


# ── Table helpers ──


def set_cell_shading(cell, color_hex):
    """Set cell background shading."""
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color_hex)
    shading.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table, size="4", color="B0B0B0"):
    """Apply thin borders to all table cells — minimalist style."""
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


# ── Image helper ──


def add_image_with_caption(doc, image_path, caption_text, width=Inches(6.2)):
    """Insert an image centered, with an SA Caption styled paragraph below."""
    if not image_path.exists():
        p = doc.add_paragraph(style="SA Source Note")
        p.add_run(f"[Image not found: {image_path.name}]")
        return

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(image_path), width=width)

    cap = doc.add_paragraph(style="SA Caption")
    cap.add_run(caption_text)


# ── Markdown parsing ──


def parse_md_table(lines):
    """Parse markdown table lines into list of rows.
    Skips the separator row (|---|...|)."""
    rows = []
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        if re.match(r'^\|[\s\-:|]+\|$', line):
            continue
        cells = [c.strip() for c in line.split("|")[1:-1]]
        rows.append(cells)
    return rows


def parse_markdown(md_text):
    """Parse markdown into block elements:
    ('h1'|'h2'|'h3', text), ('para', text), ('table', rows),
    ('bullet', text), ('hr',), ('image', alt, path)
    """
    blocks = []
    lines = md_text.split("\n")
    i = 0

    img_re = re.compile(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$')

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if re.match(r'^---+$', stripped):
            blocks.append(("hr",))
            i += 1
            continue

        # Images: ![alt](path)
        img_match = img_re.match(stripped)
        if img_match:
            blocks.append(("image", img_match.group(1), img_match.group(2)))
            i += 1
            continue

        if stripped.startswith("#### "):
            blocks.append(("h3", stripped[5:].strip()))  # h4 → render as h3
            i += 1
            continue
        if stripped.startswith("### "):
            blocks.append(("h3", stripped[4:].strip()))
            i += 1
            continue
        if stripped.startswith("## "):
            blocks.append(("h2", stripped[3:].strip()))
            i += 1
            continue
        if stripped.startswith("# "):
            blocks.append(("h1", stripped[2:].strip()))
            i += 1
            continue

        if stripped.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            rows = parse_md_table(table_lines)
            if rows:
                blocks.append(("table", rows))
            continue

        if stripped.startswith("- "):
            blocks.append(("bullet", stripped[2:].strip()))
            i += 1
            continue

        if not stripped:
            i += 1
            continue

        para_lines = []
        while i < len(lines):
            l = lines[i].strip()
            if (not l or l.startswith("#") or l.startswith("|")
                    or l.startswith("- ") or re.match(r'^---+$', l)
                    or img_re.match(l)):
                break
            para_lines.append(l)
            i += 1
        if para_lines:
            blocks.append(("para", " ".join(para_lines)))
        else:
            # Safety: skip unrecognized line to avoid infinite loop
            print(f"  [parse] Skipping unrecognized line {i}: {repr(stripped[:80])}", flush=True)
            i += 1

    return blocks


# ── Title Page and TOC ──


def add_title_page(doc):
    """Add an OCHA-branded title page with satellite image and report metadata."""
    # Spacer at top
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)

    # OCHA blue horizontal rule at top
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(12)
    pPr = p._element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "24")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "009EDB")
    pBdr.append(bottom)
    pPr.append(pBdr)

    # Document type
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run("SITUATION ANALYSIS")
    run.font.name = FONT_NAME
    run.font.size = Pt(14)
    run.font.color.rgb = OCHA_BLUE
    run.font.bold = True
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # Title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run("Typhoon Sinlaku")
    run.font.name = FONT_NAME
    run.font.size = Pt(28)
    run.font.color.rgb = BLACK
    run.font.bold = True
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # Subtitle
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run("Chuuk State Humanitarian Situation Analysis")
    run.font.name = FONT_NAME
    run.font.size = Pt(18)
    run.font.color.rgb = GREY
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # ── Satellite image (centered, full width) ──
    if TITLE_IMAGE.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run()
        run.add_picture(str(TITLE_IMAGE), width=Inches(6.0))
        # Image caption
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(12)
        run = cap.add_run(
            "Typhoon Sinlaku approaching the Mariana Islands "
            "\u2014 NASA Earth Observatory VIIRS imagery, 13 April 2026."
        )
        run.font.name = FONT_NAME
        run.font.size = Pt(8)
        run.font.italic = True
        run.font.color.rgb = GREY
        _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # Metadata block
    metadata = [
        ("Country/Territory:", "Federated States of Micronesia \u2014 Chuuk State"),
        ("Crisis/Event:", "Typhoon Sinlaku (Category 5)"),
        ("Date of Publication:", "5 May 2026"),
        ("Reporting Period:", "8 April \u2013 5 May 2026"),
        ("Prepared by:", "OCHA / UNDAC \u2014 Secondary Data Review"),
        ("Primary Data Source:", "DECEM/IOM Official IDA Results (validated, SPREP)"),
    ]

    for label, value in metadata:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.space_before = Pt(0)
        run = p.add_run(label + "  ")
        run.font.name = FONT_NAME
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = BLACK
        _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)
        run = p.add_run(value)
        run.font.name = FONT_NAME
        run.font.size = Pt(11)
        run.font.color.rgb = BLACK
        _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # OCHA blue rule at bottom
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    pPr = p._element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "24")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "009EDB")
    pBdr.append(bottom)
    pPr.append(pBdr)

    # Disclaimer
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    run = p.add_run(
        "This document is for humanitarian decision-making purposes. "
        "It does not constitute an official position of the United Nations."
    )
    run.font.name = FONT_NAME
    run.font.size = Pt(8)
    run.font.italic = True
    run.font.color.rgb = GREY
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # Page break after title page
    doc.add_page_break()


def add_toc(doc):
    """Add a Table of Contents page with proper Word TOC field and styles.

    Uses Word's TOC field code with:
    - \\o "1-2" — include Heading 1 and Heading 2
    - \\h — clickable hyperlinks to headings
    - \\z — hide tab leaders in web view
    - \\u — use paragraph outline levels
    - \\t "Heading 1,1,Heading 2,2" — explicit style mapping

    Also configures TOC 1 and TOC 2 paragraph styles for proper indentation
    and dot-leader tab stops with right-aligned page numbers.
    """
    # ── Configure TOC styles for proper formatting ──
    # TOC 1: Top-level entries (bold, no indent)
    toc1_name = "TOC 1"
    if toc1_name not in [s.name for s in doc.styles]:
        toc1 = doc.styles.add_style(toc1_name, WD_STYLE_TYPE.PARAGRAPH)
        toc1.base_style = doc.styles["Normal"]
    else:
        toc1 = doc.styles[toc1_name]
    toc1.font.name = FONT_NAME
    toc1.font.size = Pt(12)
    toc1.font.bold = True
    toc1.font.color.rgb = BLACK
    toc1.paragraph_format.space_before = Pt(8)
    toc1.paragraph_format.space_after = Pt(4)
    toc1.paragraph_format.left_indent = Cm(0)
    _set_rfonts(toc1.element.get_or_add_rPr(), FONT_NAME)
    # Right-aligned tab stop with dot leader at page width minus margins
    tab_stops = toc1.paragraph_format.tab_stops
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    # TOC 2: Sub-level entries (normal weight, indented)
    toc2_name = "TOC 2"
    if toc2_name not in [s.name for s in doc.styles]:
        toc2 = doc.styles.add_style(toc2_name, WD_STYLE_TYPE.PARAGRAPH)
        toc2.base_style = doc.styles["Normal"]
    else:
        toc2 = doc.styles[toc2_name]
    toc2.font.name = FONT_NAME
    toc2.font.size = Pt(11)
    toc2.font.bold = False
    toc2.font.color.rgb = BLACK
    toc2.paragraph_format.space_before = Pt(2)
    toc2.paragraph_format.space_after = Pt(2)
    toc2.paragraph_format.left_indent = Cm(0.5)
    _set_rfonts(toc2.element.get_or_add_rPr(), FONT_NAME)
    tab_stops2 = toc2.paragraph_format.tab_stops
    tab_stops2.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    # ── TOC heading ──
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(18)
    run = p.add_run("Table of Contents")
    run.font.name = FONT_NAME
    run.font.size = Pt(18)
    run.font.color.rgb = OCHA_BLUE
    run.font.bold = True
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    # Insert TOC field code
    # This creates a proper Word TOC field that shows Heading 1-2 with page numbers
    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    fld_char_begin = OxmlElement("w:fldChar")
    fld_char_begin.set(qn("w:fldCharType"), "begin")
    run._element.append(fld_char_begin)

    run = paragraph.add_run()
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    # TOC \o "1-2" means include Heading 1 and Heading 2, \h = hyperlinks, \z = hide tab leader in web
    instr_text.text = ' TOC \\o "1-2" \\h \\z \\u '
    run._element.append(instr_text)

    run = paragraph.add_run()
    fld_char_separate = OxmlElement("w:fldChar")
    fld_char_separate.set(qn("w:fldCharType"), "separate")
    run._element.append(fld_char_separate)

    # Placeholder text shown before the TOC is updated
    run = paragraph.add_run("Right-click and select \u2018Update Field\u2019 to generate table of contents.")
    run.font.name = FONT_NAME
    run.font.size = Pt(11)
    run.font.color.rgb = GREY
    run.font.italic = True
    _set_rfonts(run._element.get_or_add_rPr(), FONT_NAME)

    run = paragraph.add_run()
    fld_char_end = OxmlElement("w:fldChar")
    fld_char_end.set(qn("w:fldCharType"), "end")
    run._element.append(fld_char_end)

    # Instruct Word to update fields on open (auto-update TOC)
    settings = doc.settings.element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")

    # Page break after TOC
    doc.add_page_break()


# ── Document builder ──


def build_docx(md_text, output_path):
    """Build the Word document from parsed markdown blocks."""
    import time, sys
    t0 = time.time()
    print(f"  Starting build_docx...", flush=True)
    doc = Document()
    print(f"  Document() in {time.time()-t0:.1f}s", flush=True)

    # ── Page setup (A4) ──
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    # ── Configure all styles ──
    setup_styles(doc)
    print(f"  Styles in {time.time()-t0:.1f}s", flush=True)

    # ── Title page and Table of Contents ──
    add_title_page(doc)
    add_toc(doc)

    # ── Parse and render ──
    blocks = parse_markdown(md_text)
    print(f"  Parsed {len(blocks)} blocks in {time.time()-t0:.1f}s", flush=True)
    sources_section = False

    th_style = doc.styles["SA Table Header"]
    tb_style = doc.styles["SA Table Body"]

    for block in blocks:
        btype = block[0]

        # ── Horizontal rule ──
        if btype == "hr":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            pPr = p._element.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "4")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "B0B0B0")
            pBdr.append(bottom)
            pPr.append(pBdr)
            continue

        # ── Headings (use built-in Heading 1/2/3 styles) ──
        if btype in ("h1", "h2", "h3"):
            text = block[1]
            level = int(btype[1])
            p = doc.add_heading(text, level=level)

            if text.startswith("Sources"):
                sources_section = True
            elif level <= 2:
                sources_section = False

            if text in IMAGE_INSERTS:
                img = IMAGE_INSERTS[text]
                add_image_with_caption(doc, img["path"], img["caption"],
                                       img["width"])
            if text in GALLERY_INSERTS:
                for gimg in GALLERY_INSERTS[text]:
                    add_image_with_caption(doc, gimg["path"], gimg["caption"],
                                           gimg["width"])
            continue

        # ── Paragraphs ──
        if btype == "para":
            text = block[1]

            # Source entries → SA Source Entry style + bookmark
            source_match = re.match(r'^(\d+)\.\s+', text)
            if sources_section and source_match:
                num = source_match.group(1)
                p = doc.add_paragraph(style="SA Source Entry")
                add_bookmark(p, f"source_{num}")
                add_rich_text(p, text)
                continue

            # Italic note paragraphs → SA Source Note style
            if (text.startswith("*") and text.endswith("*")
                    and not text.startswith("**")):
                p = doc.add_paragraph(style="SA Source Note")
                p.add_run(text.strip("*"))
                continue

            # Normal paragraph — inherits from Normal style
            p = doc.add_paragraph()
            add_rich_text(p, text)
            continue

        # ── Bullet points → List Bullet style ──
        if btype == "bullet":
            text = block[1]
            p = doc.add_paragraph(style="List Bullet")
            add_rich_text(p, text)
            continue

        # ── Inline images from markdown ──
        if btype == "image":
            alt_text = block[1]
            img_rel_path = block[2]
            # Resolve relative path from the markdown file's directory
            img_path = (MD_FILE.parent / img_rel_path).resolve()
            # Fallback: strip leading ../ segments and resolve from repo root
            if not img_path.exists():
                stripped = img_rel_path
                while stripped.startswith("../"):
                    stripped = stripped[3:]
                # Try from output/sinlaku-fsm/ (one level up from reports/)
                alt_path = (MD_FILE.parent.parent / stripped).resolve()
                if alt_path.exists():
                    img_path = alt_path
                else:
                    # Try from repo root
                    img_path = (BASE / stripped).resolve()
            if img_path.exists():
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run()
                run.add_picture(str(img_path), width=Inches(6.2))
            else:
                p = doc.add_paragraph(style="SA Source Note")
                p.add_run(f"[Image not found: {img_path.name}]")
            continue

        # ── Tables ──
        if btype == "table":
            rows = block[1]
            if not rows:
                continue

            num_cols = len(rows[0])
            table = doc.add_table(rows=len(rows), cols=num_cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = True
            set_table_borders(table)

            for r_idx, row_data in enumerate(rows):
                for c_idx, cell_text in enumerate(row_data):
                    if c_idx >= num_cols:
                        break
                    cell = table.cell(r_idx, c_idx)
                    cell.text = ""
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)

                    if r_idx == 0:
                        set_cell_shading(cell, LIGHT_BLUE_BG)
                        add_rich_text(p, cell_text, base_size=Pt(9),
                                      bold=True, char_style=th_style)
                    else:
                        add_rich_text(p, cell_text, base_size=Pt(9),
                                      char_style=tb_style)

            # Spacer after table
            spacer = doc.add_paragraph()
            spacer.paragraph_format.space_before = Pt(2)
            spacer.paragraph_format.space_after = Pt(2)
            continue

    print(f"  Rendered blocks in {time.time()-t0:.1f}s", flush=True)
    doc.save(str(output_path))
    print(f"  Saved in {time.time()-t0:.1f}s", flush=True)
    return output_path


# ── Main ──


def main():
    print("Starting export...", flush=True)
    md_text = MD_FILE.read_text(encoding="utf-8")
    out = build_docx(md_text, DOCX_FILE)
    print(f"Exported: {out}")
    print()
    print("Styles defined in document:")
    print("  Normal, Heading 1-3, List Bullet")
    print("  SA Caption, SA Source Note, SA Source Entry")
    print("  SA Table Header, SA Table Body")
    print(f"  Font: {FONT_NAME} (set in docDefaults + all styles)")
    print()
    print("Maps (heading-triggered):")
    for name, img in IMAGE_INSERTS.items():
        status = "OK" if img["path"].exists() else "MISSING"
        print(f"  [{status}] {img['path'].name} (after '{name}')")
    print()

    # Check inline images referenced in markdown
    img_re = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')
    inline_count = 0
    for m in img_re.finditer(md_text):
        rel = m.group(2)
        img_path = (MD_FILE.parent / rel).resolve()
        if not img_path.exists() and rel.startswith("../../"):
            img_path = (BASE / rel.replace("../../", "", 1)).resolve()
        status = "OK" if img_path.exists() else "MISSING"
        print(f"  [{status}] {img_path.name}")
        inline_count += 1
    print(f"  Total inline images: {inline_count}")


if __name__ == "__main__":
    main()
