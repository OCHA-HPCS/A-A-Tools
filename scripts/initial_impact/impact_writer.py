"""Initial impact result writer.

Assembles all exposure data (area, population, infrastructure) into
a single initial_impact.json output file per event.

Roadmap ID: II-09.01
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .overlay import ExposureRecord, BAND_PRIORITY
from .paths import event_impact_dir
from .population import PopulationExposure
from .infrastructure import InfraExposure
from .buildings import BuildingExposure
from .schemas import _write_json

logger = logging.getLogger(__name__)

# Extended CSV columns including population and infrastructure
FULL_EXPOSURE_COLUMNS = [
    "event_slug",
    "iso3",
    "admin_level",
    "admin_name",
    "admin_pcode",
    "parent_pcode",
    "max_band",
    "area_km2_wind_64kt",
    "area_km2_wind_50kt",
    "area_km2_wind_34kt",
    "area_km2_total",
    "population_wind_64kt_exclusive",
    "population_wind_50kt_exclusive",
    "population_wind_34kt_exclusive",
    "population_total",
    "health_facilities",
    "education_facilities",
    "airports",
    "ports",
    "bridges",
    "road_km",
    "buildings_wind_64kt",
    "buildings_wind_50kt",
    "buildings_wind_34kt",
    "buildings_total",
    "source_flags",
    "confidence",
    "population_source",
    "population_year",
]


def write_initial_impact(
    slug: str,
    exposure_records: list[ExposureRecord],
    pop_results: list[PopulationExposure] | None = None,
    infra_results: list[InfraExposure] | None = None,
    building_results: list[BuildingExposure] | None = None,
    event_details: dict | None = None,
    confidence_result: dict | None = None,
    pop_at_risk: int = 0,
    pop_state_total: int = 0,
) -> Path:
    """Write the consolidated initial_impact.json.

    Combines all exposure layers into a single structured output.

    Args:
        slug: Event slug.
        exposure_records: Area exposure from overlay.
        pop_results: Population exposure (optional).
        infra_results: Infrastructure exposure (optional).
        building_results: Building exposure (optional).
        event_details: Event metadata to include.
        confidence_result: Confidence assessment dict (from ConfidenceResult.to_dict()).

    Returns:
        Path to written initial_impact.json.
    """
    pop_by_pcode = {p.admin_pcode: p for p in (pop_results or [])}
    infra_by_pcode = {i.admin_pcode: i for i in (infra_results or [])}
    bldg_by_pcode = {b.admin_pcode: b for b in (building_results or [])}

    admin_impacts: list[dict] = []
    total_pop = 0
    total_health = 0
    total_education = 0
    total_road_km = 0.0
    total_buildings = 0

    for rec in exposure_records:
        pop = pop_by_pcode.get(rec.admin_pcode)
        infra = infra_by_pcode.get(rec.admin_pcode)
        bldg = bldg_by_pcode.get(rec.admin_pcode)

        # Population totals for this admin
        pop_exclusive = {}
        pop_cumulative = {}
        if pop:
            pop_exclusive = pop.population_by_band
            pop_cumulative = pop.population_cumulative

        # Infrastructure totals for this admin
        fac_totals = {}
        road_km = 0.0
        if infra:
            fac_totals = infra.total_facilities
            road_km = infra.total_road_km

        # Building totals for this admin
        bldg_by_band = {}
        bldg_total = 0
        if bldg:
            bldg_by_band = bldg.buildings_by_band
            bldg_total = bldg.buildings_total

        admin_pop = sum(pop_exclusive.values()) if pop_exclusive else 0
        total_pop += admin_pop
        total_health += fac_totals.get("health", 0)
        total_education += fac_totals.get("education", 0)
        total_road_km += road_km
        total_buildings += bldg_total

        impact = {
            "admin_pcode": rec.admin_pcode,
            "admin_name": rec.admin_name,
            "iso3": rec.iso3,
            "admin_level": rec.admin_level,
            "parent_pcode": rec.parent_pcode,
            "max_band": rec.max_band,
            "area_km2": {
                band: rec.area_km2_by_band.get(band, 0.0) for band in BAND_PRIORITY
            },
            "area_km2_total": round(sum(rec.area_km2_by_band.values()), 2),
            "population_exclusive": {
                band: pop_exclusive.get(band, 0) for band in BAND_PRIORITY
            },
            "population_cumulative": {
                band: pop_cumulative.get(band, 0) for band in BAND_PRIORITY
            },
            "population_total": admin_pop,
            "buildings_by_band": {
                band: bldg_by_band.get(band, 0) for band in BAND_PRIORITY
            },
            "buildings_total": bldg_total,
            "infrastructure": {
                "health_facilities": fac_totals.get("health", 0),
                "education_facilities": fac_totals.get("education", 0),
                "airports": fac_totals.get("airports", 0),
                "ports": fac_totals.get("ports", 0),
                "bridges": fac_totals.get("bridges", 0),
                "road_km": round(road_km, 2),
            },
            "source_flags": rec.source_flags,
            "confidence": rec.confidence,
        }

        if pop:
            impact["population_source"] = pop.raster_source
            impact["population_year"] = pop.raster_year

        admin_impacts.append(impact)

    # Summary
    summary = {
        "total_admin_units_affected": len(admin_impacts),
        "total_population_exposed": total_pop,
        "total_population_at_risk": pop_at_risk,
        "total_population_affected_state": pop_state_total,
        "total_buildings_exposed": total_buildings,
        "total_health_facilities": total_health,
        "total_education_facilities": total_education,
        "total_road_km_exposed": round(total_road_km, 2),
        "total_area_km2": round(
            sum(sum(r.area_km2_by_band.values()) for r in exposure_records), 2
        ),
        "bands_used": [b for b in BAND_PRIORITY
                       if any(b in r.area_km2_by_band for r in exposure_records)],
    }

    output = {
        "version": "1.1",
        "event_slug": slug,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "admin_impacts": admin_impacts,
    }

    if confidence_result:
        output["confidence"] = confidence_result

    if event_details:
        output["event"] = event_details

    output_path = event_impact_dir(slug) / "initial_impact.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(output, output_path)

    logger.info(
        "Wrote initial_impact.json: %d admin units, %d pop exposed",
        len(admin_impacts), total_pop,
    )
    return output_path


def write_full_exposure_csv(
    slug: str,
    exposure_records: list[ExposureRecord],
    pop_results: list[PopulationExposure] | None = None,
    infra_results: list[InfraExposure] | None = None,
    building_results: list[BuildingExposure] | None = None,
) -> Path:
    """Write extended exposure CSV with population and infrastructure columns.

    Args:
        slug: Event slug.
        exposure_records: Area exposure from overlay.
        pop_results: Population exposure (optional).
        infra_results: Infrastructure exposure (optional).
        building_results: Building exposure (optional).

    Returns:
        Path to written CSV file.
    """
    pop_by_pcode = {p.admin_pcode: p for p in (pop_results or [])}
    infra_by_pcode = {i.admin_pcode: i for i in (infra_results or [])}
    bldg_by_pcode = {b.admin_pcode: b for b in (building_results or [])}

    csv_path = event_impact_dir(slug) / "exposure_full.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FULL_EXPOSURE_COLUMNS)
        writer.writeheader()

        for rec in exposure_records:
            pop = pop_by_pcode.get(rec.admin_pcode)
            infra = infra_by_pcode.get(rec.admin_pcode)
            bldg = bldg_by_pcode.get(rec.admin_pcode)

            row = {
                "event_slug": rec.event_slug,
                "iso3": rec.iso3,
                "admin_level": rec.admin_level,
                "admin_name": rec.admin_name,
                "admin_pcode": rec.admin_pcode,
                "parent_pcode": rec.parent_pcode,
                "max_band": rec.max_band,
                "area_km2_wind_64kt": rec.area_km2_by_band.get("wind_64kt", 0.0),
                "area_km2_wind_50kt": rec.area_km2_by_band.get("wind_50kt", 0.0),
                "area_km2_wind_34kt": rec.area_km2_by_band.get("wind_34kt", 0.0),
                "area_km2_total": sum(rec.area_km2_by_band.values()),
                "population_wind_64kt_exclusive": 0,
                "population_wind_50kt_exclusive": 0,
                "population_wind_34kt_exclusive": 0,
                "population_total": 0,
                "health_facilities": 0,
                "education_facilities": 0,
                "airports": 0,
                "ports": 0,
                "bridges": 0,
                "road_km": 0.0,
                "buildings_wind_64kt": 0,
                "buildings_wind_50kt": 0,
                "buildings_wind_34kt": 0,
                "buildings_total": 0,
                "source_flags": rec.source_flags,
                "confidence": rec.confidence,
                "population_source": "",
                "population_year": 0,
            }

            if pop:
                row["population_wind_64kt_exclusive"] = pop.population_by_band.get("wind_64kt", 0)
                row["population_wind_50kt_exclusive"] = pop.population_by_band.get("wind_50kt", 0)
                row["population_wind_34kt_exclusive"] = pop.population_by_band.get("wind_34kt", 0)
                row["population_total"] = sum(pop.population_by_band.values())
                row["population_source"] = pop.raster_source
                row["population_year"] = pop.raster_year

            if infra:
                row["health_facilities"] = infra.total_facilities.get("health", 0)
                row["education_facilities"] = infra.total_facilities.get("education", 0)
                row["airports"] = infra.total_facilities.get("airports", 0)
                row["ports"] = infra.total_facilities.get("ports", 0)
                row["bridges"] = infra.total_facilities.get("bridges", 0)
                row["road_km"] = infra.total_road_km

            if bldg:
                row["buildings_wind_64kt"] = bldg.buildings_by_band.get("wind_64kt", 0)
                row["buildings_wind_50kt"] = bldg.buildings_by_band.get("wind_50kt", 0)
                row["buildings_wind_34kt"] = bldg.buildings_by_band.get("wind_34kt", 0)
                row["buildings_total"] = bldg.buildings_total

            writer.writerow(row)

    logger.info("Wrote exposure_full.csv: %d rows", len(exposure_records))
    return csv_path
