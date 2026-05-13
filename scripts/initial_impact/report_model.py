"""Report data model for Initial Impact exports.

Builds a single in-memory report package from pipeline outputs.
All exporters (Markdown, Excel, Word) consume this model so that
totals, caveats, and source lists stay consistent across formats.

Roadmap ID: II-11.01
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import (
    activation_file,
    event_details_file,
    event_impact_dir,
    hazard_geometry_file,
    country_selection_file,
    output_maps_dir,
    source_index_file,
    sdr_manifest_file,
)
from .schemas import _read_json

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Report section dataclasses
# ---------------------------------------------------------------------------


@dataclass
class ReportEvent:
    """Event metadata for the report header."""

    slug: str = ""
    name: str = ""
    hazard_type: str = ""
    dates: dict[str, str] = field(default_factory=dict)
    activation_level: str = ""
    iso3_list: list[str] = field(default_factory=list)
    gdacs_event_id: int | str | None = None
    glide: str | None = None


@dataclass
class ReportHeadline:
    """Top-level exposure numbers for quick reference."""

    selected_countries: list[str] = field(default_factory=list)
    exposed_population_total: int = 0
    exposed_population_34kt: int | None = None
    exposed_population_50kt: int | None = None
    exposed_population_64kt: int | None = None
    population_at_risk: int = 0
    population_affected_state: int = 0
    exposed_buildings: int | None = None
    health_facilities_exposed: int | None = None
    education_facilities_exposed: int | None = None
    road_km_exposed: float | None = None
    confidence: str = "low"


@dataclass
class AdminExposureRow:
    """One admin-unit row for the exposure table."""

    admin_pcode: str = ""
    admin_name: str = ""
    iso3: str = ""
    admin_level: int | str = ""
    parent_pcode: str = ""
    max_band: str = ""
    area_km2_total: float = 0.0
    population_total: int = 0
    population_64kt: int = 0
    population_50kt: int = 0
    population_34kt: int = 0
    buildings_total: int = 0
    health_facilities: int = 0
    education_facilities: int = 0
    road_km: float = 0.0


@dataclass
class ReportSourceEntry:
    """A source record for the sources section."""

    source_id: str = ""
    source_type: str = ""
    title: str = ""
    publisher: str | None = None
    url: str | None = None
    retrieved_at: str | None = None


@dataclass
class ReportDataGap:
    """A data gap entry for the report."""

    source: str = ""
    status: str = ""
    message: str = ""
    iso3: str | None = None
    confidence_penalty: float = 0.0
    fallback_used: str | None = None


@dataclass
class ReportSourceComparison:
    """Source comparison summary."""

    state: str = "not_available"  # matched | no_external_estimate | not_comparable | conflict | not_available
    aa_population_total: int = 0
    external_population_total: int = 0
    gdacs_population_total: int = 0
    gdacs_population_country: int = 0
    gdacs_population_by_country: dict[str, int] = field(default_factory=dict)
    chd_population_total: int = 0
    gdacs_alert_level: str = ""
    chd_estimates_by_source: dict[str, int] = field(default_factory=dict)
    ratio: float | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class ReportSections:
    """All narrative and data sections of the report."""

    key_messages: list[str] = field(default_factory=list)
    exposure_summary: dict[str, Any] = field(default_factory=dict)
    admin_exposure: list[AdminExposureRow] = field(default_factory=list)
    priority_admin_units: list[AdminExposureRow] = field(default_factory=list)
    infrastructure_summary: dict[str, Any] = field(default_factory=dict)
    confidence_and_data_gaps: dict[str, Any] = field(default_factory=dict)
    source_comparison: ReportSourceComparison = field(default_factory=ReportSourceComparison)
    methodology: list[str] = field(default_factory=list)
    source_list: list[ReportSourceEntry] = field(default_factory=list)
    data_gaps: list[ReportDataGap] = field(default_factory=list)
    narrative: dict[str, str] = field(default_factory=dict)
    reliefweb_reports: list[dict] = field(default_factory=list)


@dataclass
class ReportAssets:
    """File paths for embedded assets."""

    map_png: str | None = None
    storm_track_png: str | None = None
    chart_population_bands: str | None = None
    chart_source_comparison: str | None = None
    chart_admin_exposure: str | None = None


@dataclass
class InitialImpactReport:
    """Top-level report package consumed by all export formats."""

    event: ReportEvent = field(default_factory=ReportEvent)
    headline: ReportHeadline = field(default_factory=ReportHeadline)
    sections: ReportSections = field(default_factory=ReportSections)
    assets: ReportAssets = field(default_factory=ReportAssets)
    generated_at: str = ""
    generator_version: str = "1.0"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Builder: construct report model from pipeline outputs
# ---------------------------------------------------------------------------


def build_report(slug: str) -> InitialImpactReport:
    """Build the report model from all available pipeline outputs.

    Reads initial_impact.json, admin CSV, event details, activation,
    source index, SDR manifest, source comparison, and map PNG.
    Missing optional inputs produce warnings, not failures.

    Args:
        slug: Event slug.

    Returns:
        Populated InitialImpactReport ready for export.

    Raises:
        FileNotFoundError: If initial_impact.json is missing (required).
    """
    report = InitialImpactReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
    )

    # ---- Required: initial_impact.json ----
    impact_path = event_impact_dir(slug) / "initial_impact.json"
    if not impact_path.exists():
        raise FileNotFoundError(
            f"initial_impact.json not found for '{slug}'. "
            "Run exposure analysis first (run-exposure)."
        )
    impact = _read_json(impact_path)

    # ---- Event metadata ----
    report.event = _build_event_metadata(slug, impact)

    # ---- Headline numbers from impact summary ----
    report.headline = _build_headline(slug, impact)

    # ---- Admin exposure rows ----
    admin_rows = _build_admin_exposure(impact)
    report.sections.admin_exposure = admin_rows

    # ---- Priority admin units (top 10 by population) ----
    report.sections.priority_admin_units = sorted(
        admin_rows, key=lambda r: r.population_total, reverse=True
    )[:10]

    # ---- Exposure summary ----
    summary = impact.get("summary", {})
    report.sections.exposure_summary = {
        "total_admin_units_affected": summary.get("total_admin_units_affected", 0),
        "total_population_exposed": summary.get("total_population_exposed", 0),
        "total_buildings_exposed": summary.get("total_buildings_exposed", 0),
        "total_area_km2": summary.get("total_area_km2", 0.0),
        "bands_used": summary.get("bands_used", []),
    }

    # ---- Infrastructure summary ----
    report.sections.infrastructure_summary = {
        "health_facilities": summary.get("total_health_facilities", 0),
        "education_facilities": summary.get("total_education_facilities", 0),
        "road_km": summary.get("total_road_km_exposed", 0.0),
    }

    # ---- Confidence and data gaps ----
    confidence = impact.get("confidence", {})
    report.headline.confidence = confidence.get("overall_confidence", "low")
    report.sections.confidence_and_data_gaps = {
        "overall_confidence": confidence.get("overall_confidence", "low"),
        "confidence_score": confidence.get("confidence_score", 0.0),
        "factors": confidence.get("factors", {}),
        "text_gaps": confidence.get("data_gaps", []),
    }

    # Structured data gaps
    for gap_dict in confidence.get("structured_data_gaps", []):
        report.sections.data_gaps.append(ReportDataGap(
            source=gap_dict.get("source", ""),
            status=gap_dict.get("status", ""),
            message=gap_dict.get("message", ""),
            iso3=gap_dict.get("iso3"),
            confidence_penalty=gap_dict.get("confidence_penalty", 0.0),
            fallback_used=gap_dict.get("fallback_used"),
        ))

    # ---- Key messages ----
    report.sections.key_messages = _generate_key_messages(report)

    # ---- Methodology ----
    report.sections.methodology = _generate_methodology(impact, confidence)

    # ---- Source comparison ----
    report.sections.source_comparison = _load_source_comparison(slug, impact)

    # ---- Source list ----
    report.sections.source_list = _load_source_list(slug)

    # ---- Map asset ----
    map_path = output_maps_dir(slug) / "initial_impact.png"
    if map_path.exists():
        report.assets.map_png = str(map_path)
    else:
        report.warnings.append("Map PNG not available — reports will note map unavailable")

    # ---- Storm track map ----
    track_map_path = output_maps_dir(slug) / "storm_track.png"
    if track_map_path.exists():
        report.assets.storm_track_png = str(track_map_path)

    # ---- Chart assets ----
    charts_dir = output_maps_dir(slug)
    for chart_name in ("population_bands", "source_comparison", "admin_exposure"):
        chart_path = charts_dir / f"chart_{chart_name}.png"
        if chart_path.exists():
            setattr(report.assets, f"chart_{chart_name}", str(chart_path))

    # ---- ReliefWeb reports — skipped for now ----
    # si_path = source_index_file(slug)
    # if si_path.exists():
    #     try:
    #         si_data = _read_json(si_path)
    #         rw_reports = [
    #             s for s in si_data.get("sources", [])
    #             if s.get("source_type") == "reliefweb"
    #         ]
    #         report.sections.reliefweb_reports = rw_reports
    #     except Exception:
    #         pass

    return report


# ---------------------------------------------------------------------------
# Private builder helpers
# ---------------------------------------------------------------------------


def _build_event_metadata(slug: str, impact: dict) -> ReportEvent:
    """Extract event metadata from event_details.json and impact JSON."""
    event = ReportEvent(slug=slug)

    # Try event_details.json first
    details_path = event_details_file(slug)
    if details_path.exists():
        details = _read_json(details_path)
        event.name = details.get("event_name", "")
        event.hazard_type = details.get("hazard_type", "")
        event.iso3_list = details.get("iso3_list", [])
        event.gdacs_event_id = details.get("gdacs_event_id")
        event.glide = details.get("glide")
        event.dates = {
            "event_date": details.get("event_date", ""),
            "selected_at": details.get("selected_at", ""),
        }

    # Fallback to impact JSON event block
    impact_event = impact.get("event", {})
    if not event.name:
        event.name = impact_event.get("event_name", slug)
    if not event.hazard_type:
        event.hazard_type = impact_event.get("hazard_type", "TC")

    # Activation level
    act_path = activation_file(slug)
    if act_path.exists():
        act = _read_json(act_path)
        event.activation_level = act.get("activation_level", "")

    return event


def _build_headline(slug: str, impact: dict) -> ReportHeadline:
    """Build headline numbers from the impact summary and admin records."""
    summary = impact.get("summary", {})
    admin_impacts = impact.get("admin_impacts", [])

    # Aggregate population by band from admin impacts
    pop_64 = 0
    pop_50 = 0
    pop_34 = 0
    for admin in admin_impacts:
        pop_ex = admin.get("population_exclusive", {})
        pop_64 += pop_ex.get("wind_64kt", 0)
        pop_50 += pop_ex.get("wind_50kt", 0)
        pop_34 += pop_ex.get("wind_34kt", 0)

    # Selected countries from country_selection.json
    selected_countries: list[str] = []
    cs_path = country_selection_file(slug)
    if cs_path.exists():
        cs = _read_json(cs_path)
        countries = cs.get("countries", [])
        selected_countries = [c.get("iso3", "") for c in countries if c.get("iso3")]
    if not selected_countries:
        selected_countries = list({a.get("iso3", "") for a in admin_impacts if a.get("iso3")})

    return ReportHeadline(
        selected_countries=sorted(selected_countries),
        exposed_population_total=pop_64 + pop_50 + pop_34,
        exposed_population_34kt=pop_34 or None,
        exposed_population_50kt=pop_50 or None,
        exposed_population_64kt=pop_64 or None,
        population_at_risk=summary.get("total_population_at_risk", 0),
        population_affected_state=summary.get("total_population_affected_state", 0),
        exposed_buildings=summary.get("total_buildings_exposed") or None,
        health_facilities_exposed=summary.get("total_health_facilities") or None,
        education_facilities_exposed=summary.get("total_education_facilities") or None,
        road_km_exposed=summary.get("total_road_km_exposed") or None,
    )


def _build_admin_exposure(impact: dict) -> list[AdminExposureRow]:
    """Build admin exposure rows from impact JSON admin_impacts."""
    rows = []
    for admin in impact.get("admin_impacts", []):
        pop_ex = admin.get("population_exclusive", {})
        infra = admin.get("infrastructure", {})
        rows.append(AdminExposureRow(
            admin_pcode=admin.get("admin_pcode", ""),
            admin_name=admin.get("admin_name", ""),
            iso3=admin.get("iso3", ""),
            admin_level=admin.get("admin_level", ""),
            parent_pcode=admin.get("parent_pcode", ""),
            max_band=admin.get("max_band", ""),
            area_km2_total=admin.get("area_km2_total", 0.0),
            population_total=admin.get("population_total", 0),
            population_64kt=pop_ex.get("wind_64kt", 0),
            population_50kt=pop_ex.get("wind_50kt", 0),
            population_34kt=pop_ex.get("wind_34kt", 0),
            buildings_total=admin.get("buildings_total", 0),
            health_facilities=infra.get("health_facilities", 0),
            education_facilities=infra.get("education_facilities", 0),
            road_km=infra.get("road_km", 0.0),
        ))
    return rows


def _generate_key_messages(report: InitialImpactReport) -> list[str]:
    """Generate analyst-facing key messages from headline numbers."""
    h = report.headline
    messages = []

    countries = ", ".join(h.selected_countries) if h.selected_countries else "selected countries"

    # Population at risk headline (OCHA style — state-level affected population)
    if h.population_affected_state > 0:
        messages.append(
            f"Approximately {h.population_affected_state:,} people reside in the affected "
            f"state/province(s) across {countries}."
        )

    # Population directly exposed (wind band pixel-level)
    if h.exposed_population_total > 0:
        messages.append(
            f"Of these, an estimated {h.exposed_population_total:,} people are directly exposed to "
            f"tropical cyclone wind speeds ≥34 kt based on satellite-derived population data."
        )

    # Population at risk (admin-unit level)
    if h.population_at_risk > 0 and h.population_at_risk != h.population_affected_state:
        messages.append(
            f"A total of {h.population_at_risk:,} people live in the {report.sections.exposure_summary.get('total_admin_units_affected', 0)} "
            f"administrative units directly intersecting the cyclone wind field."
        )

    # Hurricane-force highlight
    if h.exposed_population_64kt and h.exposed_population_64kt > 0:
        messages.append(
            f"Of these, approximately {h.exposed_population_64kt:,} people are in areas "
            f"exposed to hurricane-force winds (≥64 kt)."
        )

    # Infrastructure
    infra_parts = []
    if h.health_facilities_exposed and h.health_facilities_exposed > 0:
        infra_parts.append(f"{h.health_facilities_exposed:,} health facilities")
    if h.education_facilities_exposed and h.education_facilities_exposed > 0:
        infra_parts.append(f"{h.education_facilities_exposed:,} education facilities")
    if h.road_km_exposed and h.road_km_exposed > 0:
        infra_parts.append(f"{h.road_km_exposed:,.1f} km of roads")
    if infra_parts:
        messages.append(
            f"Infrastructure exposed includes {', '.join(infra_parts)}."
        )

    # Buildings
    if h.exposed_buildings and h.exposed_buildings > 0:
        messages.append(
            f"An estimated {h.exposed_buildings:,} buildings are in exposed areas."
        )

    # Confidence caveat
    messages.append(
        f"Confidence in these estimates is assessed as {h.confidence}. "
        "See the data gaps section for details on limitations."
    )

    return messages


def _generate_methodology(impact: dict, confidence: dict) -> list[str]:
    """Generate methodology notes from the impact and confidence data."""
    lines = [
        "Population exposure is estimated using WorldPop constrained population rasters "
        "clipped to wind radii bands derived from GDACS hazard geometry.",
        "Wind radii bands represent areas exposed to sustained winds of ≥34 kt (gale force), "
        "≥50 kt (storm force), and ≥64 kt (hurricane force).",
        "Exclusive band exposure counts population in each band without double-counting "
        "across overlapping wind radii.",
        "Admin unit exposure is determined by overlaying wind radii geometry with "
        "COD-AB administrative boundaries.",
    ]

    # Evidence-based methodology notes
    evidence = confidence.get("evidence", {})
    if evidence.get("codps_applied"):
        lines.append(
            "Population estimates are adjusted using COD-PS census data to calibrate "
            "WorldPop raster values to national census figures."
        )
    if evidence.get("infrastructure_source"):
        lines.append(
            f"Infrastructure exposure uses {evidence['infrastructure_source']} data for "
            "health facilities, education facilities, and road networks."
        )
    if evidence.get("worldpop_resolution"):
        lines.append(
            f"WorldPop rasters at {evidence['worldpop_resolution']} resolution were used."
        )

    lines.append(
        "All estimates are indicative and intended for early activation decisions. "
        "Field assessments should be conducted to verify impact."
    )

    return lines


def _load_source_comparison(slug: str, impact: dict) -> ReportSourceComparison:
    """Load source comparison if available."""
    comp = ReportSourceComparison()

    # Check for source_comparison.json
    comp_path = event_impact_dir(slug) / "source_comparison.json"
    if comp_path.exists():
        data = _read_json(comp_path)
        aa_cell = data.get("aa_cell", {})
        gdacs = data.get("gdacs", {})
        chd = data.get("chd", {})
        comparison = data.get("comparison", {})

        comp.aa_population_total = aa_cell.get("population_total", 0)
        comp.gdacs_population_total = gdacs.get("population_total", 0)
        comp.gdacs_population_country = gdacs.get("population_country", 0)
        comp.gdacs_population_by_country = gdacs.get("population_by_country", {})
        comp.chd_population_total = chd.get("population_total", 0)
        comp.gdacs_alert_level = gdacs.get("alert_level", "")
        comp.chd_estimates_by_source = chd.get("estimates_by_source", {})
        comp.external_population_total = comparison.get("external_best_estimate", 0)
        comp.ratio = comparison.get("ratio_aa_to_external")
        comp.warnings = data.get("warnings", [])

        # Determine state
        if comp.gdacs_population_total > 0 or comp.chd_population_total > 0:
            comp.state = "matched"
        elif gdacs.get("status") == "fetched" or chd.get("status") == "fetched":
            comp.state = "no_external_estimate"
        else:
            comp.state = "not_available"
        return comp

    # Check confidence for source disagreement state
    confidence = impact.get("confidence", {})
    sd = confidence.get("source_disagreement", "unknown")
    if sd == "no_external_estimate":
        comp.state = "no_external_estimate"
    elif sd in ("matched", "conflict", "not_comparable"):
        comp.state = sd

    return comp


def _load_source_list(slug: str) -> list[ReportSourceEntry]:
    """Load source records from source_index.json and SDR manifest."""
    sources: list[ReportSourceEntry] = []

    # Source index
    si_path = source_index_file(slug)
    if si_path.exists():
        data = _read_json(si_path)
        for rec in data.get("sources", []):
            sources.append(ReportSourceEntry(
                source_id=rec.get("source_id", ""),
                source_type=rec.get("source_type", ""),
                title=rec.get("title", ""),
                publisher=rec.get("publisher"),
                url=rec.get("url"),
                retrieved_at=rec.get("retrieved_at"),
            ))

    # SDR manifest
    sdr_path = sdr_manifest_file(slug)
    if sdr_path.exists():
        data = _read_json(sdr_path)
        for rec in data.get("reports", []):
            sid = rec.get("source_id", rec.get("report_id", ""))
            # Skip duplicates already in source index
            if any(s.source_id == sid for s in sources):
                continue
            sources.append(ReportSourceEntry(
                source_id=sid,
                source_type="reliefweb",
                title=rec.get("title", ""),
                publisher=rec.get("source", rec.get("publisher")),
                url=rec.get("url"),
                retrieved_at=rec.get("retrieved_at"),
            ))

    return sources
