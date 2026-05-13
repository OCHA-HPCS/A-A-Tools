"""Markdown report exporter for Initial Impact.

Generates a Markdown narrative report from the report data model.
This is the canonical narrative source — Excel and Word are derived
from the same model but the Markdown is the easiest to review in Git.

Roadmap ID: II-11.02
"""

from __future__ import annotations

import logging
from pathlib import Path

from .report_model import (
    AdminExposureRow,
    InitialImpactReport,
    ReportDataGap,
    ReportSourceComparison,
    ReportSourceEntry,
)

logger = logging.getLogger(__name__)

# Wind band label conversion (knots → km/h)
_BAND_KMH = {
    "wind_64kt": "≥64 kt (119 km/h)",
    "wind_50kt": "≥50 kt (93 km/h)",
    "wind_34kt": "≥34 kt (63 km/h)",
}


def _band_with_kmh(band_id: str) -> str:
    """Convert band_id to human-readable label with km/h."""
    return _BAND_KMH.get(band_id, band_id)


def export_markdown(report: InitialImpactReport, output_path: Path) -> Path:
    """Export the report model as a Markdown file.

    Args:
        report: Populated InitialImpactReport.
        output_path: Where to write the .md file.

    Returns:
        Path to the written Markdown file.
    """
    lines: list[str] = []

    # 1. Title and event metadata
    _section_title(lines, report)

    # 2. Key Figures (OCHA-style callout)
    _section_key_figures(lines, report)

    # 3. Situation Overview (AI narrative or key messages)
    _section_situation_overview(lines, report)

    # 4. Affected Population Estimate
    _section_affected_population(lines, report)

    # 4b. Population charts
    _section_charts(lines, report)

    # 5. Priority admin areas
    _section_priority_admin(lines, report)

    # 6. Infrastructure exposure
    _section_infrastructure(lines, report)

    # 6b. Humanitarian impact narrative
    _section_humanitarian_impact(lines, report)

    # 7. Confidence, assumptions, and data gaps
    _section_confidence(lines, report)

    # 8. Source comparison
    _section_source_comparison(lines, report)

    # 8b. Background context and key reports
    _section_background_context(lines, report)

    # 9. Methodology
    _section_methodology(lines, report)

    # 10. Source list
    _section_sources(lines, report)

    # Write
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Wrote Markdown report: %s", output_path)
    return output_path


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------


def _section_title(lines: list[str], report: InitialImpactReport) -> None:
    ev = report.event
    title = f"Initial Impact Estimate — {ev.name or ev.slug}"
    lines.append(f"# {title}")
    lines.append("")

    meta_parts = []
    if ev.hazard_type:
        meta_parts.append(f"**Hazard type:** {ev.hazard_type}")
    if ev.activation_level:
        meta_parts.append(f"**Activation level:** {ev.activation_level}")
    if ev.iso3_list:
        meta_parts.append(f"**Countries:** {', '.join(ev.iso3_list)}")
    if ev.dates.get("event_date"):
        meta_parts.append(f"**Event date:** {ev.dates['event_date']}")
    if ev.gdacs_event_id:
        meta_parts.append(f"**GDACS event ID:** {ev.gdacs_event_id}")
    if ev.glide:
        meta_parts.append(f"**GLIDE:** {ev.glide}")

    meta_parts.append(f"**Report generated:** {report.generated_at}")
    meta_parts.append("**Analysis by:** OCHA HPCS/A&A Cell")

    for part in meta_parts:
        lines.append(part)
        lines.append("")

    # Map image
    if report.assets.map_png:
        map_rel = Path(report.assets.map_png).name
        lines.append(f"![Initial Impact Map]({map_rel})")
        lines.append("")
    else:
        lines.append("*Map unavailable — map generation did not produce output.*")
        lines.append("")

    # Storm track map
    if report.assets.storm_track_png:
        track_rel = Path(report.assets.storm_track_png).name
        lines.append(f"![Storm Track & Intensity]({track_rel})")
        lines.append("")


def _section_key_figures(lines: list[str], report: InitialImpactReport) -> None:
    """OCHA-style Key Figures box at top of report."""
    h = report.headline
    exp = report.sections.exposure_summary

    lines.append("---")
    lines.append("")
    lines.append("## Key Figures")
    lines.append("")

    pop_total = h.population_affected_state or h.population_at_risk or h.exposed_population_total

    lines.append(f"| | |")
    lines.append(f"|:--|:--|")
    lines.append(f"| **{pop_total:,}** | People in affected area |")
    if h.exposed_population_total > 0:
        lines.append(f"| **{h.exposed_population_total:,}** | People directly exposed to ≥34 kt (63 km/h) winds |")
    if h.exposed_buildings:
        lines.append(f"| **{h.exposed_buildings:,}** | Buildings in affected area |")
    lines.append(f"| **{exp.get('total_admin_units_affected', 0)}** | Administrative units affected |")
    if h.road_km_exposed:
        lines.append(f"| **{h.road_km_exposed:,.0f} km** | Roads exposed |")
    if h.education_facilities_exposed:
        lines.append(f"| **{h.education_facilities_exposed:,}** | Education facilities exposed |")
    if h.health_facilities_exposed:
        lines.append(f"| **{h.health_facilities_exposed:,}** | Health facilities exposed |")
    lines.append("")
    lines.append("---")
    lines.append("")


def _section_situation_overview(lines: list[str], report: InitialImpactReport) -> None:
    """OCHA-style Situation Overview — AI narrative if available, else key messages."""
    lines.append("## Situation Overview")
    lines.append("")

    narrative = report.sections.narrative
    if narrative and narrative.get("situation_overview"):
        lines.append(narrative["situation_overview"])
        lines.append("")
    else:
        for msg in report.sections.key_messages:
            lines.append(f"- {msg}")
        lines.append("")


def _section_affected_population(lines: list[str], report: InitialImpactReport) -> None:
    """Affected Population section — OCHA style with tiered population figures."""
    lines.append("## Affected Population Estimate")
    lines.append("")

    h = report.headline
    exp = report.sections.exposure_summary

    lines.append("| Indicator | Value |")
    lines.append("|:--|--:|")

    if h.population_affected_state > 0:
        lines.append(f"| Population in affected state/province(s) | **{h.population_affected_state:,}** |")
    if h.population_at_risk > 0:
        lines.append(f"| Population at risk (in affected admin units) | {h.population_at_risk:,} |")

    if h.exposed_population_total > 0:
        lines.append(f"| **Total population directly exposed (WorldPop)** | **{h.exposed_population_total:,}** |")
    if h.exposed_population_64kt and h.exposed_population_64kt > 0:
        lines.append(f"| — exposed to ≥64 kt / 119 km/h (hurricane force) | {h.exposed_population_64kt:,} |")
    if h.exposed_population_50kt and h.exposed_population_50kt > 0:
        lines.append(f"| — exposed to ≥50 kt / 93 km/h (storm force) | {h.exposed_population_50kt:,} |")
    if h.exposed_population_34kt and h.exposed_population_34kt > 0:
        lines.append(f"| — exposed to ≥34 kt / 63 km/h (gale force) | {h.exposed_population_34kt:,} |")

    lines.append(f"| Admin units affected | {exp.get('total_admin_units_affected', 0)} |")
    lines.append(f"| Total land area exposed (km²) | {exp.get('total_area_km2', 0):,.1f} |")

    if h.exposed_buildings:
        lines.append(f"| Buildings in exposed area | {h.exposed_buildings:,} |")

    lines.append(f"| Confidence | {h.confidence} |")
    lines.append("")

    # Note on methodology
    lines.append("> **Note:** Population figures are reported at three levels: (1) total state/province ")
    lines.append("> population for OCHA reporting purposes; (2) census population in administrative ")
    lines.append("> units intersecting the wind field; (3) pixel-level WorldPop exposure within wind bands.")
    lines.append("")


def _section_priority_admin(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Geographic Breakdown")
    lines.append("")

    priority = report.sections.priority_admin_units
    if not priority:
        lines.append("*No admin exposure data available.*")
        lines.append("")
        return

    lines.append("Top administrative units by estimated exposed population:")
    lines.append("")
    lines.append("| PCODE | Admin Unit | ADM1 | Max Band | Pop. Exposed | Buildings | Road km |")
    lines.append("|:--|:--|:--|:--|--:|--:|--:|")
    for row in priority:
        parent = row.parent_pcode or "—"
        band_label = _band_with_kmh(row.max_band)
        lines.append(
            f"| {row.admin_pcode} | {row.admin_name} | {parent} | {band_label} | "
            f"{row.population_total:,} | {row.buildings_total:,} | "
            f"{row.road_km:.1f} |"
        )
    lines.append("")


def _section_infrastructure(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Infrastructure Exposure")
    lines.append("")

    infra = report.sections.infrastructure_summary
    if not any(infra.values()):
        lines.append("*No infrastructure exposure data available.*")
        lines.append("")
        return

    lines.append("| Infrastructure Type | Count / Length |")
    lines.append("|---|---|")
    if infra.get("health_facilities", 0) > 0:
        lines.append(f"| Health facilities | {infra['health_facilities']:,} |")
    if infra.get("education_facilities", 0) > 0:
        lines.append(f"| Education facilities | {infra['education_facilities']:,} |")
    if infra.get("road_km", 0) > 0:
        lines.append(f"| Roads (km) | {infra['road_km']:,.1f} |")
    lines.append("")


def _section_confidence(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Confidence, Assumptions, and Data Gaps")
    lines.append("")

    cg = report.sections.confidence_and_data_gaps
    lines.append(f"**Overall confidence:** {cg.get('overall_confidence', 'low')}")
    lines.append(f"**Confidence score:** {cg.get('confidence_score', 0.0):.2f}")
    lines.append("")

    # Factor details
    factors = cg.get("factors", {})
    if factors:
        lines.append("### Confidence Factors")
        lines.append("")
        lines.append("| Factor | Score | Weight |")
        lines.append("|---|---|---|")
        for name, detail in factors.items():
            score = detail.get("score", 0.0)
            weight = detail.get("weight", 0.0)
            lines.append(f"| {name} | {score:.2f} | {weight:.2f} |")
        lines.append("")

    # Data gaps
    gaps = report.sections.data_gaps
    text_gaps = cg.get("text_gaps", [])
    if gaps or text_gaps:
        lines.append("### Data Gaps")
        lines.append("")
        for gap in gaps:
            penalty = f" (confidence penalty: {gap.confidence_penalty:.2f})" if gap.confidence_penalty else ""
            fallback = f" Fallback: {gap.fallback_used}." if gap.fallback_used else ""
            lines.append(f"- **{gap.source}** [{gap.status}]: {gap.message}{penalty}{fallback}")
        for text in text_gaps:
            if not any(text == g.message for g in gaps):
                lines.append(f"- {text}")
        lines.append("")


def _section_source_comparison(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Source Comparison")
    lines.append("")

    comp = report.sections.source_comparison
    if comp.state == "not_available":
        lines.append("*No external exposure estimates available for comparison.*")
        lines.append("")
        return
    if comp.state == "no_external_estimate":
        lines.append("*No external exposure estimate was available for this event.*")
        lines.append("")
        return

    lines.append("Cross-reference of population exposure estimates from multiple sources:")
    lines.append("")
    lines.append("| Source | Population Estimate | Notes |")
    lines.append("|:--|--:|:--|")
    lines.append(f"| **A&A Cell** (WorldPop + census) | **{comp.aa_population_total:,}** | Pixel-level + census supplement |")

    if comp.gdacs_population_total > 0:
        alert_note = f" (Alert: {comp.gdacs_alert_level})" if comp.gdacs_alert_level else ""
        lines.append(f"| GDACS (all countries) | {comp.gdacs_population_total:,} | API estimate{alert_note} |")
        # Show per-country breakdown
        if comp.gdacs_population_by_country:
            for iso3, cpop in comp.gdacs_population_by_country.items():
                lines.append(f"| — GDACS: {iso3} | {cpop:,} | Country-specific |")
        elif comp.gdacs_population_country > 0:
            lines.append(f"| — GDACS (activated country) | {comp.gdacs_population_country:,} | Country-specific |")

    if comp.chd_population_total > 0:
        lines.append(f"| OCHA CHD (harmonised) | {comp.chd_population_total:,} | Storm impact dashboard |")

    # Show CHD sub-source breakdown if available
    if comp.chd_estimates_by_source:
        for src_key, val in comp.chd_estimates_by_source.items():
            src_label = src_key.replace("_", " ").upper()
            lines.append(f"| — CHD: {src_label} | {val:,} | |")

    lines.append("")

    # Ratio summary
    if comp.ratio is not None and comp.ratio > 0:
        lines.append(f"**Ratio (A&A Cell / best external):** {comp.ratio:.2f}")
        lines.append("")

    if comp.warnings:
        lines.append("**Comparison notes:**")
        lines.append("")
        for w in comp.warnings:
            lines.append(f"- {w}")
        lines.append("")


def _section_methodology(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Methodology")
    lines.append("")
    for note in report.sections.methodology:
        lines.append(f"- {note}")
    lines.append("")


def _section_sources(lines: list[str], report: InitialImpactReport) -> None:
    lines.append("## Sources")
    lines.append("")

    sources = report.sections.source_list
    if not sources:
        lines.append("*No source records available.*")
        lines.append("")
        return

    lines.append("| Source | Type | Publisher | Retrieved |")
    lines.append("|---|---|---|---|")
    for src in sources:
        title = src.title or src.source_id
        if src.url:
            title = f"[{title}]({src.url})"
        publisher = src.publisher or ""
        retrieved = src.retrieved_at or ""
        lines.append(f"| {title} | {src.source_type} | {publisher} | {retrieved} |")
    lines.append("")


def _section_charts(lines: list[str], report: InitialImpactReport) -> None:
    """Embed population and comparison charts if available."""
    has_chart = False

    if report.assets.chart_population_bands:
        lines.append(f"![Population Exposure by Wind Band]({Path(report.assets.chart_population_bands).name})")
        lines.append("")
        has_chart = True

    if report.assets.chart_admin_exposure:
        lines.append(f"![Top Admin Units — Exposure Breakdown]({Path(report.assets.chart_admin_exposure).name})")
        lines.append("")
        has_chart = True

    if not has_chart:
        return


def _section_humanitarian_impact(lines: list[str], report: InitialImpactReport) -> None:
    """Humanitarian impact narrative section (AI or template)."""
    narrative = report.sections.narrative
    if not narrative or not narrative.get("humanitarian_impact"):
        return

    lines.append("## Humanitarian Impact Assessment")
    lines.append("")
    lines.append(narrative["humanitarian_impact"])
    lines.append("")


def _section_background_context(lines: list[str], report: InitialImpactReport) -> None:
    """Background context from ReliefWeb reports and narrative."""
    narrative = report.sections.narrative
    rw_reports = report.sections.reliefweb_reports

    has_content = False

    if narrative and narrative.get("background_context"):
        lines.append("## Background & Key Reports")
        lines.append("")
        lines.append(narrative["background_context"])
        lines.append("")
        has_content = True

    # Show source comparison chart in this section (ReliefWeb table removed)
    if report.assets.chart_source_comparison:
        if not has_content:
            lines.append("## Background & Key Reports")
            lines.append("")
        lines.append(f"![Source Comparison]({Path(report.assets.chart_source_comparison).name})")
        lines.append("")
