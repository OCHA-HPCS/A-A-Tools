"""Word report exporter for Initial Impact.

Generates a Word document from the report data model using python-docx.
Embeds the map PNG when available; includes a visible caveat otherwise.

Roadmap ID: II-11.04
"""

from __future__ import annotations

import logging
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt

from .report_model import InitialImpactReport

logger = logging.getLogger(__name__)

# Page width for table fitting (letter page minus 1" margins each side)
TABLE_WIDTH_INCHES = 6.5


def export_word(report: InitialImpactReport, output_path: Path) -> Path:
    """Export the report model as a Word document.

    Args:
        report: Populated InitialImpactReport.
        output_path: Where to write the .docx file.

    Returns:
        Path to the written Word file.
    """
    doc = Document()

    # Set default font
    style = doc.styles["Normal"]
    style.font.size = Pt(10)
    style.font.name = "Calibri"

    # 1. Title
    _section_title(doc, report)

    # 2. Map
    _section_map(doc, report)

    # 2b. Storm track map
    _section_storm_track(doc, report)

    # 3. Key messages / Situation overview
    _section_key_messages(doc, report)

    # 4. Exposure summary
    _section_exposure_summary(doc, report)

    # 4b. Charts
    _section_charts(doc, report)

    # 5. Priority admin areas
    _section_priority_admin(doc, report)

    # 6. Infrastructure
    _section_infrastructure(doc, report)

    # 6b. Humanitarian impact narrative
    _section_humanitarian_impact(doc, report)

    # 7. Confidence and data gaps
    _section_confidence(doc, report)

    # 8. Source comparison
    _section_source_comparison(doc, report)

    # 8b. Background context and key reports
    _section_background_context(doc, report)

    # 9. Methodology
    _section_methodology(doc, report)

    # 10. Sources
    _section_sources(doc, report)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    logger.info("Wrote Word report: %s", output_path)
    return output_path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _add_table(doc, headers: list[str], rows: list[list[str]]) -> None:
    """Add a formatted table to the document."""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Light Grid Accent 1"

    # Header row
    for col_idx, header in enumerate(headers):
        cell = table.rows[0].cells[col_idx]
        cell.text = header
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
                run.font.size = Pt(9)

    # Data rows
    for row_idx, row_data in enumerate(rows, 1):
        for col_idx, value in enumerate(row_data):
            cell = table.rows[row_idx].cells[col_idx]
            cell.text = str(value) if value is not None else ""
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(9)

    doc.add_paragraph()


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------


def _section_title(doc, report: InitialImpactReport) -> None:
    ev = report.event
    title = f"Initial Impact Estimate — {ev.name or ev.slug}"
    doc.add_heading(title, level=0)

    meta_parts = []
    if ev.hazard_type:
        meta_parts.append(f"Hazard type: {ev.hazard_type}")
    if ev.activation_level:
        meta_parts.append(f"Activation level: {ev.activation_level}")
    if ev.iso3_list:
        meta_parts.append(f"Countries: {', '.join(ev.iso3_list)}")
    if ev.dates.get("event_date"):
        meta_parts.append(f"Event date: {ev.dates['event_date']}")
    if ev.gdacs_event_id:
        meta_parts.append(f"GDACS event ID: {ev.gdacs_event_id}")
    meta_parts.append(f"Report generated: {report.generated_at}")

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    for i, part in enumerate(meta_parts):
        if i > 0:
            p.add_run(" | ")
        run = p.add_run(part)
        run.font.size = Pt(9)


def _section_map(doc, report: InitialImpactReport) -> None:
    if report.assets.map_png and Path(report.assets.map_png).exists():
        doc.add_heading("Overview Map", level=1)
        try:
            doc.add_picture(report.assets.map_png, width=Inches(TABLE_WIDTH_INCHES))
        except Exception as e:
            logger.warning("Could not embed map image: %s", e)
            p = doc.add_paragraph()
            run = p.add_run("Map image could not be embedded — file may be corrupt.")
            run.italic = True
        doc.add_paragraph()
    else:
        doc.add_heading("Overview Map", level=1)
        p = doc.add_paragraph()
        run = p.add_run("Map unavailable — map generation did not produce output.")
        run.italic = True


def _section_storm_track(doc, report: InitialImpactReport) -> None:
    if report.assets.storm_track_png and Path(report.assets.storm_track_png).exists():
        doc.add_heading("Storm Track & Intensity", level=1)
        try:
            doc.add_picture(report.assets.storm_track_png, width=Inches(TABLE_WIDTH_INCHES))
        except Exception as e:
            logger.warning("Could not embed storm track image: %s", e)
            p = doc.add_paragraph()
            run = p.add_run("Storm track image could not be embedded.")
            run.italic = True
        doc.add_paragraph()


def _section_key_messages(doc, report: InitialImpactReport) -> None:
    narrative = report.sections.narrative
    if narrative and narrative.get("situation_overview"):
        doc.add_heading("Situation Overview", level=1)
        doc.add_paragraph(narrative["situation_overview"])
    else:
        doc.add_heading("Key Messages", level=1)
        for msg in report.sections.key_messages:
            doc.add_paragraph(msg, style="List Bullet")


def _section_exposure_summary(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Exposure Summary", level=1)
    h = report.headline
    exp = report.sections.exposure_summary

    rows = [
        ["Selected countries", ", ".join(h.selected_countries)],
        ["Admin units affected", f"{exp.get('total_admin_units_affected', 0):,}"],
        ["Total area exposed (km²)", f"{exp.get('total_area_km2', 0):,.1f}"],
    ]
    if h.exposed_population_total > 0:
        rows.append(["Total population exposed", f"{h.exposed_population_total:,}"])
    if h.exposed_population_64kt is not None:
        rows.append(["— Population exposed ≥64 kt", f"{h.exposed_population_64kt:,}"])
    if h.exposed_population_50kt is not None:
        rows.append(["— Population exposed ≥50 kt", f"{h.exposed_population_50kt:,}"])
    if h.exposed_population_34kt is not None:
        rows.append(["— Population exposed ≥34 kt", f"{h.exposed_population_34kt:,}"])
    if h.exposed_buildings is not None:
        rows.append(["Buildings exposed", f"{h.exposed_buildings:,}"])
    if h.health_facilities_exposed is not None:
        rows.append(["Health facilities exposed", f"{h.health_facilities_exposed:,}"])
    if h.education_facilities_exposed is not None:
        rows.append(["Education facilities exposed", f"{h.education_facilities_exposed:,}"])
    if h.road_km_exposed is not None:
        rows.append(["Road km exposed", f"{h.road_km_exposed:,.1f}"])
    rows.append(["Confidence", h.confidence])

    _add_table(doc, ["Indicator", "Value"], rows)


def _section_priority_admin(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Priority Admin Areas", level=1)

    priority = report.sections.priority_admin_units
    if not priority:
        doc.add_paragraph("No admin exposure data available.", style="No Spacing")
        return

    doc.add_paragraph("Top admin units by estimated exposed population:")

    headers = ["Admin Unit", "ISO3", "Max Band", "Pop. Total", "Pop. ≥64kt", "Pop. ≥50kt", "Pop. ≥34kt"]
    rows = [
        [
            r.admin_name, r.iso3, r.max_band,
            f"{r.population_total:,}", f"{r.population_64kt:,}",
            f"{r.population_50kt:,}", f"{r.population_34kt:,}",
        ]
        for r in priority
    ]
    _add_table(doc, headers, rows)


def _section_infrastructure(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Infrastructure Exposure", level=1)

    infra = report.sections.infrastructure_summary
    if not any(infra.values()):
        doc.add_paragraph("No infrastructure exposure data available.", style="No Spacing")
        return

    rows = []
    if infra.get("health_facilities", 0) > 0:
        rows.append(["Health facilities", f"{infra['health_facilities']:,}"])
    if infra.get("education_facilities", 0) > 0:
        rows.append(["Education facilities", f"{infra['education_facilities']:,}"])
    if infra.get("road_km", 0) > 0:
        rows.append(["Roads (km)", f"{infra['road_km']:,.1f}"])

    _add_table(doc, ["Infrastructure Type", "Count / Length"], rows)


def _section_confidence(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Confidence, Assumptions, and Data Gaps", level=1)

    cg = report.sections.confidence_and_data_gaps
    p = doc.add_paragraph()
    p.add_run(f"Overall confidence: ").bold = True
    p.add_run(cg.get("overall_confidence", "low"))
    p = doc.add_paragraph()
    p.add_run(f"Confidence score: ").bold = True
    p.add_run(f"{cg.get('confidence_score', 0.0):.2f}")

    # Factors table
    factors = cg.get("factors", {})
    if factors:
        doc.add_heading("Confidence Factors", level=2)
        rows = [
            [name, f"{detail.get('score', 0.0):.2f}", f"{detail.get('weight', 0.0):.2f}"]
            for name, detail in factors.items()
        ]
        _add_table(doc, ["Factor", "Score", "Weight"], rows)

    # Data gaps
    gaps = report.sections.data_gaps
    if gaps:
        doc.add_heading("Data Gaps", level=2)
        for gap in gaps:
            text = f"{gap.source} [{gap.status}]: {gap.message}"
            if gap.confidence_penalty:
                text += f" (confidence penalty: {gap.confidence_penalty:.2f})"
            if gap.fallback_used:
                text += f" Fallback: {gap.fallback_used}."
            doc.add_paragraph(text, style="List Bullet")


def _section_source_comparison(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Source Comparison", level=1)

    comp = report.sections.source_comparison
    if comp.state in ("not_available", "no_external_estimate"):
        msg = ("No external exposure estimates available for comparison."
               if comp.state == "not_available"
               else "No external exposure estimate was available for this event.")
        doc.add_paragraph(msg, style="No Spacing")
        return

    doc.add_paragraph(
        "Cross-reference of population exposure estimates from multiple sources:",
        style="No Spacing",
    )

    rows = [
        ["A&A Cell (WorldPop + census)", f"{comp.aa_population_total:,}", "Pixel-level + census supplement"],
    ]
    if comp.gdacs_population_total > 0:
        alert_note = f" (Alert: {comp.gdacs_alert_level})" if comp.gdacs_alert_level else ""
        rows.append(["GDACS (all countries)", f"{comp.gdacs_population_total:,}", f"API estimate{alert_note}"])
        if comp.gdacs_population_by_country:
            for iso3, cpop in comp.gdacs_population_by_country.items():
                rows.append([f"  — GDACS: {iso3}", f"{cpop:,}", "Country-specific"])
        elif comp.gdacs_population_country > 0:
            rows.append(["  — GDACS (activated country)", f"{comp.gdacs_population_country:,}", "Country-specific"])
    if comp.chd_population_total > 0:
        rows.append(["OCHA CHD (harmonised)", f"{comp.chd_population_total:,}", "Storm impact dashboard"])
    if comp.chd_estimates_by_source:
        for src_key, val in comp.chd_estimates_by_source.items():
            src_label = src_key.replace("_", " ").upper()
            rows.append([f"  — CHD: {src_label}", f"{val:,}", ""])

    _add_table(doc, ["Source", "Population Estimate", "Notes"], rows)

    if comp.ratio is not None and comp.ratio > 0:
        doc.add_paragraph(f"Ratio (A&A Cell / best external): {comp.ratio:.2f}")

    if comp.warnings:
        doc.add_paragraph("Comparison notes:")
        for w in comp.warnings:
            doc.add_paragraph(w, style="List Bullet")


def _section_methodology(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Methodology", level=1)
    for note in report.sections.methodology:
        doc.add_paragraph(note, style="List Bullet")


def _section_sources(doc, report: InitialImpactReport) -> None:
    doc.add_heading("Sources", level=1)

    sources = report.sections.source_list
    if not sources:
        doc.add_paragraph("No source records available.", style="No Spacing")
        return

    headers = ["Source", "Type", "Publisher", "Retrieved"]
    rows = [
        [
            src.title or src.source_id,
            src.source_type,
            src.publisher or "",
            src.retrieved_at or "",
        ]
        for src in sources
    ]
    _add_table(doc, headers, rows)


def _section_charts(doc, report: InitialImpactReport) -> None:
    """Embed chart images in the Word document."""
    from docx.shared import Inches

    charts = [
        ("Population Exposure by Wind Band", report.assets.chart_population_bands),
        ("Admin Unit Exposure Breakdown", report.assets.chart_admin_exposure),
    ]
    for title, chart_path in charts:
        if chart_path and Path(chart_path).exists():
            try:
                doc.add_picture(str(chart_path), width=Inches(5.5))
                doc.add_paragraph()
            except Exception:
                pass


def _section_humanitarian_impact(doc, report: InitialImpactReport) -> None:
    """Humanitarian impact narrative section."""
    narrative = report.sections.narrative
    if not narrative or not narrative.get("humanitarian_impact"):
        return

    doc.add_heading("Humanitarian Impact Assessment", level=1)
    doc.add_paragraph(narrative["humanitarian_impact"])


def _section_background_context(doc, report: InitialImpactReport) -> None:
    """Background context from narrative and ReliefWeb reports."""
    from docx.shared import Inches

    narrative = report.sections.narrative
    rw_reports = report.sections.reliefweb_reports

    if not narrative and not rw_reports:
        return

    doc.add_heading("Background & Key Reports", level=1)

    if narrative and narrative.get("background_context"):
        doc.add_paragraph(narrative["background_context"])

    # Source comparison chart
    if report.assets.chart_source_comparison:
        chart_path = Path(report.assets.chart_source_comparison)
        if chart_path.exists():
            try:
                doc.add_picture(str(chart_path), width=Inches(5.0))
                doc.add_paragraph()
            except Exception:
                pass

    # Key ReliefWeb Reports table removed for now
