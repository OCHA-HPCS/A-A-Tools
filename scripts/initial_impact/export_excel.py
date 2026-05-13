"""Excel workbook exporter for Initial Impact.

Generates an Excel workbook with Summary, Admin Exposure, Infrastructure,
Sources, Data Gaps, and Methodology sheets from the report data model.

Roadmap ID: II-11.03
"""

from __future__ import annotations

import logging
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .report_model import InitialImpactReport

logger = logging.getLogger(__name__)

# Styles
HEADER_FONT = Font(bold=True, size=11)
TITLE_FONT = Font(bold=True, size=14)
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT_WHITE = Font(bold=True, size=11, color="FFFFFF")
WRAP = Alignment(wrap_text=True, vertical="top")


def export_excel(report: InitialImpactReport, output_path: Path) -> Path:
    """Export the report model as an Excel workbook.

    Args:
        report: Populated InitialImpactReport.
        output_path: Where to write the .xlsx file.

    Returns:
        Path to the written Excel file.
    """
    wb = Workbook()

    # Sheet 1: Summary (default sheet)
    _sheet_summary(wb.active, report)

    # Sheet 2: Admin Exposure
    _sheet_admin_exposure(wb.create_sheet("Admin Exposure"), report)

    # Sheet 3: Infrastructure
    _sheet_infrastructure(wb.create_sheet("Infrastructure"), report)

    # Sheet 4: Sources
    _sheet_sources(wb.create_sheet("Sources"), report)

    # Sheet 5: Data Gaps
    _sheet_data_gaps(wb.create_sheet("Data Gaps"), report)

    # Sheet 6: Methodology
    _sheet_methodology(wb.create_sheet("Methodology"), report)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(output_path))
    logger.info("Wrote Excel workbook: %s", output_path)
    return output_path


# ---------------------------------------------------------------------------
# Sheet builders
# ---------------------------------------------------------------------------


def _apply_header_row(ws, row: int, headers: list[str]) -> None:
    """Style a header row with blue background and white text."""
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = HEADER_FONT_WHITE
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _auto_width(ws, min_width: int = 10, max_width: int = 50) -> None:
    """Auto-adjust column widths based on content."""
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, min_width), max_width)


def _sheet_summary(ws, report: InitialImpactReport) -> None:
    ws.title = "Summary"
    ev = report.event
    h = report.headline

    # Title
    ws.cell(row=1, column=1, value=f"Initial Impact Estimate — {ev.name or ev.slug}").font = TITLE_FONT
    ws.merge_cells("A1:D1")

    # Event metadata
    meta_rows = [
        ("Event Slug", ev.slug),
        ("Event Name", ev.name),
        ("Hazard Type", ev.hazard_type),
        ("Activation Level", ev.activation_level),
        ("Countries", ", ".join(ev.iso3_list)),
        ("Event Date", ev.dates.get("event_date", "")),
        ("GDACS Event ID", ev.gdacs_event_id or ""),
        ("GLIDE", ev.glide or ""),
        ("Report Generated", report.generated_at),
    ]

    row = 3
    _apply_header_row(ws, row, ["Field", "Value"])
    row += 1
    for label, value in meta_rows:
        ws.cell(row=row, column=1, value=label).font = HEADER_FONT
        ws.cell(row=row, column=2, value=str(value) if value else "")
        row += 1

    # Headline totals
    row += 1
    ws.cell(row=row, column=1, value="Headline Exposure Totals").font = TITLE_FONT
    row += 1
    _apply_header_row(ws, row, ["Indicator", "Value"])
    row += 1

    headline_rows = [
        ("Selected Countries", ", ".join(h.selected_countries)),
        ("Total Population Exposed", h.exposed_population_total if h.exposed_population_total > 0 else None),
        ("— Population Exposed ≥64 kt", h.exposed_population_64kt),
        ("— Population Exposed ≥50 kt", h.exposed_population_50kt),
        ("— Population Exposed ≥34 kt", h.exposed_population_34kt),
        ("Buildings Exposed", h.exposed_buildings),
        ("Health Facilities Exposed", h.health_facilities_exposed),
        ("Education Facilities Exposed", h.education_facilities_exposed),
        ("Road km Exposed", h.road_km_exposed),
        ("Confidence", h.confidence),
    ]

    for label, value in headline_rows:
        ws.cell(row=row, column=1, value=label).font = HEADER_FONT
        if isinstance(value, (int, float)) and value is not None:
            ws.cell(row=row, column=2, value=value).number_format = "#,##0" if isinstance(value, int) else "#,##0.0"
        else:
            ws.cell(row=row, column=2, value=str(value) if value is not None else "N/A")
        row += 1

    # Key messages
    row += 1
    ws.cell(row=row, column=1, value="Key Messages").font = TITLE_FONT
    row += 1
    for msg in report.sections.key_messages:
        ws.cell(row=row, column=1, value=msg).alignment = WRAP
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        row += 1

    # Confidence
    cg = report.sections.confidence_and_data_gaps
    row += 1
    ws.cell(row=row, column=1, value="Confidence Assessment").font = TITLE_FONT
    row += 1
    ws.cell(row=row, column=1, value="Overall Confidence").font = HEADER_FONT
    ws.cell(row=row, column=2, value=cg.get("overall_confidence", "low"))
    row += 1
    ws.cell(row=row, column=1, value="Confidence Score").font = HEADER_FONT
    ws.cell(row=row, column=2, value=cg.get("confidence_score", 0.0))
    row += 1

    _auto_width(ws)


def _sheet_admin_exposure(ws, report: InitialImpactReport) -> None:
    headers = [
        "Admin PCode", "Admin Name", "ISO3", "Admin Level", "Parent PCode",
        "Max Band", "Area km²", "Pop. Total", "Pop. ≥64kt", "Pop. ≥50kt",
        "Pop. ≥34kt", "Buildings", "Health Fac.", "Education Fac.", "Road km",
    ]
    _apply_header_row(ws, 1, headers)

    for row_idx, row in enumerate(report.sections.admin_exposure, 2):
        ws.cell(row=row_idx, column=1, value=row.admin_pcode)
        ws.cell(row=row_idx, column=2, value=row.admin_name)
        ws.cell(row=row_idx, column=3, value=row.iso3)
        ws.cell(row=row_idx, column=4, value=str(row.admin_level))
        ws.cell(row=row_idx, column=5, value=row.parent_pcode)
        ws.cell(row=row_idx, column=6, value=row.max_band)
        ws.cell(row=row_idx, column=7, value=round(row.area_km2_total, 2)).number_format = "#,##0.00"
        ws.cell(row=row_idx, column=8, value=row.population_total).number_format = "#,##0"
        ws.cell(row=row_idx, column=9, value=row.population_64kt).number_format = "#,##0"
        ws.cell(row=row_idx, column=10, value=row.population_50kt).number_format = "#,##0"
        ws.cell(row=row_idx, column=11, value=row.population_34kt).number_format = "#,##0"
        ws.cell(row=row_idx, column=12, value=row.buildings_total).number_format = "#,##0"
        ws.cell(row=row_idx, column=13, value=row.health_facilities).number_format = "#,##0"
        ws.cell(row=row_idx, column=14, value=row.education_facilities).number_format = "#,##0"
        ws.cell(row=row_idx, column=15, value=round(row.road_km, 2)).number_format = "#,##0.00"

    _auto_width(ws)

    if not report.sections.admin_exposure:
        ws.cell(row=2, column=1, value="No admin exposure data available.")


def _sheet_infrastructure(ws, report: InitialImpactReport) -> None:
    # Per-admin infrastructure rows
    headers = [
        "Admin PCode", "Admin Name", "ISO3", "Health Facilities",
        "Education Facilities", "Road km", "Buildings",
    ]
    _apply_header_row(ws, 1, headers)

    rows_with_infra = [
        r for r in report.sections.admin_exposure
        if r.health_facilities > 0 or r.education_facilities > 0 or r.road_km > 0 or r.buildings_total > 0
    ]

    if not rows_with_infra:
        ws.cell(row=2, column=1, value="No infrastructure exposure data available.")
        _auto_width(ws)
        return

    for row_idx, row in enumerate(rows_with_infra, 2):
        ws.cell(row=row_idx, column=1, value=row.admin_pcode)
        ws.cell(row=row_idx, column=2, value=row.admin_name)
        ws.cell(row=row_idx, column=3, value=row.iso3)
        ws.cell(row=row_idx, column=4, value=row.health_facilities).number_format = "#,##0"
        ws.cell(row=row_idx, column=5, value=row.education_facilities).number_format = "#,##0"
        ws.cell(row=row_idx, column=6, value=round(row.road_km, 2)).number_format = "#,##0.00"
        ws.cell(row=row_idx, column=7, value=row.buildings_total).number_format = "#,##0"

    _auto_width(ws)


def _sheet_sources(ws, report: InitialImpactReport) -> None:
    headers = ["Source ID", "Type", "Title", "Publisher", "URL", "Retrieved"]
    _apply_header_row(ws, 1, headers)

    if not report.sections.source_list:
        ws.cell(row=2, column=1, value="No source records available.")
        _auto_width(ws)
        return

    for row_idx, src in enumerate(report.sections.source_list, 2):
        ws.cell(row=row_idx, column=1, value=src.source_id)
        ws.cell(row=row_idx, column=2, value=src.source_type)
        ws.cell(row=row_idx, column=3, value=src.title)
        ws.cell(row=row_idx, column=4, value=src.publisher or "")
        ws.cell(row=row_idx, column=5, value=src.url or "")
        ws.cell(row=row_idx, column=6, value=src.retrieved_at or "")

    _auto_width(ws)


def _sheet_data_gaps(ws, report: InitialImpactReport) -> None:
    headers = ["Source", "Status", "Message", "ISO3", "Confidence Penalty", "Fallback Used"]
    _apply_header_row(ws, 1, headers)

    if not report.sections.data_gaps:
        ws.cell(row=2, column=1, value="No data gaps recorded.")
        _auto_width(ws)
        return

    for row_idx, gap in enumerate(report.sections.data_gaps, 2):
        ws.cell(row=row_idx, column=1, value=gap.source)
        ws.cell(row=row_idx, column=2, value=gap.status)
        ws.cell(row=row_idx, column=3, value=gap.message).alignment = WRAP
        ws.cell(row=row_idx, column=4, value=gap.iso3 or "")
        ws.cell(row=row_idx, column=5, value=gap.confidence_penalty).number_format = "0.00"
        ws.cell(row=row_idx, column=6, value=gap.fallback_used or "")

    _auto_width(ws)


def _sheet_methodology(ws, report: InitialImpactReport) -> None:
    ws.cell(row=1, column=1, value="Methodology").font = TITLE_FONT
    ws.merge_cells("A1:D1")

    if not report.sections.methodology:
        ws.cell(row=3, column=1, value="No methodology notes available.")
        return

    for row_idx, note in enumerate(report.sections.methodology, 3):
        ws.cell(row=row_idx, column=1, value=note).alignment = WRAP
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=4)

    # Version info
    row = len(report.sections.methodology) + 4
    ws.cell(row=row, column=1, value="Generator Version").font = HEADER_FONT
    ws.cell(row=row, column=2, value=report.generator_version)
    row += 1
    ws.cell(row=row, column=1, value="Generated At").font = HEADER_FONT
    ws.cell(row=row, column=2, value=report.generated_at)

    _auto_width(ws)
