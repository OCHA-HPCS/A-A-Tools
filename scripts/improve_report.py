"""Ingest a ChatGPT-generated SA report (.docx), clean it up, insert maps,
apply professional formatting, and produce an improved output document.

Usage:
    python scripts/improve_report.py <input.docx> <output.docx> [--maps-dir output/maps]

Works for both Cyclone Maila and Typhoon Sinlaku reports.
"""

import argparse
import re
import sys
from pathlib import Path

from copy import deepcopy

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


# ── Cleaning patterns ──

# ChatGPT template-reference artifacts
ARTIFACT_PATTERNS = [
    re.compile(r"\s*fileciteturn\d+file\d+\s*", re.IGNORECASE),
    re.compile(r"\s*【\d+†source】\s*"),
    re.compile(r"\s*\[oai_citation[^\]]*\]\s*"),
    # New-style PUC-wrapped filecite: \ue200filecite\ue202turn2file0\ue201
    re.compile(r"[\ue200-\ue2ff]*filecite[\ue200-\ue2ff]*turn\d+file\d+[\ue200-\ue2ff]*", re.IGNORECASE),
    # Stray private-use Unicode characters left by ChatGPT
    re.compile(r"[\ue000-\uf8ff]+"),
]

# Inline citation brackets like [1] [2] — keep them but clean whitespace
CITATION_CLEANUP = re.compile(r"\s*(\[\d+\])\s*(\[\d+\])")


def clean_text(text: str) -> str:
    """Remove ChatGPT artifacts from paragraph text."""
    for pat in ARTIFACT_PATTERNS:
        text = pat.sub("", text)
    # Collapse multiple citation refs: [1] [2] → [1][2]
    text = CITATION_CLEANUP.sub(r"\1\2", text)
    return text.strip()


def clean_paragraphs(doc: Document) -> int:
    """Clean all paragraph texts, return count of cleaned paragraphs."""
    cleaned = 0
    for para in doc.paragraphs:
        original = para.text
        new_text = clean_text(original)
        if new_text != original:
            # Preserve runs structure — modify the first run, clear the rest
            if para.runs:
                para.runs[0].text = new_text
                for run in para.runs[1:]:
                    run.text = ""
            cleaned += 1
    return cleaned


def clean_tables(doc: Document) -> int:
    """Clean all table cell texts."""
    cleaned = 0
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    original = para.text
                    new_text = clean_text(original)
                    if new_text != original:
                        if para.runs:
                            para.runs[0].text = new_text
                            for run in para.runs[1:]:
                                run.text = ""
                        cleaned += 1
    return cleaned


# ── Map insertion ──

def detect_cyclone(doc: Document) -> str:
    """Detect which cyclone the report is about from title."""
    for para in doc.paragraphs:
        text = para.text.lower()
        if "maila" in text:
            return "maila"
        if "sinlaku" in text:
            return "sinlaku"
    return "unknown"


def get_map_files(maps_dir: Path, cyclone: str) -> list[tuple[str, Path]]:
    """Return list of (caption, path) for maps matching the cyclone."""
    maps = []
    if cyclone == "maila":
        candidates = [
            ("Figure 1: Cyclone Maila — Regional Severity Overview (PNG & Solomon Islands)",
             "maila_regional_overview.png"),
            ("Figure 2: Cyclone Maila — Papua New Guinea Province-Level Severity",
             "maila_png_detail.png"),
            ("Figure 3: Cyclone Maila — Solomon Islands Province-Level Severity",
             "maila_si_detail.png"),
        ]
    elif cyclone == "sinlaku":
        candidates = [
            ("Figure 1: Typhoon Sinlaku — Regional Severity Overview (CNMI, Guam & FSM)",
             "sinlaku_regional_overview.png"),
            ("Figure 2: Typhoon Sinlaku — FSM State-Level Severity",
             "sinlaku_fsm_detail.png"),
        ]
    else:
        return maps

    for caption, filename in candidates:
        path = maps_dir / filename
        if path.exists():
            maps.append((caption, path))
    return maps


def find_insertion_point(doc: Document, after_heading: str) -> int | None:
    """Find the paragraph index right after a heading containing the given text."""
    for i, para in enumerate(doc.paragraphs):
        if para.style.name.startswith("Heading") and after_heading.lower() in para.text.lower():
            return i + 1
    return None


def insert_maps_after_heading(doc: Document, maps: list[tuple[str, Path]], after_text: str) -> int:
    """Insert map images after a specific heading. Returns count of maps inserted."""
    idx = find_insertion_point(doc, after_text)
    if idx is None:
        # Fallback: insert after Executive Summary
        idx = find_insertion_point(doc, "executive summary")
    if idx is None:
        idx = 2  # fallback to near top

    inserted = 0
    # We need to insert into the document XML directly since python-docx
    # doesn't have a great insert-at-position API.
    # Instead, we'll add maps after the "Situation at a glance" heading.
    for caption, path in maps:
        # Find the paragraph element at the target index
        target_para = doc.paragraphs[idx] if idx < len(doc.paragraphs) else None
        if target_para is None:
            break

        # Create a new paragraph for the image
        new_para = doc.add_paragraph()
        new_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = new_para.add_run()
        run.add_picture(str(path), width=Inches(6.0))

        # Create caption paragraph
        cap_para = doc.add_paragraph()
        cap_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap_run = cap_para.add_run(caption)
        cap_run.font.size = Pt(9)
        cap_run.font.italic = True
        cap_run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

        # Move the new paragraphs to the insertion point
        target_element = target_para._element
        target_element.addprevious(new_para._element)
        target_element.addprevious(cap_para._element)

        inserted += 1
        idx += 2  # account for the two paragraphs we just inserted

    return inserted


# ── Professional formatting ──

def style_header_metadata(doc: Document) -> None:
    """Style the header/metadata paragraphs at the top of the document."""
    for para in doc.paragraphs[:10]:
        if para.style.name == "First Paragraph" and para.text:
            # Make metadata lines slightly smaller and grey
            for run in para.runs:
                if run.font.size is None or run.font.size > Pt(10):
                    run.font.size = Pt(10)
                    run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)


def style_tables(doc: Document) -> None:
    """Apply consistent table styling."""
    for table in doc.tables:
        # Set table style if available
        try:
            table.style = doc.styles["Table Grid"]
        except KeyError:
            pass

        # Style header row
        if table.rows:
            for cell in table.rows[0].cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.font.bold = True
                        run.font.size = Pt(9)

        # Style data cells
        for row in table.rows[1:]:
            for cell in row.cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        if run.font.size is None or run.font.size > Pt(9):
                            run.font.size = Pt(9)


def add_page_numbers(doc: Document) -> None:
    """Add page numbers to footer."""
    for section in doc.sections:
        footer = section.footer
        footer.is_linked_to_previous = False
        if not footer.paragraphs[0].text:
            para = footer.paragraphs[0]
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run()
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

            # Add page number field
            fldChar1 = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "begin"})
            run._element.append(fldChar1)
            instrText = run._element.makeelement(qn("w:instrText"), {})
            instrText.text = " PAGE "
            run._element.append(instrText)
            fldChar2 = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "separate"})
            run._element.append(fldChar2)
            fldChar3 = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "end"})
            run._element.append(fldChar3)


def set_margins(doc: Document) -> None:
    """Set professional margins."""
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)


# ── Table splitting (separate by country) ──

# Province-to-country mapping for Cyclone Maila
PNG_PROVINCES = {
    "east new britain", "bougainville", "milne bay",
    "west new britain", "morobe", "oro", "northern (oro)",
    "oro / northern", "new ireland", "manus", "east sepik",
    "west sepik", "sandaun", "west sepik / sandaun",
}
SI_PROVINCES = {
    "western province", "choiseul", "isabel", "guadalcanal",
    "central islands", "malaita", "makira", "makira-ulawa",
    "temotu", "rennell-bell", "honiara", "western",
}

# Sinlaku territory groups
US_TERRITORIES = {"cnmi", "guam"}
FSM_TERRITORIES = {"chuuk", "chuuk state", "fsm"}


def _classify_column(header_text: str) -> str:
    """Classify a column header as 'png', 'si', or 'label'."""
    h = header_text.strip().lower()
    if any(p in h for p in PNG_PROVINCES):
        return "png"
    if any(p in h for p in SI_PROVINCES):
        return "si"
    # The first column is typically "Indicator" / "Dimension" etc.
    return "label"


def _extract_table_data(table) -> list[list[str]]:
    """Extract cell text from a table as a 2D list."""
    data = []
    for row in table.rows:
        data.append([cell.text for cell in row.cells])
    return data


def _create_split_table(doc, data: list[list[str]], col_indices: list[int],
                        country_label: str) -> None:
    """Create a new table in the document with selected columns."""
    if not data or not col_indices:
        return

    nrows = len(data)
    ncols = len(col_indices)

    # Add a country heading paragraph
    heading_para = doc.add_paragraph()
    heading_run = heading_para.add_run(country_label)
    heading_run.font.bold = True
    heading_run.font.size = Pt(11)

    # Create table
    new_table = doc.add_table(rows=nrows, cols=ncols)
    try:
        new_table.style = doc.styles["Table Grid"]
    except KeyError:
        pass

    for r_idx in range(nrows):
        for c_out, c_in in enumerate(col_indices):
            cell = new_table.cell(r_idx, c_out)
            cell.text = data[r_idx][c_in]
            # Style
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
                    if r_idx == 0:
                        run.font.bold = True

    return heading_para, new_table


def split_glance_table_by_country(doc: Document, cyclone: str) -> int:
    """Find ALL tables that mix provinces from both countries and split them.

    For Maila: splits PNG / Solomon Islands columns into separate tables.
    For Sinlaku: splits US Territories (CNMI, Guam) / FSM (Chuuk) columns.

    Returns count of tables split.
    """
    if cyclone == "maila":
        group_a_names = PNG_PROVINCES
        group_b_names = SI_PROVINCES
        label_a = "Papua New Guinea"
        label_b = "Solomon Islands"
    elif cyclone == "sinlaku":
        group_a_names = {"cnmi", "guam"}
        group_b_names = {"chuuk", "chuuk state", "fsm"}
        label_a = "US Territories (CNMI & Guam)"
        label_b = "Federated States of Micronesia (Chuuk State)"
    else:
        return 0

    def _classify(header_text: str) -> str:
        h = header_text.strip().lower()
        if any(p in h for p in group_a_names):
            return "a"
        if any(p in h for p in group_b_names):
            return "b"
        return "label"

    # Collect all mixed tables first, then split (avoid modifying while iterating)
    mixed_tables = []
    for table in doc.tables:
        if not table.rows:
            continue
        headers = [c.text.strip().lower() for c in table.rows[0].cells]
        has_a = any(any(p in h for p in group_a_names) for h in headers)
        has_b = any(any(p in h for p in group_b_names) for h in headers)
        if has_a and has_b:
            mixed_tables.append(table)

    split_count = 0
    for target_table in mixed_tables:
        headers = [c.text.strip() for c in target_table.rows[0].cells]
        col_classes = [_classify(h) for h in headers]

        label_cols = [i for i, c in enumerate(col_classes) if c == "label"]
        a_cols = [i for i, c in enumerate(col_classes) if c == "a"]
        b_cols = [i for i, c in enumerate(col_classes) if c == "b"]

        if not a_cols or not b_cols:
            continue

        data = _extract_table_data(target_table)
        a_indices = label_cols + a_cols
        b_indices = label_cols + b_cols

        original_element = target_table._tbl
        parent = original_element.getparent()

        a_heading, a_table = _create_split_table(doc, data, a_indices, label_a)
        b_heading, b_table = _create_split_table(doc, data, b_indices, label_b)
        spacer = doc.add_paragraph("")

        for element in [a_heading._element, a_table._tbl,
                        spacer._element,
                        b_heading._element, b_table._tbl]:
            original_element.addprevious(element)

        parent.remove(original_element)
        split_count += 1

    return split_count


def _classify_row(row_cells: list[str], group_a: set[str], group_b: set[str]) -> str:
    """Classify a row by checking if the first text cell matches a country group."""
    for cell_text in row_cells:
        h = cell_text.strip().lower()
        if any(p in h for p in group_a):
            return "a"
        if any(p in h for p in group_b):
            return "b"
    return "unknown"


def _create_split_table_from_rows(doc, header_row: list[str],
                                  data_rows: list[list[str]],
                                  country_label: str):
    """Create a new table from selected rows."""
    if not data_rows:
        return None, None

    nrows = 1 + len(data_rows)  # header + data
    ncols = len(header_row)

    heading_para = doc.add_paragraph()
    heading_run = heading_para.add_run(country_label)
    heading_run.font.bold = True
    heading_run.font.size = Pt(11)

    new_table = doc.add_table(rows=nrows, cols=ncols)
    try:
        new_table.style = doc.styles["Table Grid"]
    except KeyError:
        pass

    # Write header
    for c_idx, val in enumerate(header_row):
        cell = new_table.cell(0, c_idx)
        cell.text = val
        for para in cell.paragraphs:
            for run in para.runs:
                run.font.size = Pt(9)
                run.font.bold = True

    # Write data rows
    for r_idx, row_data in enumerate(data_rows):
        for c_idx, val in enumerate(row_data):
            if c_idx < ncols:
                cell = new_table.cell(r_idx + 1, c_idx)
                cell.text = val
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(9)

    return heading_para, new_table


def split_row_tables_by_country(doc: Document, cyclone: str) -> int:
    """Split tables where provinces/territories appear as ROW identifiers.

    These are tables like People Impacted, Housing, Basic Services where the
    first column contains province names from both countries.

    Returns count of tables split.
    """
    if cyclone == "maila":
        group_a = PNG_PROVINCES
        group_b = SI_PROVINCES
        label_a = "Papua New Guinea"
        label_b = "Solomon Islands"
    elif cyclone == "sinlaku":
        group_a = US_TERRITORIES
        group_b = FSM_TERRITORIES
        label_a = "US Territories (CNMI & Guam)"
        label_b = "Federated States of Micronesia (Chuuk State)"
    else:
        return 0

    # Find tables with province names in row data (first column)
    mixed_tables = []
    for table in doc.tables:
        if len(table.rows) < 3:
            continue
        # Check data rows (skip header) for mixed country presence
        has_a = False
        has_b = False
        for row in table.rows[1:]:
            first_cell = row.cells[0].text.strip().lower()
            if any(p in first_cell for p in group_a):
                has_a = True
            if any(p in first_cell for p in group_b):
                has_b = True
        if has_a and has_b:
            mixed_tables.append(table)

    split_count = 0
    for target_table in mixed_tables:
        data = _extract_table_data(target_table)
        header_row = data[0]

        a_rows = []
        b_rows = []
        for row_data in data[1:]:
            classification = _classify_row(row_data, group_a, group_b)
            if classification == "a":
                a_rows.append(row_data)
            elif classification == "b":
                b_rows.append(row_data)
            # "unknown" rows (totals, monitoring-only areas, etc.) are dropped
            # from the split and would appear in the combined totals

        if not a_rows or not b_rows:
            continue

        original_element = target_table._tbl
        parent = original_element.getparent()

        a_heading, a_table = _create_split_table_from_rows(
            doc, header_row, a_rows, label_a)
        spacer = doc.add_paragraph("")
        b_heading, b_table = _create_split_table_from_rows(
            doc, header_row, b_rows, label_b)

        for element in [a_heading._element, a_table._tbl,
                        spacer._element,
                        b_heading._element, b_table._tbl]:
            original_element.addprevious(element)

        parent.remove(original_element)
        split_count += 1

    return split_count


# ── Citation cleanup ──

def clean_citation_block(doc: Document) -> int:
    """Remove duplicate URLs in the citation/endnotes block at the end."""
    seen_urls = set()
    removed = 0
    # Find citation paragraphs (typically at the end, starting with [N])
    in_citations = False
    for para in doc.paragraphs:
        text = para.text.strip()
        if re.match(r"^\[\d+\]", text):
            in_citations = True
        if in_citations and text.startswith("http"):
            if text in seen_urls:
                # Clear duplicate URL line
                for run in para.runs:
                    run.text = ""
                removed += 1
            else:
                seen_urls.add(text)
    return removed


# ── Severity label correction ──

# Old ChatGPT labels → official OCHA intersectoral severity phase labels
SEVERITY_LABEL_FIXES = {
    "Stress": "Low impact",
    "Stressed": "Low impact",
    "Severe": "Moderate impact",
    "Crisis": "Moderate impact",
    "Extreme": "High impact",
    "Emergency": "High impact",
    "Catastrophic": "Extreme impact / critical conditions",
    "Catastrophe": "Extreme impact / critical conditions",
    "None / Minimal": "Minimal impact / adequate conditions",
    "Minimal": "Minimal impact",
}


def fix_severity_labels(doc: Document) -> int:
    """Fix outdated phase labels in tables to official OCHA terminology."""
    fixed = 0
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    for old_label, new_label in SEVERITY_LABEL_FIXES.items():
                        if old_label in para.text:
                            for run in para.runs:
                                if old_label in run.text:
                                    run.text = run.text.replace(old_label, new_label)
                                    fixed += 1
    return fixed


# ── Main pipeline ──

def improve_report(input_path: Path, output_path: Path, maps_dir: Path | None = None) -> None:
    """Main pipeline: load → clean → insert maps → format → save."""
    print(f"\n=== Improving report: {input_path.name} ===")

    doc = Document(str(input_path))
    cyclone = detect_cyclone(doc)
    print(f"  Detected cyclone: {cyclone}")

    # Step 1: Clean artifacts
    p_cleaned = clean_paragraphs(doc)
    t_cleaned = clean_tables(doc)
    print(f"  Cleaned {p_cleaned} paragraphs + {t_cleaned} table cells (artifacts removed)")

    # Step 2: Clean duplicate citation URLs
    dup_removed = clean_citation_block(doc)
    print(f"  Removed {dup_removed} duplicate citation URLs")

    # Step 2b: Fix severity labels to official OCHA terminology
    sev_fixed = fix_severity_labels(doc)
    if sev_fixed:
        print(f"  Fixed {sev_fixed} severity label(s) to official terminology")

    # Step 3: Split multi-country tables by country
    col_split = split_glance_table_by_country(doc, cyclone)
    row_split = split_row_tables_by_country(doc, cyclone)
    total_split = col_split + row_split
    if total_split:
        print(f"  Split {total_split} mixed table(s) into separate country tables"
              f" ({col_split} column-based, {row_split} row-based)")

    # Step 4: Insert maps
    if maps_dir and maps_dir.exists():
        maps = get_map_files(maps_dir, cyclone)
        if maps:
            inserted = insert_maps_after_heading(doc, maps, "situation at a glance")
            print(f"  Inserted {inserted} severity maps")
        else:
            print(f"  No maps found for {cyclone} in {maps_dir}")
    else:
        print("  Skipping map insertion (no maps directory)")

    # Step 5: Apply formatting
    style_header_metadata(doc)
    style_tables(doc)
    set_margins(doc)
    add_page_numbers(doc)
    print("  Applied professional formatting (margins, table styles, page numbers)")

    # Step 6: Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"  Saved improved report: {output_path}")
    print(f"\n=== Done ===")


def main():
    parser = argparse.ArgumentParser(description="Improve ChatGPT SA report")
    parser.add_argument("input", type=Path, help="Input .docx file")
    parser.add_argument("output", type=Path, help="Output .docx file")
    parser.add_argument("--maps-dir", type=Path, default=None,
                        help="Directory containing severity map PNGs")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}")
        sys.exit(1)

    improve_report(args.input, args.output, args.maps_dir)


if __name__ == "__main__":
    main()
